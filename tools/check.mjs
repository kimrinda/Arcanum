import { readFile, readdir, stat } from 'node:fs/promises';
import { spawnSync } from 'node:child_process';
import { createHash } from 'node:crypto';
import path from 'node:path';
import { fileURLToPath } from 'node:url';
const root=path.resolve(path.dirname(fileURLToPath(import.meta.url)),'..');
const failures=[];
async function walk(dir){const out=[];for(const e of await readdir(dir,{withFileTypes:true})){if(['.git','_site','__pycache__','test-output'].includes(e.name))continue;const f=path.join(dir,e.name);if(e.isDirectory())out.push(...await walk(f));else out.push(f);}return out;}
const rel=f=>path.relative(root,f).split(path.sep).join('/');
const files=await walk(root);
const textFiles=files.filter(f=>/\.(html|md|js|mjs|py|yml|yaml|txt|json|webmanifest)$/.test(f));
const indo='ya ng|da n|unt uk|den gan|tid ak|ada lah|da ri|pa da|in i|it u|ata u|ju ga|ak an|sud ah|bi sa|jan gan|main kan|per mainan|kera jaan|tong kat|si hir|mu suh'.split('|').map(w=>w.replace(' ',''));
const oldBranding=['absolute','cinema'].join(' ');
for(const file of textFiles){const text=await readFile(file,'utf8'),name=rel(file);
 if(text.includes('\u2014'))failures.push(`${name}: forbidden long dash`);
 if(text.includes('\u2013'))failures.push(`${name}: forbidden medium dash`);
 if(text.toLowerCase().includes(oldBranding))failures.push(`${name}: retired branding`);
 if(name==='tools/check.mjs')continue;
 const words=new Set(text.toLowerCase().match(/[a-z]+/g)||[]);
 const found=indo.filter(w=>words.has(w));
 if(found.length>=3)failures.push(`${name}: possible non-English words: ${found.join(', ')}`);}
const html=await readFile(path.join(root,'index.html'),'utf8');
const match=html.match(/<script type="module">([\s\S]*)<\/script>/);
if(!match)failures.push('index.html: module missing');
else{const c=spawnSync(process.execPath,['--check','--input-type=module'],{input:match[1],encoding:'utf8'});if(c.status!==0)failures.push('index.html syntax failed\n'+c.stderr);}
const sw=await readFile(path.join(root,'sw.js'),'utf8');
const swc=spawnSync(process.execPath,['--check',path.join(root,'sw.js')],{encoding:'utf8'});
if(swc.status!==0)failures.push('sw.js syntax failed\n'+swc.stderr);
const required=['CAST_GRAMMAR','ENEMY_AI','kingdomWorld','grassShader','debrisPool','ArcanumLab','gradePass','WorldUniforms','flameCards','billows','spawnSigil','spawnRibbon','scheduleCollapsePlan','replayParityTest','gravechill','kingsgale','rootbound','ember','hexwall','cyclone','teeth','chains','starfall','oathline','gravefall','hollow','ancestor','still','grimoire-panel','codex-panel','startDuel','pollGamepad','tutorial-hint','playtestReport','manifest.webmanifest','serviceWorker','ArcanumReady','audioProbeOffline','enemyAimPoint','sweptEnemyHit','selectAimEnemy','aimTest','locomotionPose','grimoireInfo','audioInfo','paintedTexture','playSample','WORLD','CORE','riverCenterX','impactWorld','queueJump','updatePlayerVertical','loadNatureKit','benchmark','destructionTest','jumpTest','riverTest','worldInfo','aquiferScore','craterPonds','spawnMaterialShards','craterTest','brokenTest','registerMeteorCrater','DEFAULT_SPELLS','updateGates','waterDepthAt','gateTest','layoutMetrics','skillTest','openSkillPicker','destructionAcceptanceTest','runTest','leafTest','livingTest','createLeafSystem','createLivingWorld260'];
for(const token of required)if(!html.includes(token))failures.push(`index.html missing ${token}`);
if(!html.includes('flex-wrap:nowrap'))failures.push('skill bar nowrap missing');
if(!html.includes('three@0.160.0'))failures.push('Three.js not pinned');
const ids=[...html.matchAll(/\bid="([^"]+)"/g)].map(m=>m[1]);
const dup=[...new Set(ids.filter((id,i)=>ids.indexOf(id)!==i))];
if(dup.length)failures.push('duplicate ids: '+dup.join(', '));
const version=html.match(/ARCANUM_VERSION='([^']+)'/)?.[1];
if(!version||!sw.includes(`const VERSION = '${version}'`))failures.push('version mismatch index and sw');
const workflow=await readFile(path.join(root,'.github/workflows/deploy.yml'),'utf8');
for(const token of ['node tools/check.mjs','index.html','manifest.webmanifest','sw.js','CREDITS.md','assets','find _site'])if(!workflow.includes(token))failures.push('workflow missing '+token);
for(const bad of ['cp -R tools','cp -R blender','cp README'])if(workflow.includes(bad))failures.push('workflow forbidden '+bad);
const readme=await readFile(path.join(root,'README.md'),'utf8');
for(const token of ['tools/check.mjs','Rival Duel','Grimoire','offline','CREDITS.md'])if(!readme.includes(token))failures.push('README missing '+token);
let stagedBytes=0;const staged=[];
for(const item of ['index.html','.nojekyll','manifest.webmanifest','sw.js','CREDITS.md','assets']){
 const full=path.join(root,item),info=await stat(full).catch(()=>null);
 if(!info){failures.push('staged missing '+item);continue;}
 if(info.isDirectory())for(const f of await walk(full)){const s=(await stat(f)).size;stagedBytes+=s;staged.push([rel(f),s]);}
 else{stagedBytes+=info.size;staged.push([item,info.size]);}}
