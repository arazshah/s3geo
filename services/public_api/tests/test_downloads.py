import json
from uuid import uuid4
from test_web_auth import web,login

def test_owned_output_download_and_foreign_job(web):
    client,store=web;login(client)
    user=client.get('/api/v1/auth/me').json()
    owner=user['user_id']
    prj=store.create_resource(owner,'project',{'name':'one'})
    ds=store.create_resource(owner,'dataset',{'name':'one'},prj['id'])
    job=store.submit(owner,{'project_id':str(prj['id']),'dataset_ids':[str(ds['id'])],'query':'test','idempotency_key':str(uuid4())})
    root=__import__('pathlib').Path(client.app.state.settings.runtime_dir)/'tenants'/owner/'jobs'/str(job['id'])
    root.mkdir(parents=True);(root/'result.json').write_text('{"ok":true}')
    with store.connection() as c:c.execute("UPDATE jobs SET status='succeeded' WHERE id=%s",(job['id'],))
    response=client.get('/api/v1/analysis-jobs/'+str(job['id'])+'/files/result.json')
    assert response.status_code==200
    assert response.headers['cache-control']=='no-store'
    foreign=store.create_resource(str(uuid4()),'project',{'name':'private'})
    assert client.get('/api/v1/analysis-jobs/'+str(foreign['id'])+'/files/result.json').status_code==404
