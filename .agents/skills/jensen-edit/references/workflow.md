# 从本地口播到可编辑工程

### 口播背后的房间怎么处理

清单里用 room 选背景。original 保留原房间，soft 只把人背后的东西虚化、降饱和，wall 换一面带柔光的暖白墙。日常默认 wall。旧工程要保留背景，明确写 original。可以整期设置，也可以给某一段单独指定。只处理口播机位，不动演示录屏。

Mac 本地用 Vision 从原片算出人物轮廓，把面罩本身的形状也加进去。只有已经遮脸的画面会进入合成。导出前先看发丝、衣领、墨镜和转头。遇到闪边先回看那一段，必要时先换成已核实的演示画面，别擅自露出原房间。背景虚化不能用来隐藏住址、证件等私密内容。

### 新版选项

在 plan.json 顶层添加 format（portrait 或 landscape）、theme（linen 极简米白方格、studio 米白方格、field 深灰暗场、paper 暖纸、night 深色、poster 海报、mist 雾蓝）、avatar（sun 米白墨镜、charcoal 炭黑微笑、ocean 深蓝笑眼、reader 浅灰眼镜、orbit 白色、lynx 猫耳、signal 电视、classic 黑色）与可选 chapter（如 01）。主题与角色独立选择。新清单默认 portrait、linen、sun 和 wall。原来项目如果依赖旧默认值，重做前明确写上 paper、classic 和 original。双版用两份只调整画幅和必要裁切的计划，分别指定新目录。每个 sources 代表一个固定裁切区，需要局部放大时同文件建不同来源名。

新版自动生成 shots.tsv（逐段清单）、center.json（浏览器实测每行中心和重叠）、audit.md（帧数、响度、真峰、限带模拟、逐帧人脸检测）。画面中若有官方人物也会报警，由人核对，不允许绕过遮脸处理。需要项目内可用的 puppeteer-core，自动找缓存 Chrome，或指定 CHROME_BIN。只运行自己生成的可信工程。另有手动复核命令 node .agents/skills/jensen-edit/scripts/center.cjs 工程目录。该命令检查字幕框，无法代替真机目测。


在 npm 项目根目录运行。Apple Silicon Mac，需 Swift 与 Vision、FFmpeg / FFprobe（含 h264_videotoolbox）、uv、Node、HyperFrames 浏览器和具备粗体字重的中文可变 TTF。项目实测 Node 24、hyperframes 0.10.84、gsap 3.15.0。另一台 Mac 在新项目中安装同版本依赖，再把 jensen-edit 放进 .agents/skills/。下列离线命令要求本机已有依赖及 MLX 模型 mlx-community/whisper-large-v3-turbo。缓存缺失时先检查本地已有转写和可用引擎。已有中文 SRT 可以直接进入第二步。

## 操作

每次换一个新的输出目录。示例路径须改成本期素材。不要把个人目录写死到脚本。

```sh
export HYPERFRAMES_NO_TELEMETRY=1 DO_NOT_TRACK=1
D=.agents/skills/jensen-edit
node_modules/.bin/hyperframes doctor --json
uv run --offline --python 3.12 --with mlx-whisper python "$D/scripts/transcribe.py" "机位.mov" -d work/ep/asr
python3 "$D/scripts/draft.py" work/ep/asr/zh-segments.srt --camera "机位.mov" --font "字体.ttf" --title "本期短标题" -d work/ep/draft
```

在此项目可用 npm run transcribe:zh:mlx 和 npm run jensen:draft。前一步输出 words-zh.json、zh-segments.srt 和 HyperFrames 转换的 transcript.srt。若仅转写截取的片段，draft 加 --offset 指定它在原始音轨中的起始秒数。review.txt 标记候选，draft.json 保留重说和长停顿。回听首尾并补足余量，按本期要求整理成 work/ep/plan.json 再剪。素材多时先做一小段。不要不经复核直接把转写作为最终字幕。

```sh
uv run --offline --python 3.14 --with opencv-python-headless --with numpy --with pillow python -B "$D/scripts/edit.py" work/ep/plan.json -d work/ep/v1 --prepare
node_modules/.bin/hyperframes snapshot work/ep/v1/project --review
node_modules/.bin/hyperframes preview work/ep/v1/project --background --no-open
# 核对后执行。--resume 只重查、渲染已生成的工程，忽略计划的新变更。
uv run --offline --python 3.14 --with opencv-python-headless --with numpy --with pillow python -B "$D/scripts/edit.py" work/ep/plan.json -d work/ep/v1 --resume
```

本项目可用 npm run jensen:edit -- work/ep/plan.json -d work/ep/v1 --prepare 代替长命令。省略两个开关会直接检查并渲染。改清单用新目录。仅改工程标题、字色等可在未渲染的工程上 --resume，改时长必须重建。通过后检查 render.mp4、captions.srt、timeline.json 和 check.json。

## 清单字段

路径以当前 npm 根目录为准，支持 ~/。以下仅示意语法，时间和音源不能照搬。

