# 后期 · 先看明白，再修到帧

## 审片怎样改变剪辑

1. 用定妆静帧和试音排时。对白挤掉反应，先加反应镜长或挪气口。先查已有片，缺片时在[授权与预算](libtv.md)内优先试最易失败、能进正片的 5–6 秒双人镜，模型不支持时按实调。
2. 静音、遮字幕、不看台本，先复述谁先发现什么、谁做了什么。再拿定妆图、台本和[导演卡](director.md)对照。没看见露角就换构图，没看清护碗就提前切入。归属错或证据消失拒收，保留失败原因。
3. 粗剪常速看笑点。反应没落稳就延长尾姿，解释拖沓先收短空等。再放大波形、逐帧看开口、重音和收口，区分整句偏移与句内停顿。跳播中段和每个切点前后一秒，闪帧换切点，叠化吞动作改直切。
4. 终剪实际播放带字幕版本，核换人、声线、静音和道具。提前泄底就拆字幕或推迟第二条，挡嘴或价牌就移位。对照有字与无字画面，烧字版检查字幕区像素。复看改动处和相邻镜，最后通看整片。

## 只改 project.json

在非同步本地盘另建工作目录。复制[两镜示例](../examples/cookie.json)作 `project.json`，这是唯一可编辑的剪辑事实源，账本独立。工程用 UTF-8，路径相对工程所在目录。素材未齐能排演，渲染前必须备齐。助手从工程整理 `分镜.md`，从本次导出与审片证据整理 `验收.md`。修订后重新派生，不反向编辑产物。

- 顶层 `mode` 写入 `plan.json` 和 MP4 元数据。静帧预演、替身测试、未标模式的旧工程和数组默认 `rehearsal`，双验收通过仍只算预演。确认全片换成实拍并逐镜核对来源后，显式写 `"mode":"production"` 重新导出。脚本不能从像素判断素材来源。
- `fps` 固定 25，每帧 40 毫秒，48 kHz 每声道 1920 采样。`shots` 按剪辑顺序，唯一稳定的 `shotId` 如 `S01-01`。每镜需可解码的 `reference`、BT.709 矩阵/传递/原色齐全的 `video` 及 `lines`（无对白用空数组）。`action` 供导演使用。脚本不判断参考图与人物是否相符。
- 同源多段用不同镜号指向同一视频。先归一到 25 fps，从零基 `first` 取 `frames` 帧。`overlapPrevF` 为与前镜叠化帧数，首镜为 0，0 直切。叠化短于两镜，同一镜前后重叠之和不得超过镜长。`startF` = 前镜结束帧（不含）减重叠，首镜从 0 起。`totalFrames` = 镜长总和减重叠总和。两个派生值可省，写入必须吻合。
- 每句有全局唯一且不随剪辑改号的 `lineId`、`role`、原话 `text`、干声 `wav` 和镜内整数入点 `atF`。按实际开口排序，起点在本镜，可跨镜延续，不得相撞或越片尾。单句 WAV 用显式路径绑定 ID，省略路径时按镜号与两位句序查找。
- 一句默认一条 SRT。可拆成相对该句 WAV 起点的毫秒段，如 `"captions":[[0,600,"八块，"],[920,2800,"饭不够回来添。"]]`。按序不重叠、不超音长，拼回原文，气口可留空。
- 从技能目录运行 `python -B -X utf8 scripts/render.py project.json out`，把路径换成实际位置。输出目录须不存在。试移第二句用 `python -B -X utf8 scripts/render.py project.json moved --shift-frames L2 -3`。该句及字幕提前 120 毫秒，本地重新编码，零云端重渲。确认后回填 `atF`（示例 8 改 5），不要重复施加偏移。

## 普通话对白

默认只映射角色干声，静音全部视频原轨，不加旁白、配乐、环境声或拟音。无需私人声样。正式版按角色固定有本次用途许可的中文多角色声线、模型版本和参数，分角色回听短促回嘴、轻声和重读。线上配音先核发送台词与费用权限。

**Windows 预演**。在空的试音版本目录准备工程副本，`$lib` 指向技能目录。Windows PowerShell 5.1 的 [speak.ps1](../scripts/speak.ps1) 直接读工程的 `shots` 或镜头数组，镜号用 `shotId`、旧 `shot` 或 `id` 之一。

```powershell
& "$lib/scripts/speak.ps1" -Timeline project.json
```

需 System.Speech 可枚举的 zh-CN 桌面语音，缺失时安装简体中文语音功能。可用 `-Voice` 固定名称、`-ExtraRoles @{'店员'=@(0,1)}` 加角色。脚本用同一基础音色调速移调，输出 `镜号-两位句序.wav`，遇已有文件停止。仅将超过 200 毫秒的连续句尾静音裁到 60 毫秒，保留句中停顿和短尾音。按原句序与 ID 对应后再入工程，按新实长核字幕和碰撞。

