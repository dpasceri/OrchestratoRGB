import assert from 'node:assert/strict';
import {execFileSync} from 'node:child_process';
import {decodeLighting,deckReading,deckScreenReading,DeckPictures,FramePlayout,LiveConnection,ViewerActivity,pressWords} from '../orchestratorgb/page/case-live.js';

// Every light the engine registers, with distinct colors per LED; one light is
// unavailable and one reports a malformed count, so both must arrive dark.
const fixture=JSON.parse(execFileSync('python3',['-c',`
import json
from orchestratorgb.map.lighting_layout import layout
from orchestratorgb.engine.state import LIGHTS
from orchestratorgb.page.viewer_stream import lighting_frame
lights=tuple(LIGHTS.items()); l=layout(lights); lighting={}
for n,(device,count) in enumerate(lights):
    colors=[[(i*7+n)%256,(i*13+n)%256,(255-i)%256] for i in range(count)]
    lighting[device]={'led_count':count,'observed':{'status':'ok','rendered_colors':colors}}
lighting['fan-3']['observed']['status']='unavailable'
lighting['mouse']['observed']['rendered_colors']=lighting['mouse']['observed']['rendered_colors'][:3]
other=layout(lights+(('cooler',8),))
print(json.dumps({'layout':l,'lighting':lighting,'encoded':lighting_frame(l,lighting),'other':other,'otherEncoded':lighting_frame(other,lighting)}))
`],{encoding:'utf8'}));
const {layout}=fixture;
const decoded=decodeLighting(fixture.encoded,layout);
assert.equal(decoded.size,layout.devices.length,'Every light the engine reports arrives');
for(const device of layout.devices){
  const sent=fixture.lighting[device.id].observed,light=decoded.get(device.id);
  const live=sent.status==='ok'&&sent.rendered_colors.length===device.led_count;
  assert.equal(light.status,live?'ok':'unavailable',device.id);
  assert.deepEqual(light.colors,live?sent.rendered_colors:null,`${device.id}: every LED byte and protocol index survives transport`);
  assert.equal(light.kind,device.kind);
}
assert.equal(decoded.get('fan-3').status,'unavailable');assert.equal(decoded.get('mouse').status,'unavailable');
assert.equal(decodeLighting(fixture.otherEncoded,layout),null,'A frame for another layout waits for its layout');
assert.equal(decodeLighting(fixture.otherEncoded,fixture.other).get('cooler').kind,'unknown','New hardware arrives as a generic light');
assert.throws(()=>decodeLighting(fixture.encoded.slice(0,-8),layout),'A frame that does not match its layout is rejected');

class Source {
  constructor(){this.listeners=new Map();this.closed=false;}
  addEventListener(type,callback){this.listeners.set(type,callback);}
  emit(type,value,lastEventId=''){this.listeners.get(type)?.({data:type==='lighting'?value:JSON.stringify(value),lastEventId});}
  close(){this.closed=true;}
}
let now=0,offline=0,frames=0,starts=0,stops=0;const sources=[],tasks=new Set(),states=[],last=[];
const clocks=[];
const connection=new LiveConnection({onLighting:(lights,clock)=>{frames++;last.push(lights);clocks.push(clock);},onLightingState:value=>states.push(value),
  onMotion:()=>{},onLayout:()=>{},onLayoutError:()=>{},
  onOffline:()=>offline++,createSource:()=>{const source=new Source();sources.push(source);return source;},
  now:()=>now,schedule:fn=>{tasks.add(fn);return fn;},cancel:fn=>tasks.delete(fn)});