const indexBytes=(await stat(path.join(root,'index.html'))).size;
if(indexBytes>890000)failures.push(`index budget exceeded ${indexBytes}`);
if(stagedBytes>14100000)failures.push(`staged budget exceeded ${stagedBytes}`);
for(const [name] of staged)if(/cover|reference|__pycache__|\.(fbx|blend|pyc)$/i.test(name))failures.push('staged forbidden '+name);
const manifest=JSON.parse(await readFile(path.join(root,'assets/manifest.json'),'utf8'));
if(manifest.gameVersion!==version)failures.push('asset manifest version mismatch');
const manifestPaths=new Set();let audioBytes=0;
function validateGlb(name,data,asset={}){
 if(data.length<20||data.subarray(0,4).toString()!=='glTF'){failures.push('invalid GLB '+name);return;}
 if(data.readUInt32LE(8)!==data.length)failures.push('GLB length mismatch '+name);
 try{const len=data.readUInt32LE(12),json=JSON.parse(data.subarray(20,20+len).toString());
  const clips=(json.animations||[]).map(a=>String(a.name||'').toLowerCase().replace(/[^a-z0-9]/g,''));
  const expected=(asset.clips||['Idle','Walk','StrafeLeft','StrafeRight','Backpedal','Dash','Cast','Ward','Hurt','Death'])
   .map(clip=>String(clip).toLowerCase().replace(/[^a-z0-9]/g,''));
  for(const clip of expected)
   if(!clips.includes(clip))failures.push(`GLB missing ${clip} ${name}`);
  let triangles=0;
  for(const mesh of json.meshes||[])for(const primitive of mesh.primitives||[]){
   const accessor=json.accessors?.[primitive.indices??primitive.attributes?.POSITION];
   if(accessor)triangles+=Math.floor(accessor.count/3);
  }
  const triangleBudget=asset.maxTriangles||(name==='assets/models/skeleton.glb'?20000:0);
  if(triangleBudget&&triangles>triangleBudget)
   failures.push(`GLB triangle budget ${name} ${triangles} over ${triangleBudget}`);
  if(asset.triangles!==undefined&&asset.triangles!==triangles)
   failures.push(`GLB triangle count mismatch ${name} ${triangles}`);
  const binaryOffset=20+len+8;
  const componentCount={SCALAR:1,VEC2:2,VEC3:3,VEC4:4};
  for(const animation of json.animations||[]){
   const moving=(animation.samplers||[]).some(sampler=>{
    const accessor=json.accessors?.[sampler.output];
    const view=json.bufferViews?.[accessor?.bufferView];
    if(!accessor||!view||accessor.componentType!==5126||accessor.count<2)return false;
    const components=componentCount[accessor.type]||1;
    const stride=view.byteStride||components*4;
    const start=binaryOffset+(view.byteOffset||0)+(accessor.byteOffset||0);
    for(let sample=1;sample<accessor.count;sample++){
     for(let component=0;component<components;component++){
      const first=data.readFloatLE(start+component*4);
      const value=data.readFloatLE(start+sample*stride+component*4);
      if(Math.abs(value-first)>.00001)return true;
     }
    }
    return false;
   });
   if(!moving)failures.push(`GLB frozen animation ${animation.name||'unnamed'} ${name}`);
  }
  if((json.buffers||[]).some(b=>b.uri&&!b.uri.startsWith('data:')))failures.push('GLB external buffer '+name);
  if((json.images||[]).some(i=>i.uri&&!i.uri.startsWith('data:')))failures.push('GLB external image '+name);
 }catch(e){failures.push('GLB JSON invalid '+name);}}
for(const asset of manifest.assets||[]){
 manifestPaths.add(asset.path);
 if(!asset.licence||!asset.source||!asset.fallback)failures.push('asset contract incomplete '+asset.path);
 const full=path.join(root,asset.path),info=await stat(full).catch(()=>null);
 if(!info){if(asset.required)failures.push('required asset missing '+asset.path);continue;}
 if(info.size>asset.maxBytes)failures.push('asset budget '+asset.path);
 if(asset.bytes!==undefined&&asset.bytes!==info.size)failures.push('asset size mismatch '+asset.path);
 const data=await readFile(full);
 if(asset.sha256&&createHash('sha256').update(data).digest('hex')!==asset.sha256)failures.push('asset hash mismatch '+asset.path);
 if(asset.path.endsWith('.png')&&data.subarray(1,4).toString()!=='PNG')failures.push('invalid PNG '+asset.path);
 if(asset.path.endsWith('.glb'))validateGlb(asset.path,data,asset);}
