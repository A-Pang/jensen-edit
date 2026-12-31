"""本地复核。检查值和仍需人看的事项分开。"""
import json,subprocess as sp,re,tempfile,sys
from pathlib import Path
S=Path(__file__).resolve().parent

def measure(src,start,duration,phone=False):
    af=('highpass=f=300,lowpass=f=4000,' if phone else '')+'ebur128=peak=true'
    r=sp.run(['ffmpeg','-nostdin','-hide_banner','-ss',str(start),'-t',str(duration),'-i',src,'-vn','-ac','1','-af',af,'-f','null','-'],capture_output=True,text=True,check=True)
    summary=r.stderr.split('Summary:')[-1]
    def one(rx):
        m=re.search(rx,summary)
        return m.group(1) if m else 'n/a'
    return [one(r'I:\s+([-\d.inf]+) LUFS'),one(r'Peak:\s+([-\d.inf]+) dBFS')]

def audit(out,detector=None):
    v=out/'render.mp4'
    data=json.loads(sp.check_output(['ffprobe','-v','error','-show_streams','-of','json',v]))['streams']
    view=next(x for x in data if x['codec_type']=='video')
    audio=next(x for x in data if x['codec_type']=='audio')
    n=int(view['nb_frames'])
    dur=float(view['duration'])
    sp.run(['ffmpeg','-nostdin','-v','error','-xerror','-i',v,'-f','null','-'],check=True)
    with tempfile.TemporaryDirectory(dir=out) as d:
        if not detector:
            detector=Path(d)/'detect'
            sp.run(['swiftc',S/'detect.swift','-o',detector],check=True)
        lines=sp.check_output([detector,v,'1'],text=True).splitlines()
    if len(lines)!=n or any(int(r.split()[0])!=i for i,r in enumerate(lines)):
        raise ValueError('成片检测覆盖不足')
    flagged=[i for i,r in enumerate(lines) if int(r.split()[2])]
    center=json.loads((out/'center.json').read_text())
    if center['bad'] or not center['count']:raise ValueError('字幕位置或时长异常')
    check=json.loads((out/'check.json').read_text())
    issues=sum(z.get('warningCount',0)+z.get('errorCount',0) for z in check.values() if isinstance(z,dict))
    volume=measure(v,0,dur)
    mobile=measure(v,0,dur,True)
    results=[f"# {out.name} · 输出检查",'','## 已量','',
        f"- 画面 {view['width']}×{view['height']}，{view['r_frame_rate']} fps，{n} 帧，{dur:.3f} 秒。音轨 {audio['duration']} 秒。FFmpeg 完整解码通过。",
        f"- HyperFrames 报错及警告合计 {issues}。浏览器逐条测字幕容器，共 {center['count']} 条。相对 x={center['center']:.0f} 最大误差 {center['maxOffset']:.2f}px。",
        f"- Apple Vision 覆盖 {n} 帧，检出人脸的帧数 {len(flagged)}。结果仅作筛查。",f"- 成片 {volume[0]} LUFS，真峰 {volume[1]} dBTP。300–4000 Hz 限带模拟为 {mobile[0]} LUFS，不能替代真机。",
        '','|成片区间 / 秒|LUFS|dBTP|','|---|---|---|']
    cuts=json.loads((out/'timeline.json').read_text())
    for row in cuts:
        a,b=row['a']/30,row['b']/30
        l,t=measure(v,a,b-a)
        results.append(f'|{a:.2f}–{b:.2f}|{l}|{t}|')
    results+=['','## 需看、需听','','核对面罩边缘、实操和口播同步、数字来源、断字、配乐、剪点与最后一句。','',
              '## 未自动验证','','审美、每一帧是否漏出个人信息、授权、真机与第二浏览器。零检出不等于没有风险。']
    (out/'audit.md').write_text('\n'.join(results)+'\n')
    if flagged:
        (out/'review-frames.json').write_text(json.dumps(flagged))
        raise ValueError('画面中发现人脸，交付前必须核查 review-frames.json')
    return results[6]

if __name__=='__main__':
    print(audit(Path(sys.argv[1]),Path(sys.argv[2]) if len(sys.argv)>2 else None))
