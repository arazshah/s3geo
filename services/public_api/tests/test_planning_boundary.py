import pytest
from types import SimpleNamespace
from s3geo_public.planning import validate_plan, capability_inventory


def node(name='buffer_vector_features',params=None):
    return SimpleNamespace(capability_name=name,static_params=params or {})


def test_plan_denies_unsafe_capabilities_and_parameters():
    registry=SimpleNamespace(registered_capability_names=lambda:['buffer_vector_features'])
    with pytest.raises(ValueError,match='capability'):
        validate_plan(SimpleNamespace(nodes=[node('load_local_vector')]),registry)
    with pytest.raises(ValueError,match='parameter'):
        validate_plan(SimpleNamespace(nodes=[node(params={'output_dir':'/tmp'})]),registry)
    validate_plan(SimpleNamespace(nodes=[node(params={'distance':500})]),registry)


def test_plan_limits_nodes_and_applies_admin_denials():
    registry=SimpleNamespace(registered_capability_names=lambda:['buffer_vector_features'])
    with pytest.raises(ValueError):
        validate_plan(SimpleNamespace(nodes=[node()]*65),registry)
    with pytest.raises(ValueError):
        validate_plan(SimpleNamespace(nodes=[node()]),registry,['buffer_vector_features'])


def test_actual_inventory_contains_computation_and_excludes_external_io():
    result=capability_inventory()
    names={c['name'] for c in result}
    assert 'buffer_vector_features' in names
    assert 'load_local_vector' not in names
    assert 'fetch_postgis_sql_layer' not in names

def test_real_upstream_multistep_plan_executes_with_untrusted_request_framing(monkeypatch):
    import json
    from s3geo_public.planning import execute_planned
    from orchestrator.planning import llm_spec_generator as llm
    from s3geo_public.settings import Settings
    plan={'raw_query':'Create a centroid after transforming coordinates','goal':'Projected centroids',
          'entities':[{'ref':'layer_1','kind':'vector'}],
          'operations':[
              {'op':'crs_transform','inputs':{'vector':'layer_1'},'params':{'target_crs':'EPSG:32639','source_crs':'EPSG:4326'},'output':'metric'},
              {'op':'centroids','inputs':{'vector':'metric'},'params':{},'output':'centers'}],
          'outputs':[{'kind':'vector_layer','source':'centers','config':{}}]}
    client=llm.StaticLLMClient(json.dumps(plan))
    monkeypatch.setattr('s3geo_public.llm_client.HostLLMClient',lambda **kwargs:client)
    settings=Settings(issuer='https://auth.s3geo.com/realm',audience='https://mcp.s3geo.com/mcp',llm_api_key='test-only')
    data={'type':'FeatureCollection','features':[{'type':'Feature','geometry':{'type':'Point','coordinates':[51,35]},'properties':{}}]}
    result=execute_planned('Make centroids',{'layer_1':data},settings,{'execution':{'llm_enabled':True},'capabilities':{'disabled_capabilities':[]}})
    assert result['ok'] is True
    assert result['operations']==['crs_transform','centroids']
    assert result['geojson']['features'][0]['geometry']['coordinates']==pytest.approx([51,35],abs=1e-5)
    assert result['measurement_crs']=='EPSG:32639'
    assert any('UNTRUSTED_USER_REQUEST_BEGIN' in str(message) for message in client.last_messages)
