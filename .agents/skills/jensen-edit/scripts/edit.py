"""Render a reviewed cut sheet locally. Run in the npm project root."""
import re, argparse, json, os, shutil, subprocess as sp, tempfile
from pathlib import Path
from functools import lru_cache
from html import escape
import numpy as np
from PIL import ImageFont
from guard import protect, FF

os.environ.update(HYPERFRAMES_NO_TELEMETRY='1',DO_NOT_TRACK='1')
BASE=Path(__file__).resolve().parents[1]
HF=Path('node_modules/.bin/hyperframes').resolve()
SR=48000
SPF=1600

def file(p):
    x=Path(p).expanduser().resolve(strict=True)
    if not x.is_file(): raise ValueError(f'不是文件 {p}')
    return x

@lru_cache(None)
def streams(p):
    return json.loads(sp.check_output(['ffprobe','-v','error','-show_streams','-of','json',p]))['streams']

def clock(n):
    m=round(n*1000/30)
    return f'{m//3600000:02}:{m//60000%60:02}:{m//1000%60:02},{m%1000:03}'

def timing(a,b,track):
    return (f'data-start="{a/30:.6f}" data-duration="{(round(b/30,6)-round(a/30,6)):.6f}" '
            f'data-track-index="{track}"')

def cuts(plan):
    out=[]
    at=0
    for i,c in enumerate(plan['clips']):
        r=c.get('speed',1.2)
        if 'in' in c:
            if not 0.5<=r<=2 or c['in']<0: raise ValueError('原声起点或速度有误')
            n=round((c['out']-c['in'])*30/r)
            if not c.get('captions'): raise ValueError('口播缺少复核字幕')
        else:
            n=round(c['duration']*30)
            if not c.get('views') or c['views'][0]['at']!=0: raise ValueError('原声段缺画面')
        if n<3: raise ValueError(f'片段 {i+1} 长度不足')
        hold=round(c.get('hold',0)*30)
        if hold<0 or (hold and ('in' not in c or c.get('views'))):
            raise ValueError('仅纯口播镜头支持定格收尾')
        for key in ('captions','views'):
            times=[round(30*(v['at'] if key=='views' else v[0])) for v in c.get(key,[])]
            if times and (min(times)<0 or max(times)>=n or sorted(set(times))!=times):
                raise ValueError(f'片段 {i+1} 的 {key} 时间越界或不递增')
        out.append(dict(c,id=i,a=at,b=at+n+hold,n=n))
        at+=n+hold
    if not out: raise ValueError('空剪辑单')
    return out

def decode(src,start,dur,af):
    if start<0: raise ValueError('音频入点为负')
    args=FF+['-ss',str(start),'-t',str(dur),'-i',src,'-map','0:a:0','-af',af,
             '-ac','1','-ar',str(SR),'-f','f32le','-']
    return np.frombuffer(sp.check_output(args),'<f4').copy()

def fit(x,n):
    if len(x)<n-.085*SR: raise ValueError(f'音频短缺 {round((n-len(x))/SR,3)} 秒，复核原声范围')
    return np.pad(x[:n],(0,max(0,n-len(x))))

def save(x,p,af='anull'):
    sp.run(FF+['-f','f32le','-ac','1','-ar','48000','-i','-','-af',af,
               '-ar','48000','-c:a','pcm_s16le',p],input=x.astype('<f4').tobytes(),check=True)

def norm(src,start,dur,db):
    return fit(decode(src,start,dur,f'highpass=f=60,loudnorm=I={db}:TP=-3:LRA=7,aresample=48000'),round(dur*SR))

