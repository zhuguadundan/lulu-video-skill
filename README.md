# 噜噜短剧制作

把剧本和参考图片交给支持本地技能、能查看图片并运行命令的助手。它会共用一份分镜台本完成策划和制作。默认导出 9:16 竖屏短剧，只保留普通话角色对白。无需提供声音样本、手填节点编号或手动转交分镜。

## 使用条件与推荐配置

目前只建议**具备视频理解能力的模型**搭配**具备 Computer Use 能力的 Agent** 使用本仓库 Skill。当前只推荐 **Codex + GPT 6.3 Astra**。

## 第一次安装

1. 下载本仓库源码。在 Codex 中，将 `skills` 下的两个完整目录并排放入个人技能目录 `~/.agents/skills/`，重启客户端或新开会话确认已发现技能。已有同名技能先备份并避免重复加载。Windows 可在源码根目录用 PowerShell 执行下面的命令。

```powershell
$dest = Join-Path $HOME ".agents/skills"
New-Item -ItemType Directory -Force $dest | Out-Null
foreach ($name in "short-video-planning-master","libtv-cli") {
    $target = Join-Path $dest $name
    if (Test-Path -LiteralPath $target) { throw "已存在 $target，请先检查版本" }
    Copy-Item -Recurse -LiteralPath "skills/$name" -Destination $target
}
```

2. 只写分镜可直接开始。制作成片需 Python 3.10+、FFmpeg 8 或支持 `scale=reset_sar` 的构建（含 libx264、AAC）及 FFprobe，加入 PATH。用 `python --version`、`ffmpeg -version`、`ffprobe -version` 检查。默认配音用 Windows PowerShell 5.1 和已获准用于本次作品的普通话桌面语音。没有可用语音时在系统语言选项安装中文语音，或选用[其他授权预设](skills/libtv-cli/references/voices.md)。不附赠商业使用许可。
3. 需要生成画面时，从 LibTV 官方渠道安装适合系统的 CLI，解压后将 `libtv` 所在目录加入 PATH。可从[官方版本清单](https://liblibai-web-static.liblib.cloud/cli/latest/manifest.json)读取 version。Windows x64 可把版本号代入 `https://liblibai-web-static.liblib.cloud/cli/<版本号>/libtv-windows-amd64.zip` 下载。用 `libtv --help` 验证，再运行 `libtv login web --open` 在浏览器登录，`libtv project list` 检查账户空间。凭据留在本机。首次指定要使用的项目或允许新建项目，确认素材权利、可上传范围和费用上限。生成、在线配音与增强可能按量扣费，以当前报价为准。若已有本地画面，可跳过云端步骤。

## 从这里开始

在非同步的本地盘另建工作目录，打开会话，附一张两人同框图，例如噜噜在左、噜妹在右。说出下面这段话即可。

> 用噜噜短剧流程把这个剧本和附图做成成片。噜噜把最后一块饼干藏在背后，说“我没拿。”噜妹看见露出的一角，问“那你背后呢？”噜噜僵住。

只想看方案时加“只做分镜”。也可以说“续做上次的短剧”，指向原工作目录。助手会先查已有任务，缺图、角色对应不清或授权不足时说明缺口。若客户端没有自动匹配，输入 `$short-video-planning-master` 加上同一段需求即可。

完成后在工作目录查看 `分镜.md`、`验收.md` 和最新导出目录里的 `master.mp4`、独立对白 `dialogue.wav` 与外挂字幕 `dialogue.srt`。先试听两人的短句，再播放整片，检查换人、口型和字幕。复制到同步盘后对照 SHA256 并跳播副本。仅有台本或远端任务时还未出片。任务记录和试音文件留在本地。

## 公开包文件清单

根目录只分发本 README。下表列出 `skills/` 内两个目录的全部相对文件，共 17 个。示例只含文本。

| 技能目录 | 子目录 | 文件 |
| --- | --- | --- |
| short-video-planning-master | 根 | [SKILL.md](skills/short-video-planning-master/SKILL.md) |
| short-video-planning-master | references | [boss.md](skills/short-video-planning-master/references/boss.md)、[couple-seedance.md](skills/short-video-planning-master/references/couple-seedance.md) |
| short-video-planning-master | templates | [director-style-script-templates.md](skills/short-video-planning-master/templates/director-style-script-templates.md)、[seedance2-prompt-templates.md](skills/short-video-planning-master/templates/seedance2-prompt-templates.md) |
| libtv-cli | 根 | [SKILL.md](skills/libtv-cli/SKILL.md) |
| libtv-cli | references | [production.md](skills/libtv-cli/references/production.md)、[voices.md](skills/libtv-cli/references/voices.md)、[export.md](skills/libtv-cli/references/export.md) |
| libtv-cli | examples | [timeline.json](skills/libtv-cli/examples/timeline.json) |
| libtv-cli | examples/workflow | [boss.md](skills/libtv-cli/examples/workflow/boss.md)、[video-shot-pipeline.md](skills/libtv-cli/examples/workflow/video-shot-pipeline.md)、[multishot.md](skills/libtv-cli/examples/workflow/multishot.md) |
| libtv-cli | scripts | [speak.ps1](skills/libtv-cli/scripts/speak.ps1)、[lulu_voice.py](skills/libtv-cli/scripts/lulu_voice.py)、[render.py](skills/libtv-cli/scripts/render.py)、[check_master.py](skills/libtv-cli/scripts/check_master.py) |

职场篇含市井爽剧改稿例，提示词模板对照 Seedance 2.0 与 2.5。制作侧的 2026-12 模型表只作查参起点，每次提交前重查能力、参数和单价。按镜号收片、按任务核账。试镜有声方便对口型，成片另配普通话干声。默认用授权预设，本地换声需另装引擎，中文 B 版仅记录候选做法，均不附私人音色。

脚本支持本机逐句配音、直切合成、外挂 SRT 和母版结构检查。短叠化、中文连读切句、长句拆字幕、画内字和 ASS 烧录需另行处理。按三镜示例重算时间，烧录需支持 libass 的工具和获许可字体。默认母版为 1080×1920、25 fps、SAR 1:1、BT.709、yuv420p 的 H.264 MP4，含一条 AAC 48 kHz 双声道对白。工作版只供比较。按需授权整片增强到 2160×3840 后须重新验收。

## 排查与复核

- 没有识别图片时检查附件与读取权限。没有触发制作时确认两个技能目录各自直接包含 `SKILL.md`。
- 查看[交接样例](skills/short-video-planning-master/templates/director-style-script-templates.md)、[任务中断处理](skills/libtv-cli/references/production.md)和[导出验收](skills/libtv-cli/references/export.md)。付费任务超时先查原任务，避免重复扣费。
- 离线验证覆盖合成测试画面、系统语音、两镜拼接、[三镜叠化与异常时码](skills/libtv-cli/examples/workflow/multishot.md)、字幕和母版结构。逐个切点跳播、回听、核对字幕像素及人物表演仍需人工复查。在线生成效果、实际角色口型、外部换声模型及付费增强需在获准的项目上另验。
