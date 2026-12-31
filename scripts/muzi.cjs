// 从上游固定版本取两个纯文本文件，不执行收到的内容。
const fs=require('node:fs'),path=require('node:path'),{createHash}=require('node:crypto')
const base='https://raw.githubusercontent.com/TianyiDataScience/muzi-ai-jianji-bikeng-qingdan/b2ddb0792a2ead1cb3aa56e743f8f7dc08038c4c/ai-jianji/'
const root=path.resolve(__dirname,'../.agents/skills/jensen-edit/references/muzi')
async function main(){
 fs.mkdirSync(root,{recursive:true})
 for(const [file,hash] of [['SKILL.md','22900207cb02f8220c2526d01d8fbee2990089d45ab2158f3d7d13f504f586e3'],['我的规矩.md','fd532d1c36a611b64a51901084c246f8d96ceae0f79a6463f0eccc3ce3529c3f']]){
 const dst=path.join(root,file),exists=fs.existsSync(dst)
 let bytes
 if(exists)bytes=fs.readFileSync(dst)
 else{
   const id=file==='SKILL.md'?'8bba7a75741919f47398e3fb0cff91c19a4fc00d':'099ce9fb98168dce388f2245ee5213eb0097c536'
   try{
     const r=await fetch('https://api.github.com/repos/TianyiDataScience/muzi-ai-jianji-bikeng-qingdan/git/blobs/'+id,{signal:AbortSignal.timeout(8500)})
     if(!r.ok)throw Error('GitHub '+r.status)
     bytes=Buffer.from((await r.json()).content,'base64')
   }catch{
     const r=await fetch(base+encodeURIComponent(file),{signal:AbortSignal.timeout(14000)})
     if(!r.ok)throw Error('上游响应 '+r.status)
     bytes=Buffer.from(await r.arrayBuffer())
   }
 }
 if(createHash('sha256').update(bytes).digest('hex')!==hash)throw Error('文件内容不同，已保留原文件。请核对 '+file)
 if(!exists)fs.writeFileSync(dst,bytes,{flag:'wx'})
 console.log('核对通过',file)
 }}
main().catch(e=>{console.error(e.message,'请查看 references/source.md');process.exitCode=1})
