"""Bounded format inspection; all vector previews become validated WGS84 GeoJSON."""
import csv
import io
import json
import math
import zipfile
from pathlib import Path, PurePosixPath
from fastapi import HTTPException

def vector_data(path,extension):
    try:
        if extension in ('.json','.geojson'):
            data=json.loads(Path(path).read_text(encoding='utf-8'),parse_constant=lambda value:(_ for _ in ()).throw(ValueError()))
        elif extension=='.csv':
            rows=csv.DictReader(io.StringIO(Path(path).read_text(encoding='utf-8-sig')))
            names=rows.fieldnames or [];x=next((k for k in ('longitude','lon') if k in names),None);y=next((k for k in ('latitude','lat') if k in names),None)
            if not x or not y:raise ValueError('CSV requires longitude/latitude or lon/lat columns')
            data={'type':'FeatureCollection','features':[{'type':'Feature','geometry':{'type':'Point','coordinates':[float(row[x]),float(row[y])]},'properties':dict(row)} for row in rows]}
        else:
            if extension=='.gpkg':
                import sqlite3
                with Path(path).open('rb') as source:
                    header=source.read(100)
                if len(header)<100 or header[:16]!=b'SQLite format 3\x00' or int.from_bytes(header[68:72],'big')!=0x47504b47:
                    raise ValueError('GeoPackage signature required')
                with sqlite3.connect(Path(path).resolve().as_uri()+'?mode=ro&immutable=1',uri=True) as database:
                    if not database.execute("SELECT 1 FROM sqlite_master WHERE type='table' AND name='gpkg_contents'").fetchone():raise ValueError('GeoPackage contents required')
            import geopandas as gpd
            if extension=='.zip':
                with zipfile.ZipFile(path) as archive:
                    members=archive.infolist()
                    if len(members)>100 or sum(m.file_size for m in members)>300*1024*1024:raise ValueError('Archive expansion limit exceeded')
                    allowed={'.shp','.shx','.dbf','.prj','.cpg','.sbn','.sbx','.qix'}
                    for member in members:
                        if member.is_dir():continue
                        if Path(member.filename).suffix.lower() not in allowed:raise ValueError('Unsupported shapefile companion')
                        if member.filename.lower().endswith('.shp'):
                            with archive.open(member) as shape_file:header=shape_file.read(100)
                            if len(header)!=100 or int.from_bytes(header[:4],'big')!=9994 or int.from_bytes(header[28:32],'little')!=1000:raise ValueError('Shapefile signature required')
                        if PurePosixPath(member.filename).is_absolute() or '..' in PurePosixPath(member.filename).parts or '\\' in member.filename or (member.external_attr>>16)&0o170000==0o120000:raise ValueError('Unsafe archive')
                    if len([m for m in members if m.filename.lower().endswith('.shp')])!=1:raise ValueError('Archive requires exactly one shapefile')
                frame=gpd.read_file('zip://'+str(path))
            else:frame=gpd.read_file(path)
            if frame.crs is None:raise ValueError('Dataset requires a declared CRS')
            data=json.loads(frame.to_crs('EPSG:4326').to_json())
        if not isinstance(data,dict) or data.get('type')!='FeatureCollection' or not isinstance(data.get('features'),list):raise ValueError('GeoJSON FeatureCollection required')
        from shapely.geometry import shape
        for feature in data['features']:
            if not isinstance(feature,dict) or feature.get('type')!='Feature' or not isinstance(feature.get('properties') or {},dict):raise ValueError('Invalid feature')
            geometry=shape(feature['geometry']);bounds=geometry.bounds
            if geometry.is_empty or not all(math.isfinite(n) for n in bounds) or bounds[0]<-180 or bounds[2]>180 or bounds[1]<-90 or bounds[3]>90:raise ValueError('Geometry requires valid WGS84 coordinates')
        return data
    except ImportError:raise HTTPException(415,'This format parser is unavailable') from None
    except Exception:raise HTTPException(422,'Invalid or unsupported vector dataset') from None

def inspect_dataset(path,extension,raster=False):
    if raster:
        try:
            with Path(path).open('rb') as source:magic=source.read(4)
            if magic not in (b'II*\x00',b'MM\x00*',b'II+\x00',b'MM\x00+'):
                raise ValueError('TIFF signature required')
            import rasterio
            with rasterio.open(path) as source:
                if source.driver!='GTiff' or not source.crs or source.width*source.height*source.count>250_000_000:raise ValueError()
                from rasterio.warp import transform_bounds
                bounds=transform_bounds(source.crs,'EPSG:4326',*source.bounds,densify_pts=21)
                if not all(math.isfinite(value) for value in bounds):raise ValueError()
                return {'kind':'raster','bounds':list(bounds),'format':'geotiff','crs':str(source.crs),'width':source.width,'height':source.height,'bands':source.count,'readable':True,'previewable':True,'analyzable':source.width*source.height*source.count<=2_000_000}
        except ImportError:raise HTTPException(415,'GeoTIFF parser is unavailable') from None
        except Exception:raise HTTPException(422,'Invalid or excessive GeoTIFF dataset') from None
    data=vector_data(path,extension)
    return {'kind':'vector','format':{'.json':'geojson','.geojson':'geojson','.csv':'csv','.gpkg':'geopackage','.zip':'shapefile'}[extension],'feature_count':len(data['features']),'fields':sorted({str(k) for f in data['features'][:100] for k in (f.get('properties') or {})}),'crs':'EPSG:4326','readable':True,'previewable':True,'analyzable':True}


def raster_preview(path):
    """Warp a bounded first-band view to WGS84 and encode transparent grayscale PNG."""
    import struct
    import zlib
    import numpy as np
    import rasterio
    from rasterio.vrt import WarpedVRT
    from rasterio.enums import Resampling
    with rasterio.open(path) as source, WarpedVRT(source,crs='EPSG:4326') as view:
        scale=min(1,512/max(view.width,view.height))
        width=max(1,round(view.width*scale));height=max(1,round(view.height*scale))
        band=view.read(1,out_shape=(height,width),masked=True,resampling=Resampling.nearest)
        values=band.astype('float64').filled(np.nan)
        valid=np.isfinite(values)&~np.ma.getmaskarray(band)
        rgba=np.zeros((height,width,4),dtype='uint8')
        if valid.any():
            low=float(values[valid].min());high=float(values[valid].max())
            gray=np.zeros((height,width),dtype='uint8')
            gray[valid]=np.clip((values[valid]-low)*255/(high-low),0,255).astype('uint8') if high>low else 128
            rgba[:,:,:3]=gray[:,:,None];rgba[:,:,3]=valid.astype('uint8')*255
    def chunk(kind,payload):
        return struct.pack('!I',len(payload))+kind+payload+struct.pack('!I',zlib.crc32(kind+payload)&0xffffffff)
    raw=b''.join(b'\x00'+row.tobytes() for row in rgba)
    return b'\x89PNG\r\n\x1a\n'+chunk(b'IHDR',struct.pack('!IIBBBBB',width,height,8,6,0,0,0))+chunk(b'IDAT',zlib.compress(raw))+chunk(b'IEND',b'')
