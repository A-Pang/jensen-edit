from pathlib import Path
from functools import lru_cache
from PIL import Image
import math
import cv2 as cv
import numpy as np
cv.setNumThreads(1)
obody=np.array(Image.open(Path(__file__).resolve().parents[1]/'assets/visor.png'))
def glow(im,cyan,amount):
 im[:]=np.clip(im+amount[:,:,None]*np.array(cyan),0,255)
@lru_cache(None)
def shell(name):
 return np.array(Image.open(Path(__file__).resolve().parents[1]/f'assets/avatars/{name}.png').convert('RGBA'))

@lru_cache(44)
def visor(blink,name):
 if name in ('charcoal','sun','ocean','reader'):
  return cv.resize(shell(name),(680,680),interpolation=cv.INTER_AREA)
 if name!='classic':
  b=shell(name).copy()
  for center in (360,640):
   color={'orbit':(255,109,40,255),'lynx':(132,255,243,255),'signal':(255,236,148,255)}[name]
   if name=='orbit':
    h=round(5+3.8*blink)
    cv.line(b,(center,440-h),(center,440+h),color,12+6*blink,cv.LINE_AA)
    if blink>6:cv.line(b,(center-14,392),(center-14,410),(255,216,174,255),13,cv.LINE_AA)
   else:
    pts=([(280,410),(420,482),(419,516),(316,495),(291,476)] if name=='lynx'
         else [(297,491),(297,419),(331,419),(331,385),(390,385),(390,419),(420,419),(420,491),(390,491),(390,444),(330,444),(330,491)])
    path=np.array([(x if center==360 else 1000-x,round(451+(y-451)*max(.09,blink/10))) for x,y in pts],np.int32)
    cv.fillPoly(b,[path],color,cv.LINE_AA)
  return cv.resize(b,(680,680),interpolation=cv.INTER_AREA)

 b=obody.copy()
 for x in (360,640):
  y=385; w=34;h=round(11+61*blink/10)
  yy,xx=np.mgrid[-155:156,-124:125];xx=xx+yy*.04*np.sign(x-500)
  z=np.sqrt(np.maximum(abs(xx)-max(w-h,0),0)**2+np.maximum(abs(yy)-max(h-w,0),0)**2)-min(w,h)
  c=b[y-155:y+156,x-124:x+125,:3]
  glow(c,(95,60,0),.59*np.exp(-(np.maximum(0,z)/44)**2)+.46*np.exp(-(np.maximum(0,z)/14)**2))
  c[z<=1]=(255,172,13);c[z<-.8]=(255,212,42);c[z<-5]=(255,228,85);c[z<-9]=(255,231,99)
  c[(z<-7)&(yy<-12)]=(255,236,120)
  c[(z<=0)&(yy%6==0)]=(255,216,66)
 return cv.resize(b,(680,680),interpolation=cv.INTER_AREA)
def render(fr,track,raw,frameT,loud,name):
 _,x,y,w,_,roll,yaw,_=track
 _,rx,ry,rw,rh,_,_,_=raw
 # independent opaque privacy guard, sized to the per-frame detector, including under the visor
 ww=max(w*1.008,rw*.967)
 cx,cy=round(x-0.038*yaw*w),round(y-0.028*w)
 ax=round(.601*rw);ay=round(.63*max(rw,rh))
 cv.ellipse(fr,(round(rx),round(ry)),(ax,ay),-roll*57.3,0,360,(10,13,17),-1,cv.LINE_AA)
 soft=name in ('charcoal','sun','ocean','reader')
 sz=ww*(1.67 if soft else 1.61)
 if soft:
  cx+=round((.035 if name in ('reader','sun') else -.012)*ww)
  cy-=round(.023*ww)
 ang=roll*57.29578
 phase=frameT%3.64
 blink=min(10,max(0,round((abs(phase-2.89)-.012)/.082*10)))
 face=visor(blink,name).copy()
 if soft:
  pass
 elif name=='lynx':
  cv.fillPoly(face,[np.array([[303,407],[340,423],[377,407],[349,436+int(loud*16)],[330,436+int(loud*16)]],np.int32)],(96,235,214,255),cv.LINE_AA)
 else:
  count=9 if name=='classic' else 5
  for dx in range(-count,count+1):
   u=340+dx*(9 if name=='classic' else 11)
   v=round(504-0.0008*(dx*9)**2) if name=='classic' else 531
   h=int(2+(4+14*loud)*(.43+.48*math.sin(dx*2.2+frameT*24)**2)*(1-.043*abs(dx)))
   cv.line(face,(u,v-h),(u,v+h),(255,189+int(loud*35),92,255),4,cv.LINE_AA)
 wout=round(sz*1.05/2)*2
 M=cv.getRotationMatrix2D((340,340),ang,sz/680)
 M[:,2]+=(wout/2-340,wout/2-340)
 if soft:
  # Premultiply the colour so transparent edges blend over live footage.
  face[:,:,:3]=((face[:,:,:3].astype('uint16')*face[:,:,3:4]+127)//255).astype('uint8')
  M[:,:2]=M[:,:2]@np.diag([1-.045*abs(yaw),.943])
  M[:,2]=np.array([wout/2,wout/2])-M[:,:2]@np.array([340,340])
 uv=cv.warpAffine(face,M,(wout,wout),flags=cv.INTER_LINEAR)
 sx,sy=cx-wout//2,cy-wout//2
 x0,x1=max(0,sx),min(1280,sx+wout);y0,y1=max(0,sy),min(720,sy+wout)
 patch=fr[y0:y1,x0:x1];over=uv[y0-sy:y1-sy,x0-sx:x1-sx]
 alpha=over[:,:,3]
 shadow=cv.GaussianBlur(cv.resize(alpha,(wout//8,wout//8)),(9,9),2)
 shadow=cv.resize(shadow,(alpha.shape[1],alpha.shape[0]))
 shadow[10:]=shadow[:-10].copy()
 cv.multiply(patch,cv.cvtColor(255-shadow//2,cv.COLOR_GRAY2RGB),patch,1/255)
 cv.multiply(patch,cv.cvtColor(255-alpha,cv.COLOR_GRAY2RGB),patch,1/255)
 cv.add(patch,over[:,:,:3],patch)
 return x0,y0,x1,y1,alpha