```json
{
  "title":"本期短标题",
  "brand":"Jensen",
  "camera":"机位.mov",
  "font":"字体.ttf",
  "music":{"path":"本期配乐.wav","in":0,"out":18,"lufs":-28},
  "sources":{"demo":{"path":"录屏.mov","sound":"现场.m4a","offset":-3}},
  "clips":[
    {"in":4,"out":7.6,"speed":1.2,"captions":[[0,"先看这段演示","演示"],[1.5,"注意这里"]],"views":[{"at":1.5,"source":"demo","start":12}]},
    {"duration":1.9,"views":[{"at":0,"source":"demo","start":13.5}]},
    {"in":10,"out":12.4,"speed":1.2,"music_gain":0.2,"captions":[[0,"谁来验证答案？"]]},
    {"camera":"补录.mov","in":2,"out":3.2,"speed":1.2,"hold":0.6,"captions":[[0,"我是 Jensen","Jensen"]]}
  ]
}
```

- camera 为含音轨的单人机位，可分段覆盖。in、out 为从提取音频零点算的原速秒数，左闭右开。缺省按音轨和视频流起点差校正机位，片段 offset 可覆盖。speed 默认 1.2。纯口播 hold 在末端定格收尾，给配乐留空间。
- captions 每行依次为该片段变速后的局部秒数、原话、可选黄色词。按（原句秒数减片段 in）除以 speed 换算，下一句开始时自动结束，最后一句至该段口播结束。单句以手机可读为准。
- views 的 at 也是片段变速后的局部秒数，start 是录屏原速时间。首个 at 前显示大人像，之后持续上资料和人像圆窗。每个镜头延续至下个镜头或段尾。仅 duration 的片段首个 at 必须为 0，单放资料和原声。横屏素材按 16:9 容纳，crop 可选 [宽,高,左,上]。
- sources 下 sound 取 embedded 表示内嵌音轨，或填单独音频路径。没有声音就省略。外录入点为 start 加该来源的 offset。可逐镜头设置 sound_start 覆盖。镜头 lufs 默认为解说下 -27、独播 -18。连续原声会合并，平滑过渡。只有核实同步后才用。
- music 可整项省略。选区超出素材会报错，不够片长时脚本交叉淡化循环，需试听循环点。music_gain 为线性比例，带原声镜头默认静音配乐，镜头和段落设置同时出现取较低者。导出混音是单声道，工程包含混音、去声画面和可编辑字幕，改独立音源请改清单重建。
- 脚本只自动遮 camera。资料源要另行核对。检测临时文件在工作目录私有临时子目录内，正常退出会清理。脚本被强杀时不可打包整个工作目录。
- 最后用 swiftc "$D/scripts/detect.swift" -o work/ep/detect 编译，运行 work/ep/detect work/ep/v1/render.mp4 1 将输出重定向到工作目录。逐行前 3 列依次为帧号、时间、检出人脸数。与 ffprobe 总帧数比对，逐个检查命中的帧是否为资料画面。检查转头、眨眼、出入画和所有切点，听末句和音乐尾巴，再交付。

## 导入选择

打开 assets/picker.html。默认模式直接确认，重选模式按步走。下载的选择单用下列命令导入。

```sh
npm run jensen:choose -- work/ep/plan.json work/ep/jensen-choice.json work/ep/selected
```

选择页只导出偏好，视频和音乐文件还是留在你的电脑。文件名和试听方向记到 music_review 和 review_brief，需根据实际声音和时点填写 music 和分镜。选了无配乐就移除 music。公开页面不含个人口播和示例曲，可以选本地视频和音乐。

日常版没有固定顶栏。需要讲步骤，在米白方格计划里加 steps 数组。示例用成片秒数，按实际口播改。每段建议至少 2 秒。label 最多六字，detail 最多八字。

```json
{"steps":[{"start":0,"end":3,"label":"选素材","detail":"先听重说的两遍"}]}
```

## A 版和本地待审包

从原片到成片仍按前面的转写、草稿、复核和渲染步骤来。assets/daily.json 提供默认值。只改一期时在计划里覆盖对应字段。每次新建工程会把那次的样式存为 style.json。视频与封面默认用纸色和深色文字，封面强调行用红色。颜色填六位十六进制。旧片复做时以当时的样式为准。

用 release.cjs 把已有的成片整理成待审包。先核对素材，再由 Codex 填本期 JSON。只选工程内已经检查过的 host 或 demo 素材。at 是这段素材内部的秒数，不是整个视频的秒数。封面用视频原帧和两行大字，不自动加账号头像。credit 填本期所需署名。程序只负责排版和打包，标题和说明要按本期原话写。模板适用于日常米白方格，其他主题要单独看排版。

```sh
node .agents/skills/jensen-edit/scripts/release.cjs work/ep/v1 work/ep/copy.json work/ep/review-v1
```

```json
{

 "first":"封面第一行","second":"封面第二行",
 "shot":"host0.mp4","at":0.5,
 "title":"本期发布标题","description":"本期简介和话题",
 "credit":"","comment":"本期置顶评论"
}
```

成片改过，先重新检查。只改发布文字和封面时可以沿用原工程，指定新的待审目录。检查两张图有没有裁掉操作重点。输出目录不重复使用，不会自动上传。
