import assert from 'node:assert/strict';
import {requestParentURL,requestParentPress,ParentEventSource,PRESS_CODES} from '../orchestratorgb/page/case-parent.js';

// A sandboxed frame: its document origin is opaque ("null"), its URL is the parent's.
const host={location:{origin:'null',href:'https://ha.example.invalid/api/example_panel/view/case?embed=1&transport=parent'},parent:{postMessage(message,origin,ports){
  assert.equal(message.endpoint,'layout');assert.equal(origin,'https://ha.example.invalid');
  ports[0].postMessage({url:'/api/example_panel/data/layout?authSig=synthetic'});
}}};
assert.equal(await requestParentURL('layout',host),'https://ha.example.invalid/api/example_panel/data/layout?authSig=synthetic');
// The same page without a sandbox behaves the same.
host.location.origin='https://ha.example.invalid';
assert.equal(await requestParentURL('layout',host),'https://ha.example.invalid/api/example_panel/data/layout?authSig=synthetic');
host.parent.postMessage=(message,origin,ports)=>ports[0].postMessage({url:'https://foreign.invalid/layout'});
await assert.rejects(requestParentURL('layout',host),/Invalid viewer origin/);
host.parent.postMessage=(message,origin,ports)=>ports[0].postMessage({error:true});
await assert.rejects(requestParentURL('layout',host),/could not authorize/);
let resolve, created=0, closed=0;
const listeners=[];
const source=new ParentEventSource(()=>new Promise(r=>resolve=r),()=>{created++;return {addEventListener:(...args)=>listeners.push(args),close:()=>closed++};});
const receive=()=>{};source.addEventListener('colors',receive);
await Promise.resolve();resolve('/signed');await new Promise(r=>setImmediate(r));
assert.equal(created,1);assert.deepEqual(listeners,[['colors',receive]]);source.close();assert.equal(closed,1);
const stopped=new ParentEventSource(()=>Promise.resolve('/signed'),()=>{created++;});stopped.close();
await new Promise(r=>setImmediate(r));assert.equal(created,1,'Late signing cannot reopen a hidden viewer');
let failures=0;
const failed=new ParentEventSource(()=>Promise.reject(new Error('offline')));failed.onerror=()=>failures++;
await new Promise(r=>setImmediate(r));assert.equal(failures,1);
console.log('Parent URL origin (sandboxed or not), scoped authorization, asynchronous stream startup and cancellation passed.');

// A press from inside Home Assistant: one message with a port, the contract's answer back, once.
{
  const sent=[];
  const frame=answer=>({location:{origin:'null',href:'https://ha.example.invalid/api/example_panel/view/case?embed=1&transport=parent'},
    parent:{postMessage(message,origin,ports){sent.push({message,origin,ports:ports.length});if(answer!==undefined)setTimeout(()=>ports[0].postMessage(answer),5);}}});
  const press={key:'warp:red'};
  assert.deepEqual(await requestParentPress(press,frame({ok:true})),{ok:true});
  assert.deepEqual(sent[0],{message:{type:'rgb-viewer-press',press},origin:'https://ha.example.invalid',ports:1});
  for(const code of ['refused','busy','forbidden','unavailable'])assert.deepEqual(await requestParentPress(press,frame({ok:false,error:code})),{ok:false,error:code});
  for(const odd of [{ok:false,error:'timeout'},{ok:false,error:'no idea'},{ok:'true'},'yes',null])
    assert.deepEqual(await requestParentPress(press,frame(odd)),{ok:false,error:'unavailable'},JSON.stringify(odd));
  // A card that does not know the message: no answer, and after the page's wait the code is `timeout`; nothing is sent again.
  const before=sent.length,start=Date.now();
  assert.deepEqual(await requestParentPress(press,frame(undefined),new MessageChannel(),60),{ok:false,error:'timeout'});
  assert(Date.now()-start>=55);assert.equal(sent.length,before+1,'Sent once, never again');
  // A late answer after the wait changes nothing.
  const late=frame(undefined);let port;late.parent.postMessage=(message,origin,ports)=>{port=ports[0];};
  assert.deepEqual(await requestParentPress(press,late,new MessageChannel(),20),{ok:false,error:'timeout'});
  port.postMessage({ok:true});await new Promise(r=>setTimeout(r,20));
  const top={location:{origin:'https://x.invalid',href:'https://x.invalid/case'}};top.parent=top;
  assert.deepEqual(await requestParentPress(press,top),{ok:false,error:'unavailable'},'Not in a frame: nothing to ask');
  assert.deepEqual(PRESS_CODES,['refused','busy','forbidden','unavailable','timeout']);
  console.log('Parent press: the contract\'s message and port, its answers, any other answer unavailable, the timeout\'s code, never twice: passed.');
}
