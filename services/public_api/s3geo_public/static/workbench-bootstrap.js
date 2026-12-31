// Host configuration is separate from the immutable upstream release.
const notice = document.createElement('aside');
notice.style.cssText = 'position:fixed;top:8px;right:8px;z-index:10000;background:#102633;color:white;padding:12px;border-radius:8px;font:14px sans-serif';
notice.hidden = true;
const message = document.createElement('span');
const login = document.createElement('a');
login.textContent = ' Sign in';
login.href = '/api/v1/auth/login?return_to=/live';
login.target = '_blank';
login.rel = 'noopener';
notice.append(message, login);
document.body.append(notice);
let csrf;
async function session() {
  const response = await fetch('/api/v1/auth/me', {credentials:'same-origin',redirect:'error',cache:'no-store'});
  if (!response.ok) { csrf = undefined; throw new Error('Sign in to continue. Your work stays open in this tab.'); }
  csrf = (await response.json()).csrf_token;
  notice.hidden = true;
}
window.addEventListener('focus', () => session().catch(error => {message.textContent=error.message;notice.hidden=false;}));
async function downloadSink({response, filename, signal}) {
  const cancel = async () => { await response.body?.cancel().catch(() => {}); };
  if (signal?.aborted) {
    await cancel();
    throw new DOMException('Download aborted', 'AbortError');
  }
  if (window.showSaveFilePicker && response.body) {
    let handle;
    try {
      handle = await window.showSaveFilePicker({suggestedName:filename});
    } catch (error) {
      // The response arrives after fetch: some browsers no longer grant activation.
      // Only that capability failure falls back; cancelling the picker stays cancelled.
      if (!['SecurityError', 'NotAllowedError'].includes(error.name)) {
        await cancel();
        throw error;
      }
    }
    if (handle) {
      let writable;
      try {
        if (signal?.aborted) throw new DOMException('Download aborted', 'AbortError');
        writable = await handle.createWritable();
        await response.body.pipeTo(writable, signal ? {signal} : {});
      } catch (error) {
        if (!response.body.locked) await cancel();
        if (writable && !writable.locked) await writable.abort().catch(() => {});
        throw error;
      }
      return;
    }
  }
  // Native downloads stream to disk using the same authenticated session cookie.
  // Release the initial fetch before handing ownership to the browser manager.
  await cancel();
  const url = new URL(response.url, location.origin);
  if (url.origin !== location.origin || !url.pathname.startsWith('/api/spatial/')) {
    throw new Error('A same-origin workspace download URL is required.');
  }
  if (signal?.aborted) throw new DOMException('Download aborted', 'AbortError');
  const link = document.createElement('a');
  link.href = url.href;
  link.download = filename;
  document.body.append(link);
  link.click();
  link.remove();
  message.textContent = 'Download handed to your browser. Check progress or cancel in its Downloads manager.';
  notice.hidden = false;
}
window.__SMART_SPATIAL_HOST__ = {
  baseUrl:'/api/spatial',
  accountUrl:'/account',
  capabilities:{scopedHistory:true,adaptiveRuns:false},
  listHistory:async ({project_id,cursor}) => {
    if (!project_id) return {items:[],next_cursor:null};
    const url=new URL('/api/spatial/history',location.origin);
    url.searchParams.set('project_id',project_id);
    if (cursor) url.searchParams.set('cursor',cursor);
    const response=await fetch(url,{credentials:'same-origin',redirect:'error',cache:'no-store'});
    if (!response.ok) throw new Error('Project history is unavailable.');
    return response.json();
  },
  downloadSink,
  policy:{'plugins.write':false,'plugins.config.read':false,'plugins.config.write':false,'weights.write':false},
  getHeaders:async () => {if (!csrf) await session();return {'X-CSRF-Token':csrf};},
  onAuthError:({status}) => {
    message.textContent=status===401?'Your session expired. Sign in, then return to this tab.':'This operation is not allowed by your workspace policy.';
    notice.hidden=false;
    if(status===401) csrf=undefined;
  }
};
await session().catch(error => {message.textContent=error.message;notice.hidden=false;});
// The release entry is supplied by the verified host shell, never by URL input.
await import(document.querySelector('meta[name="s3geo-workbench-entry"]').content);
