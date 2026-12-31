// Validate rendered text bounds, not just text-align on the parent.
// Run on local, trusted HyperFrames projects only.
const fs=require('node:fs'),path=require('node:path'),os=require('node:os');
const {pathToFileURL}=require('node:url');
const puppeteer=require(require.resolve('puppeteer-core',{paths:[process.cwd()]}));
const root=process.env.HYPERFRAMES_CACHE_DIR||path.join(os.homedir(),'.cache/hyperframes');
async function run(){
 const dir=process.argv[2];
 if(!dir) throw Error('请指定本地工程目录');
 const binary=process.env.CHROME_BIN||fs.readdirSync(root,{recursive:true}).map(x=>path.join(root,x)).find(x=>x.endsWith('/chrome-headless-shell')&&fs.statSync(x).isFile());
 if(!binary) throw Error('请设置 CHROME_BIN');
 const browser=await puppeteer.launch({executablePath:binary,headless:true,args:['--disable-background-networking']});
 try{
 const page=await browser.newPage();
 await page.setRequestInterception(true);
 page.on('request',r=>/^(file|data|blob):/.test(r.url())?r.continue():r.abort());
 await page.goto(pathToFileURL(path.resolve(dir,'index.html')).href,{waitUntil:'domcontentloaded'});
 const data=await page.evaluate(async()=>{
  await document.fonts.ready;
  const root=document.querySelector('[data-composition-id]'),frame=root.getBoundingClientRect(),cx=frame.left+frame.width/2;
  const rows=[...document.querySelectorAll('.caption')].map(el=>{
   const s=el.querySelector('span'),b=s.getBoundingClientRect();
   const mid=(b.left+b.right)/2;
   const range=document.createRange();range.selectNodeContents(s);
   const r=range.getBoundingClientRect(),start=Number(el.dataset.start);
   return {id:el.id,start,end:start+Number(el.dataset.duration),center:mid,delta:Math.round((mid-cx)*100)/100,
    fits:r.left>=frame.left && r.right<=frame.right && r.bottom<=frame.bottom && r.top>=frame.top && r.width>0 && r.height<=parseFloat(getComputedStyle(s).lineHeight)*1.3};
  }).sort((a,b)=>a.start-b.start);
  const bad=rows.filter((r,i)=>!r.fits||Math.abs(r.delta)>1||r.start>=r.end||(i&&rows[i-1].end-r.start>0.001));
  return {width:frame.width,height:frame.height,center:cx,count:rows.length,maxOffset:Math.max(0,...rows.map(r=>Math.abs(r.delta))),bad,rows};
 });
 console.log(JSON.stringify(data,null,2));
 if(data.bad.length||!data.count) process.exitCode=1;
 }finally{await browser.close()}
}
run().catch(e=>{console.error(e);process.exitCode=2});