const activity=new ViewerActivity({start:()=>{starts++;connection.start();},stop:()=>{stops++;connection.stop();}});
activity.update({visible:true,pageVisible:false});assert.equal(sources.length,0);
activity.update({pageVisible:true});connection.start();assert.equal(sources.length,1);assert.equal(tasks.size,1);
sources[0].emit('lighting',fixture.encoded);assert.equal(frames,0,'Frames wait for the layout that describes them');
sources[0].emit('lighting-layout',layout);sources[0].emit('lighting',fixture.encoded);assert.equal(frames,1);
assert.deepEqual(last.at(-1).get('ram-1').colors,fixture.lighting['ram-1'].observed.rendered_colors);
assert.equal(clocks.at(-1),null,'A frame without a clock is shown at once, as before');
sources[0].emit('lighting-clock',{revision:layout.revision,frame:9,engine_ms:500});sources[0].emit('lighting',fixture.encoded);
assert.equal(clocks.at(-1).frame,9,'A pushed frame arrives with its own clock');
sources[0].emit('lighting',fixture.encoded);assert.equal(clocks.at(-1),null,'A clock belongs to one frame only');
sources[0].emit('lighting-clock',{revision:'00000000',frame:12,engine_ms:530});sources[0].emit('lighting',fixture.encoded);
assert.equal(clocks.at(-1),null,'A clock for another layout is ignored');
frames-=3;
sources[0].emit('lighting-state',{revision:layout.revision,devices:{keyboard:{mode:'onboard',status:'unavailable',reason:'onboard'}}});
assert.equal(states.at(-1).devices.keyboard.mode,'onboard');
activity.update({visible:false});assert(sources[0].closed);assert.equal(tasks.size,0);
sources[0].emit('lighting',fixture.encoded);assert.equal(frames,1,'Ignore queued frames from closed subscriptions');
activity.update({visible:true});assert.equal(sources.length,2);
now=6000;[...tasks][0]();assert.equal(sources.length,3);assert(sources[1].closed);
sources[2].emit('lighting',fixture.encoded);assert.equal(frames,1,'A new connection waits for its replayed layout');
sources[2].emit('lighting-layout',layout);sources[2].emit('lighting',fixture.encoded);assert.equal(frames,2);
sources[2].emit('heartbeat',{colors_age_ms:5001});assert.equal(frames,3);assert.equal(last.at(-1).size,0,'Stalled upstream colors go dark');
sources[2].emit('heartbeat',{colors_age_ms:0},'1000');assert.equal(frames,4);
assert.equal(last.at(-1).size,layout.devices.length,'Fresh again: the unchanged lights come back without waiting for a new frame');
sources[2].emit('heartbeat',{colors_age_ms:0},'1000');assert.equal(frames,4,'and only once');
now=12000;sources[2].emit('lighting',fixture.encoded,'1100');
assert(sources[2].closed);assert.equal(frames,4,'Discard a backlog after a network or main-thread stall');
activity.update({pageVisible:false});activity.update({visible:false});assert.equal(tasks.size,0);
assert.equal(starts,2);assert.equal(stops,2);assert(offline>=3);
// Frames bunched by the network are shown on the engine's even spacing.
const playout=new FramePlayout();
const arrivals=[0,1,2,90,91,92,93,94,95,180];      // engine every 30 ms, two late bursts
arrivals.forEach((late,i)=>playout.push(i,i*30,1000+i*30+late));
assert(playout.delay>=1&&playout.delay<=150);
playout.clear();
const steady=new FramePlayout(),sent=Array.from({length:60},(_,i)=>[i,i*30,1000+i*30+(i%5===4?24:2)]);  // jitter up to 24 ms
const shown=[];
for(let t=1000;t<2900;t+=1){while(sent.length&&sent[0][2]<=t){const [i,e]=sent.shift();steady.push(i,e,t);}const f=steady.take(t);if(f!==null)shown.push([t,f]);}
const settled=shown.filter(([,f])=>f>=10),gaps=settled.slice(1).map((s,i)=>s[0]-settled[i][0]);
assert(gaps.length>40&&gaps.every(g=>g===30),'once settled, every frame is shown exactly one engine interval after the last');
assert(steady.delay>=20&&steady.delay<=30,'the delay is the arrivals\' spread, no more');
assert.equal(new FramePlayout().take(5),null);
console.log('Lossless Python/JS lighting round-trip for every light, layout matching, reconnection, stale data, and hidden/off-screen shutdown passed.');

