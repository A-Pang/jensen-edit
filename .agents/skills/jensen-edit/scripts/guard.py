"""Only release a camera proxy after a second complete Vision pass."""
import subprocess as sp
import numpy as np
from visor import cv,render
FF=['ffmpeg','-nostdin','-v','error','-xerror']

def inspect(binary,path,n,masked):
    rows=sp.check_output([binary,path,'1'],text=True).splitlines()
    if len(rows)!=n:
        raise ValueError(f'逐帧检测数不符 {len(rows)} / {n}')
    tracks=[]
    for i,row in enumerate(rows):
        fields=row.split()
        if int(fields[0])!=i or int(fields[2])!=int(not masked):
            raise ValueError(f'{path.name} 第 {i} 帧人数异常，检查遮挡或换镜头')
        if masked:
            continue
        face=np.array(fields[1:2]+fields[3:],float)
        t,x,y,w,h,roll,yaw,conf=face
        if (not np.isfinite(face).all() or min(w,h)<70 or conf<.6 or
            abs(yaw)>1.05 or abs(roll)>.95 or
            (tracks and np.linalg.norm(face[1:3]-tracks[-1][1:3])>.28*w)):
            raise ValueError(f'第 {i} 帧跟踪不可靠，请检查镜头')
        tracks.append(face)
    return np.array(tracks)

def protect(src,ts,n,speed,vol,offset,tmp,target,avatar,room="original"):
    raw=tmp/'take.mp4'
    enc=['-pix_fmt','yuv420p','-c:v','h264_videotoolbox','-b:v','15M']
    vf=(f'setpts=(PTS-STARTPTS)/{speed},fps=30,scale=1280:720:'
        'force_original_aspect_ratio=decrease,pad=1280:720:(ow-iw)/2:(oh-ih)/2,setsar=1')
    if ts<0: raise ValueError('原片视频起点早于第一帧')
    sp.run(FF+['-y','-ss',str(ts),'-i',src,'-map','0:v:0','-vf',vf,
               '-frames:v',str(n),'-an',*enc,raw],check=True)
    coords=inspect(tmp/'detect',raw,n,False)
    smooth=coords.copy()
    for k in range(1,7):
        smooth[:,k]=cv.GaussianBlur(coords[:,k:k+1],(1,7),1 if k in (3,4) else .72,
                                     borderType=cv.BORDER_REPLICATE).ravel()
    crop=int(np.clip(coords[:,1].mean()-400,0,480))
    if np.any(abs(coords[:,1]-crop-400)+coords[:,3]*.68>400):
        raise ValueError('主体超出裁切范围，需分段或改用资料画面')
    safe=tmp/'guarded.mp4'
    from contextlib import nullcontext
    with ((tmp/"alpha.y").open("wb") if room!="original" else nullcontext()) as mattes, sp.Popen(FF+['-i',raw,'-pix_fmt','rgb24','-f','rawvideo','-'],stdout=sp.PIPE) as rd, \
         sp.Popen(FF+['-y','-f','rawvideo','-pix_fmt','rgb24','-s','800x720','-r','30',
                      '-i','-','-vf','scale=out_color_matrix=bt709:out_range=tv',
                      '-colorspace','bt709','-color_primaries','bt709','-color_trc','bt709',
                      *enc,safe],stdin=sp.PIPE) as wr:
        for i in range(n):
            img=np.frombuffer(rd.stdout.read(1280*720*3),np.uint8).reshape(720,1280,3).copy()
            x0,y0,x1,y1,alpha=render(img,smooth[i],coords[i],(offset+i)/30,min(1,vol[i]),avatar)
            if mattes:
                matte=np.zeros((720,1280),np.uint8)
                matte[y0:y1,x0:x1]=alpha
                mattes.write(matte[:,crop:crop+800].tobytes())
            wr.stdin.write(img[:,crop:crop+800].tobytes())
        wr.stdin.close()
        if rd.wait() or wr.wait(): raise RuntimeError('面罩编码失败')
    if room not in ('wall','soft','original'): raise ValueError('未知的口播背景')
    if room!='original':
        binary=tmp/'room'
        if not binary.exists():
            from pathlib import Path
            sp.run(['swiftc','-O',Path(__file__).with_name('room.swift'),'-o',binary],check=True)
        bg=tmp/'background.mp4'
        with sp.Popen([binary,safe,room,raw,str(crop),tmp/'alpha.y'],stdout=sp.PIPE) as proc:
            write=sp.run(FF+['-y','-f','rawvideo','-pix_fmt','bgra','-s','800x720','-r','30','-i','-',
                         '-vf','scale=out_color_matrix=bt709:out_range=tv','-colorspace','bt709',
                         '-color_primaries','bt709','-color_trc','bt709',*enc,bg],stdin=proc.stdout)
            proc.stdout.close()
            if proc.wait() or write.returncode: raise RuntimeError('分离人物失败，先检查原始镜头')
        bg.replace(safe)
        (tmp/'alpha.y').unlink()
    raw.unlink()
    inspect(tmp/'detect',safe,n,True)
    safe.replace(target)
