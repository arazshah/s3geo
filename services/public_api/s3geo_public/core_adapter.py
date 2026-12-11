"""The only product boundary importing smart_spatial_system's pinned distribution."""
import json
from pathlib import Path

SAFE_MODULES=['plugins.core_vector','plugins.buffer_analysis','plugins.area_perimeter_calc',
 'plugins.centroid_extractor','plugins.crs_transformer','plugins.geometry_validator',
 'plugins.attribute_statistics','plugins.spatial_query_filter','plugins.dissolve_aggregator']

def sanitize(value,root):
    if isinstance(value,dict):
        return {k:sanitize(v,root) for k,v in value.items() if not any(x in k.lower() for x in ('path','storage','secret','password','token','dsn','audit','trace','config'))}
    if isinstance(value,list):return [sanitize(v,root) for v in value]
    if isinstance(value,str):
        return value.replace(str(root),'[runtime]')[:262144]
    if value is None or isinstance(value,(bool,int,float)):return value
    return str(value)

def execute(job,root):
    from s3geo_public.store import Store
    from s3geo_public.settings import Settings
    from s3geo_public.resources import tenant_root
    settings=Settings();store=Store(settings.database_url)
    row=store.resource(str(job['owner_id']),job['body']['dataset_ids'][0],'dataset')
    tenant=tenant_root(settings,job['owner_id'])
    path=(tenant/row['data']['storage_key']).resolve()
    if not path.is_relative_to(tenant.resolve()) or path.is_symlink():raise ValueError('invalid_dataset')
    # Only owner-approved data, never caller paths, profiles, URLs or plugin configuration.
    data=json.loads(path.read_text(encoding='utf-8'))
    # Use pure upstream capabilities through an explicit allowlist. No NL-generated paths or SQL.
    from plugins.crs_transformer import transform_vector_crs
    from plugins.area_perimeter_calc import calculate_area_perimeter
    from plugins.buffer_analysis import buffer_vector_features
    from plugins.centroid_extractor import extract_centroids
    from plugins.geometry_validator import validate_geometries
    from geopandas import GeoDataFrame
    query=job['body']['query'].lower()
    operation=job['body'].get('operation','auto')
    if operation=='auto':
        if any(w in query for w in ('area','perimeter','مساحت','محیط')):operation='area_perimeter'
        elif any(w in query for w in ('buffer','حریم')):operation='buffer'
        elif any(w in query for w in ('centroid','مرکز هندسی')):operation='centroid'
        elif any(w in query for w in ('valid','اعتبار')):operation='validate_geometry'
        else:raise ValueError('unsupported_analysis')
    gdf=GeoDataFrame.from_features(data['features'],crs='EPSG:4326')
    projected=gdf.estimate_utm_crs()
    if projected is None:raise ValueError('metric_crs_unavailable')
    metric=transform_vector_crs(data,source_crs='EPSG:4326',target_crs=str(projected))
    if operation=='area_perimeter':out=calculate_area_perimeter(metric,source_crs=str(projected))
    elif operation=='buffer':
        distance=job['body'].get('distance_m')
        if distance is None:raise ValueError('distance_required')
        out=buffer_vector_features(metric,distance=distance,units='meters')
    elif operation=='centroid':out=extract_centroids(metric)
    elif operation=='validate_geometry':out=validate_geometries(metric)
    else:raise ValueError('unsupported_analysis')
    geographic=transform_vector_crs(out,source_crs=str(projected),target_crs='EPSG:4326')
    return sanitize({'ok':True,'operation':operation,'summary':'تحلیل مکانی انجام شد',
        'measurement_crs':str(projected),'warnings':['محاسبه در دستگاه مختصات UTM محلی انجام شده است؛ برای دادهٔ گسترده در چند ناحیه باید CRS مناسب انتخاب شود'],
        'geojson':{'type':'FeatureCollection','features':geographic.features}},Path(root))