def ramp(x,sec):
    k=min(round(sec*SR),len(x)//2)
    if k:
        x[:k]*=np.linspace(0,1,k)
        x[-k:]*=np.linspace(1,0,k)

def music(bg,length):
    buf=np.zeros(length,np.float32)
    if not bg:return buf
    dur=bg['out']-bg['in']
    if dur<1: raise ValueError('配乐选段过短')
    sample=norm(file(bg['path']),bg['in'],dur,bg.get('lufs',-28))
    k=min(int(1.9*SR),len(sample)//4)
    for a in range(0,length,len(sample)-k):
        y=sample[:length-a].copy()
        if a:
            m=min(k,len(y))
            y[:m]*=np.arange(m)/k
        if len(y)==len(sample): y[-k:]*=1-np.arange(k)/k
        buf[a:a+len(y)]+=y
    ramp(buf,.18)
    f=min(len(buf),int(.68*SR))
    buf[-f:]*=np.linspace(1,0,f)
    return buf

def make(plan,rows,project,tmp):
    defaults=json.loads((BASE/'assets/daily.json').read_text())
    plan={**defaults,**plan}
    for key in ('paper','ink','accent','highlight'):
        if not re.fullmatch(r'#[0-9a-fA-F]{6}',plan[key]): raise ValueError('颜色必须为六位色值 '+key)
    if type(plan['grid'])!=int or not 24<=plan['grid']<=160: raise ValueError('方格边长须在 24 到 160 之间')
    subtitle=plan['subtitle']
    if subtitle not in ('plain','strip','highlight','magazine'):raise ValueError('未知字幕风格')
    theme=plan.get('theme','linen')
    avatar=plan.get('avatar','sun')
    layout=plan.get('format','portrait')
    if theme not in ('paper','night','poster','mist','studio','field','linen') or avatar not in ('classic','orbit','lynx','signal','charcoal','sun','ocean','reader') or layout not in ('portrait','landscape'):
        raise ValueError('未知版式、头像或画幅')
    width,height=(1080,1920) if layout=='portrait' else (1920,1080)
    assets=project/'assets'
    assets.mkdir(parents=True)
    shutil.copy(BASE/'assets/hyperframes.json',project)
    shutil.copy(file('node_modules/gsap/dist/gsap.min.js'),assets)
    shutil.copy(file(plan['font']),assets/'cn.ttf')
    font=ImageFont.truetype(str(assets/'cn.ttf'),52)
    try:
        axes=font.get_variation_axes()
        if len(axes)==1 and axes[0]['minimum']<=880<=axes[0]['maximum']:
            font.set_variation_by_axes([880])
    except OSError:
        pass
    sp.run(['swiftc',BASE/'scripts/detect.swift','-o',tmp/'detect'],check=True)
    end=rows[-1]['b']
    voice=np.zeros(end*SPF,np.float32)
    sounds=[]
    gain=np.ones_like(voice)
    bg=music(plan.get('music'),len(voice))
    waves={}
    visuals=[]; texts=[]; cues=[]
    def duck(a,b,level,fade):
        i,j=a*SPF,b*SPF
        k=round(SR*fade)
        lo,hi=max(i-k,0),min(len(gain),j+k)
        env=np.interp(np.arange(lo,hi),[i-k,i,j-1,j+k],[1,level,level,1])
        gain[lo:hi]=np.minimum(gain[lo:hi],env)
    for c in rows:
        i,a,b,n=(c[k] for k in ['id','a','b','n'])
        print(f'{i+1}/{len(rows)}   {clock(a)} → {clock(b)}',flush=True)
        if 'music_gain' in c: duck(a,b,c['music_gain'],.48)
        if 'in' in c:
            cam=file(c.get('camera') or plan['camera'])
            if cam not in waves:
                st=streams(cam)
                t=lambda typ:float(next(s for s in st if s['codec_type']==typ).get('start_time',0))
                wav=tmp/f'audio{len(waves)}.wav'
                sp.run(FF+['-i',cam,'-map','0:a:0','-vn','-ac','1','-ar','48000',wav],check=True)
                waves[cam]=(wav,t('audio')-t('video'))
            wav,delta=waves[cam]
            speed=c.get('speed',1.2)
            x=fit(decode(wav,c['in'],c['out']-c['in'],f'highpass=f=77,atempo={speed}'),n*SPF)
            ramp(x,.005)
            voice[a*SPF:(a+n)*SPF]=x
            vol=x.reshape(-1,SPF).std(1)/.088
            host=assets/f'host{i}.mp4'
            protect(cam,c['in']+c.get('offset',delta),n,speed,vol,a,tmp,host,avatar,c.get('room',plan['room']))
            if b>a+n:
                held=tmp/'hold.mp4'
                sp.run(FF+['-y','-i',host,'-vf',f'tpad=stop_mode=clone:stop={b-a-n}',
                           '-c:v','h264_videotoolbox','-b:v','14M',held],check=True)
                held.replace(host)
        views=c.get('views',[])
        bounds=[a+round(v['at']*30) for v in views]+[b]
        if 'in' in c:
            for suffix,l,r,style in [('main',a,bounds[0],'large'),('pip',bounds[0],b,'inset')]:
                if l<r:
                    visuals.append(f'<video id="h{i}{suffix}" class="clip {style}" {timing(l,r,2)} '
                        f'data-media-start="{(l-a)/30:.6f}" src="assets/{host.name}" muted playsinline></video>')
        for j,v in enumerate(views):
            l,r=bounds[j:j+2]
            src=plan['sources'][v['source']]
            name=f'demo{i}_{j}.mp4'
            crop=src.get('crop')
            vf=('crop='+':'.join(str(int(z)) for z in crop)+',' if crop else '')
            vf+='fps=30,scale=1440:810:force_original_aspect_ratio=decrease,pad=1440:810:(ow-iw)/2:(oh-ih)/2,setsar=1'
            if v['start']<0: raise ValueError('演示入点为负')
            video=file(src['path'])
            sp.run(FF+['-ss',str(v['start']),'-i',video,'-an','-vf',vf,'-frames:v',str(r-l),
                       '-pix_fmt','yuv420p','-c:v','h264_videotoolbox','-b:v','18M',assets/name],check=True)
            if int(streams(assets/name)[0]['nb_frames'])!=r-l: raise ValueError('演示画面长度不足')
            visuals.append(f'<video id="d{i}_{j}" class="clip screen" {timing(l,r,1)} src="assets/{name}" muted playsinline></video>')
            if src.get('sound'):
                audio=video if src['sound']=='embedded' else file(src['sound'])
                t=v.get('sound_start',v['start']+src.get('offset',0))
                db=v.get('lufs',-27 if 'in' in c else -18)
                if (sounds and sounds[-1][0]==audio and sounds[-1][3]==l and
                    abs(sounds[-1][1]+(l-sounds[-1][2])/30-t)<.001):
                    sounds[-1][3]=r
                    sounds[-1][4].append((l,db))
                else:
                    sounds.append([audio,t,l,r,[(l,db)]])
                duck(l,r,v.get('music_gain',0),.42)
            elif 'in' not in c: raise ValueError('纯演示缺原声')
        captions=c.get('captions',[])
        for j,item in enumerate(captions):
            sec,s,*highlight=item
            l=a+round(sec*30)
            r=a+round(captions[j+1][0]*30) if j+1<len(captions) else a+n
            if not s.strip() or '\n' in s: raise ValueError('字幕须为非空单行')
            size=min(54,int(52*(462 if width==1080 else 990)/max(1,font.getlength(s))))
            if size<35: raise ValueError('字幕过长，请按语义拆分 '+s)
            html=escape(s)
            if highlight:
                key=escape(highlight[0])
                if not key or key not in html: raise ValueError('高亮词不在原句中 '+s)
                html=html.replace(key,f'<b>{key}</b>',1)
            texts.append(f'<div id="s{i}_{j}" class="clip caption" data-track-kind="captions" {timing(l,r,4)}>'
                         f'<span style="font-size:{size}px">{html}</span></div>')
            cues.append(f'{len(cues)+1}\n{clock(l)} --> {clock(r)}\n{s}\n')
    # Keep continuous engine/room tone across cuts and raise it only for the solo.
    fx=np.zeros_like(voice)
    for audio,t,l,r,levels in sounds:
        base=levels[0][1]
        y=norm(audio,t,(r-l)/30,base)
        knots=[0]; values=[1.]
        for k,(pos,db) in enumerate(levels[1:],1):
            nxt=levels[k+1][0] if k+1<len(levels) else r
            half=min(4,(pos-levels[k-1][0])/3,(nxt-pos)/3)
            knots.extend([(pos-l-half)*SPF,(pos-l+half)*SPF])
            values.extend([values[-1],10**((db-base)/20)])
        y*=np.interp(np.arange(len(y)),knots,values)
        ramp(y,.052)
        fx[l*SPF:r*SPF]=y
    save(voice,tmp/'speech.wav')
    speech=norm(tmp/'speech.wav',0,end/30,-16) if np.any(voice) else voice
    save(speech+fx+bg*gain,assets/'mix.wav','alimiter=limit=0.86:level=false:latency=1')
    html=(BASE/'assets/layout.html').read_text().replace('@@SUBSTYLE@@',subtitle)
    lessons=[]
    previous=0
    for j,step in enumerate(plan.get("steps",[])):
        start,stop=round(step['start']*30),round(step['end']*30)
        if not previous<=start<stop<=end or theme!='linen': raise ValueError("检查教程时段和米白方格主题")
        previous=stop
        label,detail=step['label'],step['detail']
        if not (0<len(label)<=6 and 0<len(detail)<=8): raise ValueError("步骤名最多六字，说明最多八字")
        lessons.append(f'<div id="lesson{j}" class="clip lesson" {timing(start,stop,0)}><span class="lessonInner"><span class="line"><em>{j+1:02} / {len(plan["steps"]):02}</em>{escape(label)}</span><strong>{escape(detail)}</strong></span></div>')
    html=html.replace('@@LESSONS@@','\n'.join(lessons))
    for key,value in {'WIDTH' :str(width),'HEIGHT':str(height),'LAYOUT':layout,'THEME':theme,
                      'NUMBER':escape(str(plan.get('chapter','01'))),'DURATION':f'{end/30:.6f}','RUN':f'{(end-.2)/30:.6f}','VIDEO':'\n'.join(visuals),
                      'SUBS':'\n'.join(texts),'BRAND':escape(plan.get('brand','Jensen')),
                      'TITLE':escape(plan['title'])}.items():
        html=html.replace('@@'+key+'@@',value)
    if theme=='linen':
        css=('#root.linen{--paper:%s;--ink:%s;--accent:%s;--hi:%s;background-size:%dpx %dpx}' %
            (plan['paper'],plan['ink'],plan['accent'],plan['highlight'],plan['grid'],plan['grid']))
        html=html.replace('</style>',css+'</style>',1)
    (project.parent/'style.json').write_text(json.dumps({k:plan[k] for k in defaults},ensure_ascii=False,indent=2))
    (project/'index.html').write_text(html)
    (project.parent/'canvas.json').write_text(json.dumps([width,height]))
    (project.parent/'shots.tsv').write_text('段落\t成片起止\t原片起点\t口播\t对应画面\n'+'\n'.join(
        f"{row['id']+1}\t{clock(row['a'])}–{clock(row['b'])}\t{row.get('in','—')}\t"+
        ' '.join(c[1] for c in row.get('captions',[]))+'\t'+
        (' · '.join(f"{v['source']} @ {v['start']}s 范围从本段 {v['at']}s 起" for v in row.get('views',[])) or '本人')
        for row in rows))
    (project.parent/'captions.srt').write_text('\n'.join(cues))
    (project.parent/'timeline.json').write_text(json.dumps(rows,ensure_ascii=False,indent=2))

def main():
    parser=argparse.ArgumentParser()
    parser.add_argument('plan',type=Path)
    parser.add_argument('-d','--dir',type=Path,required=True)
    parser.add_argument('--prepare',action='store_true',help='生成并检查工程，暂不渲染')
    parser.add_argument('--resume',action='store_true',help='重查并渲染已有工程，不重建')
    args=parser.parse_args()
    out=args.dir.resolve()
    project=out/'project'
    if not args.resume:
        plan=json.loads(args.plan.read_text())
        rows=cuts(plan)
        out.mkdir(parents=True,exist_ok=False)
        with tempfile.TemporaryDirectory(dir=out) as tmp:
            make(plan,rows,project,Path(tmp))
    if not (project/'index.html').is_file(): raise ValueError('未找到已生成工程')
    with (out/'center.json').open('w') as f:
        sp.run(['node',BASE/'scripts/center.cjs',project],stdout=f,check=True)
    with (out/'check.json').open('w') as f:
        sp.run([HF,'check',project,'--json'],stdout=f,check=True)
    report=json.loads((out/'check.json').read_text())
    if not report['ok'] or report.get('browserSkipped'):raise ValueError('请检查 check.json')
    if args.prepare:return
    target=out/'render.mp4'
    if target.exists():raise FileExistsError('请使用新目录，保留原成片')
    sp.run([HF,'render',project,'--fps','30','--workers','2','--quality','standard','--output',target],check=True)
    sp.run(FF+['-i',target,'-f','null','-'],check=True)
    data=streams(target)
    video=next(s for s in data if s['codec_type']=='video')
    audio=next(s for s in data if s['codec_type']=='audio')
    total=json.loads((out/'timeline.json').read_text())[-1]['b']
    dims=tuple(json.loads((out/'canvas.json').read_text())) if (out/'canvas.json').exists() else (1080,1920)
    if (int(video['nb_frames'])!=total or (video['width'],video['height'])!=dims
        or abs(float(audio['duration'])-total/30)>.05):
        raise ValueError('成片帧数、画幅或音轨时长异常')
    from audit import audit
    audit(out)
    print('请复核成片、剪点、面罩及字幕',target)

if __name__=='__main__':main()
