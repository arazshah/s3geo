from test_web_auth import web, login


def test_public_catalog_and_owner_validation(web):
    client,store=web
    result=client.get('/api/v1/capabilities')
    assert result.status_code==200
    assert 'buffer_vector_features' in {row['name'] for row in result.json()['capabilities']}
    assert result.json()['planned_enabled'] is False
    assert client.get('/api/v1/site').json()['announcement']==''
    login(client)
    me=client.get('/api/v1/auth/me').json()
    headers={'Origin':'https://mcp.s3geo.com','X-CSRF-Token':me['csrf_token']}
    response=client.post('/api/v1/planner/intent',headers=headers,json={
        'project_id':'00000000-0000-0000-0000-000000000001',
        'dataset_ids':[],'query':'Inspect my data','operation':'planned'})
    assert response.status_code==404

def test_raster_is_not_claimed_compatible_with_vector_operations(web):
    client,store=web;login(client)
    me=client.get('/api/v1/auth/me').json()
    project=store.create_resource(me['user_id'],'project',{'name':'Raster project'})
    dataset=store.create_resource(me['user_id'],'dataset',{'name':'raster.tif','format':'geotiff','analyzable':True},project['id'])
    headers={'Origin':'https://mcp.s3geo.com','X-CSRF-Token':me['csrf_token']}
    payload={'project_id':str(project['id']),'dataset_ids':[str(dataset['id'])],'query':'Area','operation':'area_perimeter'}
    response=client.post('/api/v1/planner/intent',headers=headers,json=payload)
    assert response.status_code==200
    assert response.json()['can_run'] is False
    assert client.post('/api/v1/analysis-jobs',headers=headers,json=payload|{'idempotency_key':'raster-denied'}).status_code==422
