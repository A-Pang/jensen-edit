"""本地中文口播转写，向 HyperFrames 提供逐词时间戳。"""
import argparse,json,subprocess,os
from pathlib import Path
os.environ['HF_HUB_OFFLINE']='1'
os.environ['HYPERFRAMES_NO_TELEMETRY']='1'
parser=argparse.ArgumentParser()
parser.add_argument('media',type=Path)
parser.add_argument('-d','--dir',type=Path,required=True)
a=parser.parse_args()
if not a.media.is_file():parser.error('找不到音视频文件')
out=a.dir.resolve()
out.mkdir(exist_ok=True,parents=True)
if any((out/p).exists() for p in ['words-zh.json','transcript.json','transcript.srt','zh-segments.srt']):parser.error('已有转写结果，请指定新目录')
import mlx_whisper
result=mlx_whisper.transcribe(str(a.media.resolve()),path_or_hf_repo='mlx-community/whisper-large-v3-turbo',language='zh',word_timestamps=True,condition_on_previous_text=False)
words=[dict(text=w['word'],start=float(w['start']),end=float(w['end'])) for seg in result['segments'] for w in seg['words'] if w['word'].strip()]
if not words:raise SystemExit('未检测到可识别的中文口播')
src=out/'words-zh.json'
src.write_text(json.dumps(words,ensure_ascii=False,indent=2))
hf=Path.cwd()/'node_modules/.bin/hyperframes'
subprocess.run([hf,'transcribe',src,'--dir',out,'--to','srt'],check=True)
print(result['text'][:150])
# 保留逐词数据和原始导出，另存按语音段落切分的字幕。
def stamp(sec):
 m=round(sec*1000)
 return f'{m//3600000:02}:{m//60000%60:02}:{m//1000%60:02},{m%1000:03}'
cues=[f"{i}\n{stamp(s['start'])} --> {stamp(s['end'])}\n{s['text'].strip()}\n" for i,s in enumerate(result['segments'],1)]
with (out/'zh-segments.srt').open('x',encoding='utf-8') as f:f.write('\n'.join(cues))
