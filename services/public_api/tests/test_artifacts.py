import json
from pathlib import Path
from s3geo_public.worker import write_artifacts


def test_artifacts_escape_report_and_export_vector_table(tmp_path):
    result={'summary':'<script>bad()</script>', 'operations':['buffer'], 'geojson':{
        'type':'FeatureCollection','features':[{'type':'Feature','properties':{'name':'=CMD()'},
        'geometry':{'type':'Point','coordinates':[51,35]}}]}}
    files=write_artifacts(result,tmp_path)
    assert set(files)=={'result.json','output.geojson','table.csv','report.html'}
    assert '<script>' not in (tmp_path/'report.html').read_text()
    assert '&lt;script&gt;' in (tmp_path/'report.html').read_text()
    assert "'=CMD()" in (tmp_path/'table.csv').read_text()
    assert json.loads((tmp_path/'output.geojson').read_text())['features']

def test_raster_artifacts_are_georeferenced_and_previewable(tmp_path):
    result={'summary':'NDVI result','output':{'data':[[0.1,0.2],[0.3,None]],'metadata':{
        'crs':'EPSG:4326','transform':[.01,0,51,0,-.01,35],'nodata':None}}}
    files=write_artifacts(result,tmp_path)
    assert 'output.tif' in files and 'preview.png' in files
    assert (tmp_path/'preview.png').read_bytes().startswith(b'\x89PNG')
    assert json.loads((tmp_path/'result.json').read_text())['raster_bounds']==[51,34.98,51.02,35]