**连读与停顿**。逐句像念清单时，试中文 B 版候选，同场同角连读，换人或情绪突变处分组。沿波形低能量气口切回，留住辅音和尾韵。首字对齐但“饭”早了 0.24 秒，在“块”后补 6 帧静音（每声道 11520 采样），接回原句，重测尾字和字幕。越界就调分句语速或重录。对照上下镜实听再决定，B 版尚未签收。

授权本地换声只约定输入输出，包内不含引擎。先核说话者同意、录音和模型许可。输入单人无串音干声，输出同一 `lineId` 的独立 48 kHz PCM WAV，留原件，核时长、重音、气口和收口。参考、声纹和权重仅留本地。

录音、母带和批量试音留本机，默认交文件链接与文字检查结果。确需模型听辨，整段会话累计优先只选有代表性的 5–15 秒，不重复送入。遇 “The combined audio input is too large” 停止重试，新会话只用文字交接目标、路径、已做步骤与下一步。

## 两镜离线试跑

只验证技术链路。将 `$lib` 设为技能目录绝对路径，在非同步本地空目录运行 PowerShell。示例仅含文本，先生成替身画面、参考图与测试音，不改 JSON。实际制作换成有权使用的素材。

```powershell
Copy-Item -LiteralPath "$lib/examples/cookie.json" .
$color = 'setparams=range=tv:color_primaries=bt709:color_trc=bt709:colorspace=bt709'
ffmpeg -v error -n -f lavfi -i color=gray:s=270x480 -frames:v 1 pair.png
ffmpeg -v error -n -f lavfi -i color=0x555555:s=270x480:r=25:d=3 -vf $color -c:v libx264 S01-01.mp4
ffmpeg -v error -n -f lavfi -i color=0xaaaaaa:s=270x480:r=25:d=3.2 -vf $color -c:v libx264 S01-02.mp4
ffmpeg -v error -n -f lavfi -i sine=f=400:r=48000:d=1 S01-01-01.wav
ffmpeg -v error -n -f lavfi -i sine=f=800:r=48000:d=1 S01-02-01.wav
python -B -X utf8 "$lib/scripts/render.py" cookie.json out
python -B -X utf8 "$lib/scripts/check_master.py" out/master.mp4
python -B -X utf8 "$lib/scripts/check_dialogue.py" out/master.mp4 out/dialogue.wav
```

预期 150 帧、6 秒，切点 75 帧。正式项目同样在每次渲染后单独跑最后两条命令。保留同目录 `plan.json`、`dialogue.wav`、`dialogue.srt` 和 `master.mp4`。非零退出先修复，缺 plan 的 UNCHECKED 不能算完整通过。

## 验收与交付

渲染命令可加 `--preview-subtitled`，从干净母版和本次 `dialogue.srt` 派生烧字审片副本 `preview-subtitled.mp4`，需非空字幕、FFmpeg 的 subtitles 滤镜与中文字库。缺字或位置不当须复看。双验收仍独立跑在 `master.mp4` 上。验收记录首行写明模式，只有 `production` 经双验收和声画审片通过才交正式成片。

- **结构**。记录文件版本、帧数、时长与检查退出码。`check_master.py` 查解码、时间戳、音画首尾一帧内和跳播一致性。默认母版 1080×1920、25 fps、SAR 1:1、BT.709、yuv420p、H.264 和 AAC 48 kHz 双声道。逐条复看 REVIEW。
- **内容**。有 plan 时核计划、字幕、静音和对白，还会调用对白检查。`check_dialogue.py` 另可独立运行，将同环境重编码的干声与成片 AAC 解码对比。SOURCE_AUDIO 时核原轨混入或编码器差异。两者独立于渲染器，均不能代替上述观看和回听。逐镜记证据、改动和复验结果。
- **未检项**。分列未看、未听、未测事项。未实听写“听感未验”，不以转写替代。合成信号不验证表演、发音、口型和字幕显示。

默认交可播放的 `master.mp4`、分镜和验收记录，字幕外挂。精修另交无烧字无原声的纯画面、48 kHz 对白 WAV 和按稳定 lineId 关联的单句 WAV、入点、SRT/ASS 与切点表。用 `plan.json` 的 startF 和 offsetSamples 算绝对入点，单句取自原干声。纯画面另行去音轨，ASS 从最终 SRT 派生，正式样式和画内字另做，脚本不自动输出这些文件或剪映草稿。复制后对照 SHA-256 并跳播副本。