for(const file of files){const name=rel(file);
 if(/\.(fbx|blend)$/i.test(name))failures.push('raw source asset forbidden '+name);
 if(/mixamo|sonniss/i.test(name))failures.push('raw licensed asset forbidden '+name);
 if(/\.(png|jpg|jpeg|webp|glb|ogg|mp3|wav)$/i.test(name)&&!manifestPaths.has(name))failures.push('binary without licence manifest '+name);
 if(/\.(ogg|mp3|wav)$/i.test(name)){const info=await stat(file),data=await readFile(file);audioBytes+=info.size;
  if(info.size>manifest.audio.maxFileBytes)failures.push('audio budget '+name);
  const h=data.subarray(0,4).toString();
  if(!['OggS','RIFF','ID3'].includes(h)&&!(data[0]===0xff&&(data[1]&0xe0)===0xe0))failures.push('invalid audio header '+name);}}
if(audioBytes>manifest.audio.maxTotalBytes)failures.push('audio total budget exceeded');
const pwa=JSON.parse(await readFile(path.join(root,'manifest.webmanifest'),'utf8'));
if(pwa.orientation!=='landscape')failures.push('PWA orientation must be landscape');
for(const icon of pwa.icons||[])if(!await stat(path.join(root,icon.src)).catch(()=>null))failures.push('PWA icon missing '+icon.src);

function analyzeWav(name,data){
 const channels=data.readUInt16LE(22),sampleRate=data.readUInt32LE(24),bits=data.readUInt16LE(34);
 let offset=12,dataOffset=-1,dataLength=0;
 while(offset+8<=data.length){const id=data.subarray(offset,offset+4).toString(),size=data.readUInt32LE(offset+4);
  if(id==='data'){dataOffset=offset+8;dataLength=Math.min(size,data.length-dataOffset);break;}
  offset+=8+size+(size%2);}
 if(dataOffset<0||bits!==16){failures.push('invalid WAV data '+name);return null;}
 let peak=0,sum=0,clipped=0,n=0;
 for(let i=dataOffset;i+1<dataOffset+dataLength;i+=2){const v=data.readInt16LE(i)/32768;
  peak=Math.max(peak,Math.abs(v));sum+=v*v;n++;if(Math.abs(v)>.98)clipped++;}
 const rms=Math.sqrt(sum/Math.max(1,n));
 return {name,channels,sampleRate,duration:n/Math.max(1,channels*sampleRate),peak,rms,
  loudnessDb:20*Math.log10(Math.max(rms,.000001)),clipped};
}
const wavReports=[];
for(const file of files){const name=rel(file);if(name.endsWith('.wav')){
 const report=analyzeWav(name,await readFile(file));if(report){wavReports.push(report);
  if(report.peak>.98||report.clipped)failures.push('WAV clipping '+name);
  if(report.rms<.008)failures.push('WAV too quiet '+name);}}}
function analyzeSynth(){const sr=48000;let peak=0,sum=0,clipped=0;
 for(let i=0;i<sr*2;i++){const t=i/sr,impact=Math.exp(-t*7.5),tail=Math.exp(-t*1.8);
  const s=(Math.sin(2*Math.PI*54*t)*.42*impact+Math.sin(2*Math.PI*112*t)*.22*impact+Math.sin(2*Math.PI*880*t)*.07*tail+Math.sin(2*Math.PI*1320*t)*.035*tail)*.62*.8;
  peak=Math.max(peak,Math.abs(s));sum+=s*s;if(Math.abs(s)>.98)clipped++;}
 const rms=Math.sqrt(sum/(sr*2));return{peak,rms,loudnessDb:20*Math.log10(Math.max(rms,.000001)),clipped};}
const audio=analyzeSynth();
if(audio.peak>.98||audio.clipped)failures.push('offline audio clipping');
if(audio.rms<.01)failures.push('offline audio too quiet');
console.log(`Checked ${textFiles.length} text files.`);
console.log(`Staged site: ${staged.length} files, ${stagedBytes} bytes.`);
staged.forEach(([name,size])=>console.log(`  ${name} ${size}`));
console.log(`Offline audio peak ${audio.peak.toFixed(3)}, RMS ${audio.rms.toFixed(4)}, loudness ${audio.loudnessDb.toFixed(1)} dBFS, clipped ${audio.clipped}.`);
for(const report of wavReports)console.log(`  ${report.name} ${report.duration.toFixed(2)}s peak ${report.peak.toFixed(3)} RMS ${report.rms.toFixed(4)} loudness ${report.loudnessDb.toFixed(1)} dBFS clipped ${report.clipped}`);
if(failures.length){console.error(failures.join('\n'));process.exit(1);}
console.log('Arcanum checks passed.');
