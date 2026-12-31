"""Convert MLX segment timing to editable suggestions. Never silently drop a take."""
from argparse import ArgumentParser
import json, re
from difflib import SequenceMatcher
from pathlib import Path

def seconds(stamp):
    h,m,s=stamp.replace(',','.').split(':')
    return int(h)*3600+int(m)*60+float(s)

def draft(srt,offset,speed):
    rows=[]; notes=[]
    for block in re.split(r'\n\s*\n',srt.strip()):
        num,stamp,*text=block.splitlines()
        a,b=[seconds(x)+offset for x in stamp.split(' --> ')]
        line=''.join(text).strip()
        if not line or b<=a:
            notes.append(f'{num} 空段或无效时长，未用作字幕，请回听 {a:.2f}s，原始转写保留')
            continue
        if rows and a<rows[-1][1]:
            notes.append(f'{num} 与前段重叠，请核对 {a:.2f}s')
        if rows and a-rows[-1][1]>.7:
            notes.append(f'{num} 前停顿 {a-rows[-1][1]:.2f}s，检查有无必要操作或反应')
        for prev in rows[-6:]:
            if len(line)>=4 and SequenceMatcher(None,line,prev[2]).ratio()>.69:
                notes.append(f'{prev[3]} 与 {num} 可能重说，回听选完整的一遍')
        if re.search('[a-zA-Z0-9%]|[零一二三四五六七八九十百千万亿]',line):
            notes.append(f'{num} 核对专名或数字　{line}')
        if len(line)>12 or (b-a)/speed<.6:
            notes.append(f'{num} 拆分长句或合并短句　{line}')
        rows.append((a,b,line,num))
    if not rows: raise ValueError('空字幕')
    groups=[]
    for row in rows:
        if not groups or row[0]-groups[-1][-1][1]>.7:groups.append([])
        groups[-1].append(row)
    clips=[]
    for i,g in enumerate(groups):
        # Keep long pauses as handles in the draft. Codex reviews them before shortening.
        start=max(0,g[0][0]-.12)
        end=(groups[i+1][0][0]-.12) if i+1<len(groups) else g[-1][1]
        caps=[[round((a-start)/speed,3),s] for a,b,s,num in g]
        clips.append({'in':round(start,3),'out':round(end,3),'speed':speed,'captions':caps})
    return clips,notes

if __name__=='__main__':
    p=ArgumentParser()
    p.add_argument('srt',type=Path)
    p.add_argument('--camera',required=True)
    p.add_argument('--font',required=True)
    p.add_argument('--title',required=True)
    p.add_argument('--offset',type=float,default=0)
    p.add_argument('--speed',type=float,default=1.2)
    p.add_argument('-d','--dir',type=Path,required=True)
    a=p.parse_args()
    if not (0.5<=a.speed<=2 and a.offset>=0):p.error('速度或偏移有误')
    clips,notes=draft(a.srt.read_text(encoding='utf-8-sig'),a.offset,a.speed)
    a.dir.mkdir(parents=True,exist_ok=False)
    plan=dict(title=a.title,camera=a.camera,font=a.font,clips=clips)
    (a.dir/'draft.json').write_text(json.dumps(plan,ensure_ascii=False,indent=2))
    (a.dir/'review.txt').write_text('请回听起始、末尾、剪点及以下候选，保留必要停顿。\n'+'\n'.join(notes))
    print(f'生成 {len(clips)} 段草稿，{len(notes)} 条回听提示，未自动删除任何重说。')
