# Jensen Edit

用 Codex 和 HyperFrames 把中文口播、操作录屏和现场原声剪成一条可审的视频。适合能在 Mac 上跑本地工具、想反复沿用同一套剪辑习惯的人。

**先看这里**　[Skill 怎么写](.agents/skills/jensen-edit/SKILL.md) · [怎么给 Codex 下指令](.agents/skills/jensen-edit/references/codex-prompts.md) · [详细步骤](.agents/skills/jensen-edit/references/workflow.md) · [木子原文](https://github.com/TianyiDataScience/muzi-ai-jianji-bikeng-qingdan/tree/b2ddb0792a2ead1cb3aa56e743f8f7dc08038c4c/ai-jianji)

## 从哪开始

目前按 Apple Silicon Mac 做，测试环境为 macOS 15、Node 24、FFmpeg、Swift 和 uv。需要 Vision、h264_videotoolbox、一款本机能用的中文可变 TTF。没有在 Windows 或 Linux 跑通。自己准备有使用权的字体、音乐和素材。发布平台账号和真人素材不在仓库里。

在 Codex 里打开整个项目文件夹，保留隐藏目录 .agents。第一次也可以把下面这段给 Codex。

> 帮我检查这个项目的环境。先看 README 和 $jensen-edit，再检查 FFmpeg、ffprobe、Swift、uv、Node、浏览器和中文模型。按需装依赖，核对木子原文。拿几秒口播试，先别跑长片。不要上传我的素材。

手工安装可在项目根目录执行以下命令。首次下载工具和模型需要联网。已有校对好的中文 SRT 可以跳过 MLX。

```sh
npm ci
npm run muzi
npm run doctor
uv run --python 3.14 --with opencv-python-headless --with numpy --with pillow python -c 'import cv2, numpy, PIL'
uv run --python 3.12 --with mlx-whisper python -c 'import mlx_whisper; from huggingface_hub import snapshot_download; snapshot_download("mlx-community/whisper-large-v3-turbo")'
```

脚本优先用 HyperFrames 缓存的 Chrome。若尚未缓存，可以把 CHROME_BIN 设为已安装的 Chrome 可执行文件。检查与渲染只针对本地可信工程。

## 每期怎么说

**日常版**

> $jensen-edit 这期沿用日常版。先听我录的原话，重说的几遍挑最完整的。录屏跟着我说的话走，演示原声留出来。剪完给我看视频、字幕、两张封面和文案，别替我发。

**这期重选**

> $jensen-edit 从原片开始，先给我看粗剪和字幕。同一句口播换歌比较。等我选完，再按我的分镜、参考视频或几版短样定画面。先确认开头，再往后做。

打开项目里的 [.agents/skills/jensen-edit/assets/picker.html](.agents/skills/jensen-edit/assets/picker.html) 本地文件，点「沿用日常版」或一步一步选，下载 JSON 交给 Codex。网页记选择，不调用模型，不会自己启动剪辑。公开包没有附带个人口播、示例曲和账号。09 只代表干净低频鼓的方向。音频要自己指定。

## 试剪一段

先把单人机位放在 work/ep/camera.mov，把字体放在 work/ep/cn.ttf。录屏和演示声单独存放。素材文件夹不要提交到 Git。下面每一步都可以单独运行。

```sh
npm run transcribe:zh:mlx -- work/ep/camera.mov -d work/ep/asr
npm run jensen:draft -- work/ep/asr/zh-segments.srt --camera work/ep/camera.mov --font work/ep/cn.ttf --title 本期标题 -d work/ep/draft
```

让 Codex 回听 review.txt 里标出的重说和数字。把确认后的草稿另存成 work/ep/plan.json。参照 [剪辑单示例](examples/plan.json) 和 [画面与原声的写法](.agents/skills/jensen-edit/references/workflow.md) 补充画面。示例中的字幕和秒数仅供看格式。不要把示例台词当成自己的原话。

```sh
npm run jensen:choose -- work/ep/plan.json examples/choice.json work/ep/selected
```

选歌只记候选。拿到实际文件后在新计划里填 music。选了步骤效果就按口播填 steps。日常版不加常驻顶栏。检查选好的竖版计划，按需预览，再导出。

```sh
npm run jensen:edit -- work/ep/selected/portrait.json -d work/ep/v1 --prepare
npm run hf -- preview work/ep/v1/project --no-open
```

看完后退出预览，在同一项目运行以下命令。改了剪辑单需用新目录重建。只改文案或封面可以跳到最后一行，先把 [文案示例](examples/copy.json) 换成本期内容。

```sh
npm run jensen:edit -- work/ep/selected/portrait.json -d work/ep/v1 --resume
npm run jensen:release -- work/ep/v1 examples/copy.json work/ep/review-v1
```

## 哪些地方还要看一眼

- 当前以单人机位为主，录屏、镜子和资料中的人脸或敏感信息要另行检查。检测会误报或漏报。不要公开整个工作目录。
- 自动草稿保留重说。口误、事实、操作与口播是否对得上，仍然要复核。最终检查音画、字幕、响度和遮脸，包里保留审片记录。
- 渲染由本机程序运行。Codex 分析素材和审片仍会使用模型，费用由实际上下文与任务决定。没有实测节省比例。
- 本项目输出本地待审包，不含一键发布、平台登录、上传助手和音乐分发。手机端效果请上真机看。

## 来源

感谢木子公开 [AI 剪辑避坑清单](https://github.com/TianyiDataScience/muzi-ai-jianji-bikeng-qingdan)。运行 `npm run muzi` 会从原作者固定版本取回 8 节 49 条原文和配套的《我的规矩》，校验后仅存本地，已有修改不会被覆盖。Jensen 的 [个人补充](.agents/skills/jensen-edit/references/preferences.md)、选片页、剪辑脚本和模板另放。详见 [版本与来源](.agents/skills/jensen-edit/references/source.md)。
