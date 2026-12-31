"""套用选片室中的设计选择，按画幅生成新计划。音乐只记录候选，不隐式授权。"""
import json,sys
from pathlib import Path
from copy import deepcopy
if len(sys.argv)!=4:raise SystemExit('choose.py plan.json jensen-choice.json 新目录')
plan,choice=[json.loads(Path(f).read_text()) for f in sys.argv[1:3]]
dst=Path(sys.argv[3])
for k,options in {'theme':['paper','night','poster','mist','studio','field','linen'],'avatar':['classic','orbit','lynx','signal','charcoal','sun','ocean','reader'],'subtitle':['highlight','strip','plain','magazine']}.items():
    if choice.get(k) not in options:raise ValueError(k)
formats=list(dict.fromkeys(choice['formats']))
if not formats or not set(formats)<={'landscape','portrait'}:raise ValueError('formats')
dst.mkdir(parents=True,exist_ok=False)
for layout in formats:
    out=deepcopy(plan)
    out.update({k:choice[k] for k in ('theme','avatar','subtitle')},format=layout)
    if 'room' in choice:
        if choice['room'] not in ('original','wall','soft'): raise ValueError('room')
        out['room']=choice['room']
    if 'effect' in choice:
        out['review_brief']={k:choice.get(k) for k in ('topic','method','effect','reference','brief')}
        if choice['effect']=='normal': out.pop('steps',None)
        elif choice['effect']=='steps':
            if not out.get('steps'):print('请按口播时间补充 steps，未填写时不会自动添加教程字。')
        else:raise ValueError('effect')
    if choice.get('noMusic'):
        out.pop('music',None)
        out.pop('music_review',None)
    elif choice.get('candidate') or choice.get('musicFile'):
        out.pop('music',None)
        out['music_review']={k:choice.get(k) for k in ('candidate','musicFile','offset')}
        print('音乐仅作为候选，尚未写入混音。核实权限、文件和实际入点后再设置 music。')
    p=dst/(layout+'.json')
    p.write_text(json.dumps(out,ensure_ascii=False,indent=2))
    print(p)
