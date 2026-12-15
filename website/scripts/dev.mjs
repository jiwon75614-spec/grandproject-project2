import {spawn} from 'node:child_process';
const run=(args)=>spawn(process.execPath,args,{stdio:'inherit',env:{...process.env,WRANGLER_SEND_METRICS:'false'}});
await new Promise((resolve,reject)=>{const p=run(['node_modules/wrangler/bin/wrangler.js','d1','migrations','apply','wander-local','--local']);p.on('exit',c=>c===0?resolve():reject(Error('D1 migration failed')));});
const worker=run(['node_modules/wrangler/bin/wrangler.js','dev','--port','8787','--ip','127.0.0.1','--inspector-port','0']);
const vite=run(['node_modules/vite/bin/vite.js','--host','0.0.0.0','--port',process.env.PORT||'3000',...process.argv.slice(2)]);
for(const sig of ['SIGINT','SIGTERM'])process.on(sig,()=>{worker.kill(sig);vite.kill(sig);process.exit();});
