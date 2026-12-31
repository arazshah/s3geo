"""Opt-in host shell for the unchanged, checksum-verified upstream dist."""
import hashlib
import json
from pathlib import Path
from fastapi import HTTPException
from fastapi.responses import FileResponse, HTMLResponse
from fastapi.staticfiles import StaticFiles


def attach(app, settings):
    @app.get('/host/workbench-bootstrap.js', include_in_schema=False)
    def bootstrap():
        return FileResponse(Path(__file__).with_name('static')/'workbench-bootstrap.js', media_type='text/javascript', headers={'Cache-Control':'no-store'})

    if not settings.workbench_artifact_dir:
        return
    root=Path(settings.workbench_artifact_dir).resolve()
    manifest=json.loads((root/'release-manifest.json').read_text())
    if (manifest.get('version'),manifest.get('contract_version'),manifest.get('commit'),manifest.get('dirty')) != ('0.10.2','1.0.0','cc3684e8c7d08042ae60f7086b2e77b37e2dffa7',False):
        raise ValueError('Unapproved workbench manifest')
    for name,digest in manifest['files'].items():
        path=root/name
        if path.is_symlink() or not path.resolve().is_relative_to(root) or hashlib.sha256(path.read_bytes()).hexdigest()!=digest:
            raise ValueError('Invalid workbench asset')
    entrypoints=manifest.get('entrypoints',{})
    js=entrypoints.get('js',[])
    css=entrypoints.get('css',[])
    if len(js)!=1 or len(css)!=1:raise ValueError('Unsupported workbench entry inventory')
    if any(name not in manifest['files'] or not name.startswith('dist/assets/') for name in js+css):
        raise ValueError('Invalid workbench entrypoint')
    import html
    entry=html.escape('/workbench/'+js[0].removeprefix('dist/'),quote=True)
    style=html.escape('/workbench/'+css[0].removeprefix('dist/'),quote=True)
    app.mount('/workbench',StaticFiles(directory=root/'dist'),name='upstream-workbench')

    @app.get('/live',include_in_schema=False)
    def shell():
        return HTMLResponse(f'<!doctype html><html lang="en"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width, initial-scale=1"><meta name="s3geo-workbench-entry" content="{entry}"><title>S3Geo Live</title><link rel="stylesheet" href="{style}"></head><body><div id="root"></div><script type="module" src="/host/workbench-bootstrap.js"></script></body></html>',headers={'Cache-Control':'no-store','Content-Security-Policy':"default-src 'self'; script-src 'self'; style-src 'self' 'unsafe-inline'; img-src 'self' data: blob: https://*.tile.openstreetmap.org https://*.basemaps.cartocdn.com; connect-src 'self'; frame-ancestors 'none'; base-uri 'self'; form-action 'self'"})
