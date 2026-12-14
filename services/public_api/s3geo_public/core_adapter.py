"""The only product boundary importing smart_spatial_system's pinned distribution."""
import json
import math
from pathlib import Path

SAFE_MODULES=['plugins.core_vector','plugins.buffer_analysis','plugins.area_perimeter_calc',
 'plugins.centroid_extractor','plugins.crs_transformer','plugins.geometry_validator',
 'plugins.attribute_statistics','plugins.spatial_query_filter','plugins.dissolve_aggregator']

def sanitize(value,root):
    if hasattr(value,'features'):
        value={'type':'FeatureCollection','features':value.features}
    elif hasattr(value,'data') and hasattr(value,'metadata'):
        value={'data':value.data,'metadata':value.metadata}
    elif hasattr(value,'tolist'):value=value.tolist()
    if isinstance(value,dict):
        return {k:sanitize(v,root) for k,v in value.items() if not any(x in k.lower() for x in ('path','storage','secret','password','token','dsn','audit','trace','config'))}
    if isinstance(value,list):return [sanitize(v,root) for v in value]
    if isinstance(value,str):
        return value.replace(str(root),'[runtime]')[:262144]
    if isinstance(value,float) and not math.isfinite(value):return None
    if value is None or isinstance(value,(bool,int,float)):return value
    return str(value)

def execute(job,root):
    from s3geo_public.store import Store
    from s3geo_public.settings import Settings
    from s3geo_public.resources import tenant_root
    settings=Settings();store=Store(settings.database_url)
    from s3geo_public.admin_settings import effective_section
    policy=job['body'].get('_policy') or {section:effective_section(store,section) for section in ('execution','capabilities')}
    if job['body'].get('operation')=='planned':
        from s3geo_public.storage import StorageService
        from s3geo_public.planning import execute_planned
        root=Path(root);root.mkdir(parents=True,exist_ok=True)
        layers={}
        for index,id in enumerate(job['body']['dataset_ids']):
            row=store.resource(str(job['owner_id']),id,'dataset')
            if str(row['project_id'])!=str(job['body']['project_id']):raise ValueError('Dataset is outside project')
            destination=root/f'input-{index}'
            StorageService(settings).materialize(str(job['owner_id']),row['data'],destination)
            if row['data'].get('format')=='geotiff':
                import rasterio
                with rasterio.open(destination) as src:
                    if src.width*src.height*src.count>2_000_000:raise ValueError('Raster exceeds in-memory analysis limit')
                    layers['layer_'+str(index+1)]={'data':src.read().tolist(),'metadata':{
                        'crs':str(src.crs),'transform':list(src.transform)[:6],
                        'width':src.width,'height':src.height,'count':src.count,'nodata':src.nodata}}
            else:
                from s3geo_public.dataset_formats import vector_data
                layers['layer_'+str(index+1)]=vector_data(destination,Path(row['data'].get('name','input.geojson')).suffix.lower())
        from s3geo_public.model_usage import ModelUsage
        usage=ModelUsage(store,str(job['owner_id']),str(job['id']),'analysis')
        result=sanitize(execute_planned(job['body']['query'],layers,settings,policy,usage=usage),root)
        output=result.get('output')
        if 'geojson' not in result and isinstance(output,dict) and output.get('type')=='FeatureCollection':
            result['warnings']=result.get('warnings',[])+['Output coordinates are available in the result file; a verified web map is unavailable.']
        result['core_version']=settings.core_version
        result['settings_revisions']=job['body'].get('_settings_revisions',{})
        return result
    row=store.resource(str(job['owner_id']),job['body']['dataset_ids'][0],'dataset')
    tenant=tenant_root(settings,job['owner_id'])
    if row['data'].get('storage_profile'):
        from s3geo_public.storage import StorageService
        Path(root).mkdir(parents=True,exist_ok=True)
        path=Path(root)/'input.geojson'
        StorageService(settings).materialize(str(job['owner_id']),row['data'],path)
    else:path=(tenant/row['data']['storage_key']).resolve()
    if not path.resolve().is_relative_to(tenant.resolve()) or path.is_symlink():raise ValueError('invalid_dataset')
    # Only owner-approved data, never caller paths, profiles, URLs or plugin configuration.
    from s3geo_public.dataset_formats import vector_data
    data=vector_data(path,Path(row['data'].get('name','input.geojson')).suffix.lower())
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
    if operation not in policy['capabilities']['enabled']:raise ValueError('Analysis operation is disabled')
    implementations={'area_perimeter':'calculate_area_perimeter','buffer':'buffer_vector_features',
                     'centroid':'extract_centroids','validate_geometry':'validate_geometries'}
    if set(policy['capabilities'].get('disabled_capabilities',[])) & {'transform_vector_crs',implementations.get(operation,'')}:
        raise ValueError('Analysis capability is disabled')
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
    return sanitize({'ok':True,'operation':operation,'summary':'Spatial analysis completed',
        'core_version':settings.core_version,'settings_revisions':job['body'].get('_settings_revisions',{}),
        'measurement_crs':str(projected),'warnings':['Measurements use a local UTM CRS. Datasets spanning several zones require an appropriate projected CRS.'],
        'geojson':{'type':'FeatureCollection','features':geographic.features}},Path(root))
