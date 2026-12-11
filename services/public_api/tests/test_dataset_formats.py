import json
import zipfile
import pytest
from fastapi import HTTPException
from s3geo_public.dataset_formats import vector_data,inspect_dataset

def test_csv_points_are_real_geojson(tmp_path):
    path=tmp_path/'points.csv';path.write_text('longitude,latitude,name\n51.4,35.7,Tehran\n')
    data=vector_data(path,'.csv')
    assert data['features'][0]['geometry']['coordinates']==[51.4,35.7]
    assert inspect_dataset(path,'.csv')['feature_count']==1

def test_invalid_coordinates_and_archive_traversal_rejected(tmp_path):
    path=tmp_path/'points.csv';path.write_text('lon,lat\n500,12\n')
    with pytest.raises(HTTPException):vector_data(path,'.csv')
    path=tmp_path/'shape.zip'
    with zipfile.ZipFile(path,'w') as archive:archive.writestr('../evil.shp',b'bad')
    with pytest.raises(HTTPException):vector_data(path,'.zip')

def test_real_raster_metadata_and_bounded_png(tmp_path):
    import numpy as np
    import rasterio
    from rasterio.transform import from_origin
    from s3geo_public.dataset_formats import raster_preview
    path=tmp_path/'raster.tif'
    with rasterio.open(path,'w',driver='GTiff',width=4,height=3,count=1,dtype='uint8',crs='EPSG:4326',transform=from_origin(50,36,0.1,0.1),nodata=0) as target:
        target.write(np.array([[0,1,2,3],[4,5,6,7],[8,9,10,11]],dtype='uint8'),1)
    info=inspect_dataset(path,'.tif',True)
    assert info['previewable'] and info['analyzable']
    assert info['bounds']==pytest.approx([50,35.7,50.4,36])
    result=raster_preview(path)
    assert result[:8]==b'\x89PNG\r\n\x1a\n'

def test_large_raster_stored_and_previewable_but_not_in_memory_analyzable(tmp_path):
    import rasterio
    from rasterio.transform import from_origin
    path=tmp_path/'large.tif'
    with rasterio.open(path,'w',driver='GTiff',width=1500,height=1500,count=1,dtype='uint8',crs='EPSG:4326',transform=from_origin(0,30,0.01,0.01)):
        pass
    info=inspect_dataset(path,'.tif',True)
    assert info['readable'] and info['previewable'] and not info['analyzable']

def test_disguised_remote_gdal_formats_rejected_before_parser(tmp_path,monkeypatch):
    import geopandas
    import rasterio
    monkeypatch.setattr(geopandas,'read_file',lambda *a,**k:pytest.fail('GDAL must not parse disguised files'))
    monkeypatch.setattr(rasterio,'open',lambda *a,**k:pytest.fail('rasterio must not parse disguised files'))
    xml=b'<OGRVRTDataSource><SrcDataSource>https://internal.invalid/secret</SrcDataSource></OGRVRTDataSource>'
    for suffix in ('.gpkg','.tif'):
        path=tmp_path/('disguised'+suffix);path.write_bytes(xml)
        with pytest.raises(HTTPException):inspect_dataset(path,suffix,suffix=='.tif')
    path=tmp_path/'shape.zip'
    with zipfile.ZipFile(path,'w') as archive:archive.writestr('disguised.shp',xml)
    with pytest.raises(HTTPException):vector_data(path,'.zip')
