const fs = require('node:fs');
const vm = require('node:vm');
const assert = require('node:assert/strict');
const script = fs.readFileSync('services/public_api/s3geo_public/static/workbench-bootstrap.js', 'utf8').split('await session().catch')[0];
let clicks = 0;
const element = () => ({style:{},append(){},click(){clicks++},remove(){}});
const context = {document:{createElement:element,body:{append(){}}},window:{addEventListener(){}},location:{origin:'https://live.s3geo.com'},URL,DOMException,console};
vm.createContext(context);
vm.runInContext(script,context);
(async () => {
  const sink=context.window.__SMART_SPATIAL_HOST__.downloadSink;
  assert.equal(typeof sink,'function');
  let received=0;
  context.window.showSaveFilePicker=async () => ({createWritable:async()=>new WritableStream({write(chunk){received+=chunk.byteLength}})});
  const body=new ReadableStream({start(controller){for(let i=0;i<65;i++)controller.enqueue(new Uint8Array(1024*1024));controller.close()}});
  await sink({response:new Response(body),filename:'large.bin'});
  assert.equal(received,65*1024*1024);
  const streamingAbort=new AbortController();
  let sourceCancelled=false, destinationAborted=false;
  context.window.showSaveFilePicker=async()=>({createWritable:async()=>new WritableStream({
    write(){streamingAbort.abort()},abort(){destinationAborted=true}
  })});
  const endless=new ReadableStream({pull(controller){controller.enqueue(new Uint8Array(1024))},cancel(){sourceCancelled=true}});
  await assert.rejects(sink({response:new Response(endless),filename:'cancel.bin',signal:streamingAbort.signal}),/abort/i);
  assert.equal(sourceCancelled,true);assert.equal(destinationAborted,true);
  let cancelled=false;
  context.window.showSaveFilePicker=undefined;
  await sink({response:{url:'https://live.s3geo.com/api/spatial/files/a',body:{cancel:async()=>{cancelled=true}}},filename:'a'});
  assert.equal(cancelled,true);assert.equal(clicks,1);
  await assert.rejects(sink({response:{url:'https://evil.test/file',body:{cancel:async()=>{}}},filename:'a'}),/same-origin/);
  const aborted=new AbortController();aborted.abort();
  await assert.rejects(sink({response:new Response('x'),filename:'a',signal:aborted.signal}),/abort/i);
  context.window.showSaveFilePicker=async()=>{throw new DOMException('User cancelled','AbortError')};
  await assert.rejects(sink({response:new Response('x'),filename:'a'}),/cancelled/);
  assert.equal(clicks,1);
  console.log('Host streaming download: 65 MiB, fallback, cross-origin rejection and cancellation passed');
})().catch(error=>{console.error(error);process.exitCode=1});