// The deck's pictures (the stream's deck and deck-screen events): small JPEG stills the app drew.
{
const b64=s=>Buffer.from(s).toString('base64');
const keysOf=(...names)=>Array.from({length:12},(_,k)=>names[k]===undefined?null:names[k]);
const main=keysOf(null,null,null,b64('claude'),b64('terminal'),b64('chatgpt'),b64('monitor'),b64('saver'),b64('door'),b64('ember'),b64('beads'),b64('firefly'));
assert.deepEqual(deckReading({revision:'1',present:true,page:'main',level:.5,keys:main}),{present:true,level:.5,keys:main,names:Array(12).fill(null),dials:{}},
  'An event from before presses: pictures, nothing pressable');
assert.deepEqual(deckReading({present:false}),{present:false,level:null,keys:Array(12).fill(null),names:Array(12).fill(null),dials:{}},'No deck: no pictures');
for(const bad of [null,undefined,7,'deck',[],{present:true},{present:true,keys:main.slice(0,11)},{present:'yes',keys:main},{keys:main}])
  assert.equal(deckReading(bad),null,`ignored: ${JSON.stringify(bad)}`);
assert.deepEqual(deckReading({present:true,level:'bright',keys:keysOf(7,'not base64!',{},b64('ok'))}).keys.slice(0,4),[null,null,null,b64('ok')],'A malformed still is no picture');
assert.equal(deckReading({present:true,level:3,keys:main}).level,1);
assert.deepEqual(deckScreenReading({jpeg:b64('screen'),width:240,height:128}),{jpeg:b64('screen')});
assert.deepEqual(deckScreenReading({jpeg:null}),{jpeg:null});
for(const bad of [null,{},{jpeg:7},{jpeg:'%%'},{jpeg:''}])assert.equal(deckScreenReading(bad),null);

const tick=()=>new Promise(resolve=>setTimeout(resolve,0));
const decoded=[],pending=[],drawn=[],screens=[],shows=[];
let failing=new Set(),held=false;
const pictures=new DeckPictures({
  decode:url=>{decoded.push(url);if(held)return new Promise((resolve,reject)=>pending.push({url,resolve,reject}));
    return failing.has(url)?Promise.reject(new Error('bad')):Promise.resolve({url});},
  drawKey:(key,image,level)=>drawn.push([key,image.url,level]),drawScreen:image=>screens.push(image.url),show:value=>shows.push(value)});
const shown=()=>shows.at(-1)?.shown.map((on,k)=>on?k:null).filter(k=>k!==null)??[];
pictures.onDeck({revision:'a',present:true,page:'main',level:1,keys:main});await tick();
assert.equal(decoded.length,9,'Each new still is decoded once');
assert(decoded.every(url=>url.startsWith('data:image/jpeg;base64,')),'from a data: URL');
assert.deepEqual(shown(),[],'Not before the deck\'s light is live');
pictures.setLive(true);assert.deepEqual(shown(),[3,4,5,6,7,8,9,10,11]);
pictures.onDeck({revision:'a',present:true,page:'main',level:1,keys:main});await tick();
assert.equal(decoded.length,9,'The same stills again: nothing decoded');
const showsBefore=shows.length;
pictures.onDeck({revision:'b',present:true,page:'main',level:.4,keys:main});await tick();
assert.equal(decoded.length,9,'A brightness change decodes nothing');
assert.deepEqual(drawn.slice(-9).map(([key,,level])=>[key,level]),[3,4,5,6,7,8,9,10,11].map(key=>[key,.4]),'and draws each picture again at its level');
assert.equal(shows.length,showsBefore,'which keys show is unchanged');
const theme=[...main];theme[9]=b64('ember asleep');theme[10]=b64('beads awake');theme[7]=null;
pictures.onDeck({revision:'c',present:true,page:'main',level:.4,keys:theme});await tick();
assert.deepEqual(decoded.slice(9).map(url=>atob(url.split(',')[1])),['ember asleep','beads awake'],'Only what changed is decoded');
assert.deepEqual(shown(),[3,4,5,6,8,9,10,11],'A key whose still is null shows its colour again');
assert.deepEqual(drawn.slice(-2).map(([key,url,level])=>[key,atob(url.split(',')[1]),level]),[[9,'ember asleep',.4],[10,'beads awake',.4]]);
// A newer still before the older one is decoded: the older is never drawn.
held=true;const late=[...theme];late[11]=b64('one');pictures.onDeck({revision:'d',present:true,page:'main',level:.4,keys:late});
late[11]=b64('two');pictures.onDeck({revision:'e',present:true,page:'main',level:.4,keys:late});
assert.equal(pending.length,2);pending[1].resolve({url:pending[1].url});await tick();pending[0].resolve({url:pending[0].url});await tick();
assert.equal(atob(drawn.at(-1)[1].split(',')[1]),'two','A superseded still is dropped');
assert(!drawn.some(([,url])=>url.endsWith(b64('one'))));held=false;pending.length=0;
// One that cannot be decoded is no picture.
const broken=[...late];broken[3]=b64('broken');failing.add('data:image/jpeg;base64,'+b64('broken'));
pictures.onDeck({revision:'f',present:true,page:'main',level:.4,keys:broken});await tick();
assert(!shown().includes(3),'An undecodable still shows the key\'s colour');
for(const bad of [undefined,null,'x',{present:true,keys:[]},{present:'maybe'}])pictures.onDeck(bad);
assert(shown().length>0,'Malformed events are ignored');
// The screen.
pictures.onScreen({revision:'s1',jpeg:b64('screen 1'),width:240,height:128});await tick();
assert.equal(shows.at(-1).strip,true);assert.equal(screens.length,1);
pictures.onScreen({revision:'s1',jpeg:b64('screen 1'),width:240,height:128});await tick();assert.equal(screens.length,1,'An unchanged screen is not decoded again');
pictures.onScreen({jpeg:'%%'});pictures.onScreen(undefined);assert.equal(shows.at(-1).strip,true,'A malformed screen event is ignored');
pictures.onScreen({jpeg:null});assert.equal(shows.at(-1).strip,false,'No picture of the screen: dark');
pictures.onScreen({revision:'s2',jpeg:b64('screen 2'),width:240,height:128});await tick();assert.equal(shows.at(-1).strip,true);
// Offline, a stale stream and a missing deck show nothing; a replay shows them again without decoding.
const before=decoded.length;
pictures.offline();assert.deepEqual(shown(),[]);assert.equal(shows.at(-1).strip,false);
pictures.onDeck({revision:'f',present:true,page:'main',level:.4,keys:broken});await tick();
assert.equal(decoded.length,before,'The replayed stills come back without decoding');assert(shown().length>0);
pictures.setLive(false);assert.deepEqual(shown(),[],'The deck\'s light not live (a stale stream): no pictures');
pictures.setLive(true);assert(shown().length>0);
pictures.onDeck({revision:'g',present:false,page:null,level:null,keys:Array(12).fill(null)});
assert.deepEqual(shown(),[],'present: false');assert.equal(shows.at(-1).strip,false);
// The connection hands both events over, and a malformed one is not a broken stream.
const got=[],deckSources=[];
const deckConnection=new LiveConnection({onLighting(){},onMotion(){},onLayout(){},onLayoutError(){},onOffline(){},
  onDeck:value=>got.push(['deck',value]),onDeckScreen:value=>got.push(['deck-screen',value]),
  createSource:()=>{const source=new Source();deckSources.push(source);return source;},now:()=>0,schedule:()=>1,cancel(){}});
deckConnection.start();
deckSources[0].emit('deck',{revision:'a',present:true,page:'main',level:1,keys:main});
deckSources[0].listeners.get('deck')({data:'{not json',lastEventId:''});
deckSources[0].emit('deck-screen',{revision:'s',jpeg:b64('x'),width:240,height:128});
assert.deepEqual(got.map(([name,value])=>[name,value?.revision]),[['deck','a'],['deck',undefined],['deck-screen','s']]);
assert(!deckSources[0].closed,'A malformed deck event leaves the stream open');
// A page against a viewer that never sends them: nothing happens.
const quiet=new DeckPictures({decode:()=>{throw new Error('never');}});quiet.setLive(true);quiet.offline();
console.log('Deck stills: shapes, decoding only what changed, colours back on null, brightness without decoding, stale decodes dropped, offline/stale/missing deck dark, malformed events ignored: passed.');
}

