"""Real API, PostgreSQL, worker subprocess and pinned GIS capability; IdP is a test double."""
import json,os,subprocess,sys,time
from test_web_auth import web,login

def test_upload_analysis_worker_result_and_download(web):
    client,store=web;login(client)
    me=client.get('/api/v1/auth/me').json()
    headers={'Origin':'https://mcp.s3geo.com','X-CSRF-Token':me['csrf_token']}
    project=client.post('/api/v1/projects',json={'name':'integration'},headers=headers).json()
    data={'type':'FeatureCollection','features':[{'type':'Feature','properties':{'name':'one'},'geometry':{'type':'Polygon','coordinates':[[[51,35],[51.001,35],[51.001,35.001],[51,35.001],[51,35]]]}}]}
    uploaded=client.post('/api/v1/uploads/vector',data={'project_id':project['id']},files={'file':('one.geojson',json.dumps(data),'application/geo+json')},headers=headers)
    assert uploaded.status_code==201
    response=client.post('/api/v1/analysis-jobs',json={'project_id':project['id'],'dataset_ids':[uploaded.json()['id']],
        'query':'مساحت قطعه را حساب کن','operation':'area_perimeter','idempotency_key':'e2e'},headers=headers)
    assert response.status_code==202
    id=response.json()['id'];settings=client.app.state.settings
    env=os.environ.copy()
    for key in ('issuer','audience','database_url','session_key','token_pepper','web_client_id','web_client_secret','runtime_dir'):
        env['S3GEO_'+key.upper()]=str(getattr(settings,key))
    worker=subprocess.Popen([sys.executable,'-m','s3geo_public.worker'],env=env,stdout=subprocess.PIPE,stderr=subprocess.STDOUT)
    try:
        deadline=time.monotonic()+30
        while time.monotonic()<deadline:
            job=client.get('/api/v1/analysis-jobs/'+id).json()
            if job['status'] in ('succeeded','failed'):break
            time.sleep(.2)
        assert job['status']=='succeeded',job
        result=client.get('/api/v1/analysis-jobs/'+id+'/results').json()
        assert result['artifacts'][0]['download_url'].endswith('/result.json')
        output=client.get(result['artifacts'][0]['download_url'])
        assert output.status_code==200
        assert output.json()['geojson']['features']
        assert output.json()['ok'] is True
    finally:
        worker.terminate()
        try:worker.communicate(timeout=5)
        except subprocess.TimeoutExpired:worker.kill();worker.communicate(timeout=5)
