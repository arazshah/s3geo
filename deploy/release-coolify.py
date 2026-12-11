"""Release validated images to the single authorized Coolify application."""
import json
import os
import re
import urllib.request

APP = 'wuo9zzslemzb8cwuzwx9obgy'
BASE = 'https://srv.araz.me/api/v1'
sha = os.environ['RELEASE_SHA']
assert re.fullmatch(r'[a-f0-9]{40}', sha)
token = os.environ['COOLIFY_TOKEN']
if not token:
    raise SystemExit('Missing S3GEO_COOLIFY_TOKEN secret')

def request(path, method, data=None):
    body = json.dumps(data).encode() if data is not None else None
    req = urllib.request.Request(BASE + path, data=body, method=method, headers={
        'Authorization': 'Bearer ' + token, 'Content-Type': 'application/json'})
    with urllib.request.urlopen(req, timeout=60) as response:
        return json.load(response)

request('/applications/' + APP + '/envs', 'PATCH', {
    'key': 'S3GEO_IMAGE_TAG', 'value': sha, 'is_buildtime': False, 'is_runtime': True})
request('/deploy', 'POST', {'uuid': APP, 'force': False})
print('S3Geo deployment queued for ' + sha)
