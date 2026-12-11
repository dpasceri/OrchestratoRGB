// An embedding app signs its own read-only API URLs. Credentials stay in memory.
// The embedding app may show this page in a sandboxed frame whose document has
// an opaque ("null") origin, so the parent's origin is taken from this page's
// own URL, which the parent served; links resolve against that URL too.
const pageOrigin = host => new URL(host.location.href).origin;

export function requestParentURL(endpoint, host=window, channel=new MessageChannel()) {
  if(host.parent===host)return Promise.reject(new Error('Open this viewer through its parent app.'));
  return new Promise((resolve,reject)=>{
    const finish=(error,value)=>{clearTimeout(timer);channel.port1.close();error?reject(error):resolve(value);};
    const timer=setTimeout(()=>finish(new Error('The parent app did not connect.')),10000);
    channel.port1.onmessage=event=>{
      try{
        if(event.data?.error)throw new Error('The parent app could not authorize the viewer.');
        const url=new URL(event.data.url,host.location.href);
        if(url.origin!==pageOrigin(host)||url.username||url.password)throw new Error('Invalid viewer origin.');
        finish(null,url.href);
      }catch(error){finish(error);}
    };
    host.parent.postMessage({type:'rgb-viewer-url',endpoint},pageOrigin(host),[channel.port2]);
  });
}

// A press on the drawn deck, from inside the embedding app: one message to the
// parent card, {type: 'rgb-viewer-press', press}, `press` exactly one of the
// shapes every hop checks ({key}, {dial, turn} or {dial, press: true}), with a
// MessagePort for the answer: {ok: true} (accepted) or {ok: false, error: code}.
// The card presses as the logged-in user; this page never holds a credential.
// Sent once and never again: a press that got no answer may still have happened.
// A card that does not know the message never answers; after `wait` (the
// page's 10 s, longer than every hop behind it) that is the code `timeout`.
// Resolves {ok: true} or {ok: false, error: one of PRESS_CODES}, never rejects.
export const PRESS_CODES=['refused','busy','forbidden','unavailable','timeout'];
export function requestParentPress(press, host=window, channel=new MessageChannel(), wait=10000) {
  if(host.parent===host)return Promise.resolve({ok:false,error:'unavailable'});
  return new Promise(resolve=>{
    const finish=answer=>{clearTimeout(timer);channel.port1.onmessage=null;channel.port1.close();resolve(answer);};
    const timer=setTimeout(()=>finish({ok:false,error:'timeout'}),wait);
    channel.port1.onmessage=event=>{
      const code=event.data?.error;
      finish(event.data?.ok===true?{ok:true}:{ok:false,error:PRESS_CODES.includes(code)&&code!=='timeout'?code:'unavailable'});
    };
    host.parent.postMessage({type:'rgb-viewer-press',press},pageOrigin(host),[channel.port2]);
  });
}

// LiveConnection needs an EventSource immediately; signing is asynchronous.
export class ParentEventSource {
  constructor(getURL=()=>requestParentURL('stream'),createSource=url=>new EventSource(url)) {
    this.listeners=[];this.closed=false;this.source=null;
    Promise.resolve().then(getURL).then(url=>{
      if(this.closed)return;
      this.source=createSource(url);
      for(const [type,callback] of this.listeners)this.source.addEventListener(type,callback);
      this.source.onerror=event=>this.onerror?.(event);
    }).catch(()=>{if(!this.closed)this.onerror?.();});
  }
  addEventListener(type,callback){this.listeners.push([type,callback]);this.source?.addEventListener(type,callback);}
  close(){this.closed=true;this.source?.close();}
}
