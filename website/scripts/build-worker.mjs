import fs from 'node:fs';
import path from 'node:path';
import {build} from 'esbuild';
const files={};
const types={'.html':'text/html; charset=utf-8','.js':'text/javascript; charset=utf-8','.css':'text/css; charset=utf-8','.json':'application/json; charset=utf-8','.geojson':'application/geo+json','.jpg':'image/jpeg','.svg':'image/svg+xml','.png':'image/png','.md':'text/markdown; charset=utf-8','.zip':'application/zip','.py':'text/plain; charset=utf-8'};
function walk(dir){for(const f of fs.readdirSync(dir)){const p=path.join(dir,f);if(fs.statSync(p).isDirectory())walk(p);else if(!p.endsWith('.rf.gz'))files['/'+path.relative('dist/client',p)]={body:fs.readFileSync(p).toString('base64'),type:types[path.extname(p)]||'application/octet-stream'};}}
walk('dist/client');
const code=`import {api} from './worker/api.mjs';
import {compressedModelBytes} from './worker/porcupine.mjs';
import {integrationOwner} from './worker/integration.mjs';
const assets=${JSON.stringify(files)};
export default {async fetch(request,env){const url=new URL(request.url);if(url.pathname==='/spot-python-api.zip'&&integrationOwner(request,env)!=='OWNER')return new Response('소유자 로그인이 필요합니다.',{status:401});if(url.pathname.startsWith('/api/'))return api(request,env);if(url.pathname==='/models/porcupine.rf.gz')return new Response(compressedModelBytes(),{headers:{'Content-Type':'application/gzip','Cache-Control':'public, max-age=3600'}});const file=(url.pathname==='/connect'?assets['/connect.html']:assets[url.pathname])||(url.pathname==='/lab'||url.pathname==='/rehearsal'||url.pathname==='/'?assets['/index.html']:null);if(!file)return new Response('Not found',{status:404});const bytes=Uint8Array.from(atob(file.body),c=>c.charCodeAt(0));return new Response(request.method==='HEAD'?null:bytes,{headers:{'Content-Type':file.type,'Cache-Control':url.pathname.startsWith('/assets/')?'public, max-age=31536000, immutable':'no-cache','X-Content-Type-Options':'nosniff','Referrer-Policy':'strict-origin-when-cross-origin'}});}};`;
fs.mkdirSync('dist/server',{recursive:true});
await build({stdin:{contents:code,resolveDir:process.cwd(),sourcefile:'entry.mjs'},outfile:'dist/server/index.js',bundle:true,minify:true,format:'esm',platform:'browser',target:'es2022'});
if(fs.existsSync('.openai/hosting.json')){fs.mkdirSync('dist/.openai',{recursive:true});fs.copyFileSync('.openai/hosting.json','dist/.openai/hosting.json');}else console.log('.openai/hosting.json 없음: 배포 설정 파일 복사는 건너뜀');
console.log('Worker built with '+Object.keys(files).length+' self-contained assets');