// Pressing: a tap presses only what the app names in the deck event, only while the deck is shown.
{
  const b64=s=>Buffer.from(s).toString('base64');
  const names=[null,null,null,null,null,null,null,null,'warp:open',null,'themes:open',null];
  const keys=Array.from({length:12},(_,k)=>k<3?null:b64(`still ${k}`));
  const event={revision:'a',present:true,page:'main',level:1,keys,names,dials:{left:{sets:'brightness',value:'80 %'},right:{sets:'fans',value:'50 %'}}};
  const read=deckReading(event);
  assert.deepEqual(read.names,names);assert.deepEqual(read.dials,{left:{sets:'brightness',value:'80 %'},right:{sets:'fans',value:'50 %'}});
  assert.deepEqual(deckReading({...event,names:['theme:ember ',7,'key 9','warp:Open','claude','theme:x'].concat(Array(5).fill(null),['warp:red'])}).names,
    Array(11).fill(null).concat(['warp:red']),'Anything not a name the app gives is no name');
  assert.deepEqual(deckReading({...event,names:names.slice(1)}).names,Array(12).fill(null));
  assert.deepEqual(deckReading({...event,dials:{left:{sets:'volume',value:'1'},right:{sets:'brightness',value:''},middle:{sets:'brightness',value:'1 %'}}}).dials,{},
    'A dial is pressable only as the app lists it');
  const pictures=new DeckPictures({decode:url=>Promise.resolve({url})});
  pictures.onDeck(event);
  assert.equal(pictures.pressName(10),null,'Not while the deck\'s light is not live');
  pictures.setLive(true);
  assert.deepEqual(Array.from({length:12},(_,k)=>pictures.pressName(k)),names);
  assert.equal(pictures.pressName(4),null,'The terminal key presses nothing');
  assert.equal(pictures.pressName('9'),null);assert.equal(pictures.pressName(12),null);
  assert.deepEqual(pictures.dialInfo('left'),{sets:'brightness',value:'80 %'});
  assert.deepEqual(pictures.dialInfo('right'),{sets:'fans',value:'50 %'},'Both knobs, as the app lists them');
  assert.equal(pictures.dialInfo('middle'),null);
  assert.equal(pictures.dialInfo('__proto__'),null);
  const page=['warp:red','warp:back','warp:white','warp:orange','warp:off','warp:pink','warp:yellow','warp:theme','warp:purple','warp:green','warp:cyan','warp:blue'];
  pictures.onDeck({...event,revision:'b',page:'time-warp',names:page,dials:{left:{sets:'blades',value:'standing still'}}});
  assert.equal(pictures.pressName(9),'warp:green','A flip changes the names with the pictures');
  assert.equal(pictures.dialInfo('left').sets,'blades');
  const sheet=[null,'themes:back','themes:next','theme:ember','theme:beads','theme:firefly'].concat(Array(6).fill(null));
  pictures.onDeck({...event,revision:'c',page:'themes',names:sheet});
  assert.deepEqual(Array.from({length:12},(_,k)=>pictures.pressName(k)),sheet,'The theme page: Back, an arrow, and each theme by its own name');
  assert.equal(deckReading({...event,names:['themes:Open','themes:','themes:a','theme:averyveryverylongname'].concat(Array(8).fill(null))}).names.every(name=>name===null),true);
  pictures.offline();assert.equal(pictures.pressName(9),null,'Offline: nothing pressable');
  pictures.onDeck({...event,revision:'b',page:'time-warp',names:page});pictures.setLive(false);assert.equal(pictures.pressName(1),null,'A stale stream: nothing pressable');
  pictures.setLive(true);pictures.onDeck({present:false});assert.equal(pictures.pressName(1),null);assert.equal(pictures.dialInfo('left'),null);
  // A failed press's code in the page's own words, the same standalone and in Home Assistant.
  for(const code of ['refused','busy','forbidden','unavailable'])assert.equal(pressWords(code,true),pressWords(code,false));
  assert.equal(pressWords('timeout',true),'Pressing from here needs the Home Assistant side to be updated.');
  assert.match(pressWords('timeout',false),/may still have happened/);
  assert.equal(pressWords('something new'),pressWords('unavailable'));assert.equal(pressWords('constructor'),pressWords('unavailable'));
  assert.equal(new Set(['refused','busy','forbidden','unavailable','timeout'].map(code=>pressWords(code,true))).size,5);
  console.log('Pressing: names only from the event, only while the deck is shown, both knobs as the app lists them, codes in plain words: passed.');
}
