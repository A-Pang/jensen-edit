// 在已复核的本机工程旁整理待审材料，不接入平台账号。
const fs=require('node:fs'), path=require('node:path'), os=require('node:os')
const {execFileSync:run}=require('node:child_process')
const {pathToFileURL}=require('node:url')
const puppeteer=require(require.resolve('puppeteer-core',{paths:[process.cwd()]}))
const [root,meta,out]=process.argv.slice(2)
const read=p=>JSON.parse(fs.readFileSync(p,'utf8'))
const url=(type,b)=>'data:'+type+';base64,'+b.toString('base64')
async function main(){
 if(!root||!meta||!out)throw Error('release.cjs 成片工程目录 本期文案.json 新目录')
 const file=n=>path.resolve(root,n), assets=file('project/assets')
 const conf=read(meta),v=file('render.mp4')
 for(const k of ['first','second','title','description','shot'])if(typeof conf[k]!=='string'||!conf[k].trim())throw Error('请补全 '+k)
 if(!/^(host\d+|demo\d+_\d+)\.mp4$/.test(conf.shot)||!Number.isFinite(conf.at)||conf.at<0)throw Error('请指定已复核的工程素材和秒数')
 if(fs.existsSync(out))throw Error('已有同名目录，请换个版本号')
 const center=read(file('center.json')),check=read(file('check.json'))
 if(!check.ok||check.browserSkipped||!center.count||center.bad.length||fs.existsSync(file('review-frames.json')))throw Error('先复核视频、字幕和遮脸提示')
 if(fs.statSync(file('audit.md')).mtimeMs<fs.statSync(v).mtimeMs)throw Error('成片已改动，请重新验收')
 const defaults=read(path.resolve(__dirname,'../assets/daily.json'))
 const style=fs.existsSync(file('style.json'))?read(file('style.json')):defaults
 const capture=run('ffmpeg',['-v','error','-ss',String(conf.at),'-i',path.join(assets,conf.shot),'-frames:v','1','-f','image2pipe','-vcodec','png','-'],{maxBuffer:20*1024*1024})
 if(!capture.length)throw Error('封面取帧超出时长')
 const photo=url('image/png',capture)
 const font=url('font/ttf',fs.readFileSync(path.join(assets,'cn.ttf')))
 const cache=process.env.HYPERFRAMES_CACHE_DIR||path.join(os.homedir(),'.cache/hyperframes')
 const binary=process.env.CHROME_BIN||fs.readdirSync(cache,{recursive:true}).map(x=>path.join(cache,x)).find(x=>x.endsWith('/chrome-headless-shell')&&fs.statSync(x).isFile())
 if(!binary)throw Error('请设置 CHROME_BIN')
 const browser=await puppeteer.launch({executablePath:binary,headless:true,args:['--disable-background-networking']})
 const images=[]
 try{
 const page=await browser.newPage()
 await page.goto(pathToFileURL(path.resolve(__dirname,'../assets/cover.html')).href)
 await page.evaluate(async({style,conf,photo,font})=>{
  const face=new FontFace('cn','url('+font+')',{weight:'100 900'});document.fonts.add(await face.load())
  for(const k of ['paper','ink','highlight','accent','grid'])document.body.style.setProperty('--'+k,style[k]+(k==='grid'?'px':''))
  for(const k of ['first','second'])document.getElementById(k).textContent=conf[k]
  document.querySelector('#hero img').src=photo
  await Promise.all([...document.images].map(im=>im.decode()));await document.fonts.ready
 },{style,conf,photo,font})
 for(const [width,height,label] of [[1080,1440,'3x4'],[1440,1080,'4x3']]){
  await page.setViewport({width,height})
  await page.evaluate(()=>{
   const box=document.querySelector('main');box.style.fontSize=''
   let s=parseFloat(getComputedStyle(box).fontSize)
   while(box.scrollWidth>box.clientWidth&&s>84)box.style.fontSize=(--s)+'px'
   if(box.scrollWidth>box.clientWidth||box.getBoundingClientRect().bottom>innerHeight*.68)throw Error('请缩短封面标题')
  })
  images.push([label,await page.screenshot({type:'jpeg',quality:96})])
 }
 }finally{await browser.close()}
 fs.mkdirSync(out)
 const dest=n=>path.join(out,n)
 for(const [n,b] of images)fs.writeFileSync(dest('封面-'+n+'.jpg'),b)
 for(const [x,y] of [['render.mp4','视频.mp4'],['captions.srt','字幕.srt'],['audit.md','技术检查.md']])fs.copyFileSync(file(x),dest(y))
 fs.writeFileSync(dest('抖音文案.txt'),[conf.title,conf.description,conf.credit,conf.comment&&'置顶评论建议\n'+conf.comment].filter(Boolean).join('\n\n')+'\n')
 fs.writeFileSync(dest('发布前请看.txt'),'本地待审，尚未发布。\n核对封面、关键数字、漏字、遮脸、素材与音乐的使用范围。实机听首尾和切换，再确认是否发布。\n')
 console.log('本地待审材料已生成',out)
}
main().catch(e=>{console.error(e.message);process.exitCode=1})
