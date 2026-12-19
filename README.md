# 水豚噜噜短剧 · v2.1

附上角色参考图，给一句剧本，就能从分镜做到竖屏短剧。无需声样或节点编号。

> 用 $lulu-video 做成片。噜噜把最后一块饼干藏到背后，说“我没拿。”噜妹看见露出的一角，问“那你背后呢？”噜噜把手往里一缩，切。

想先看方案就加“只策划”，零上传、零扣费。默认交付可播放的 `master.mp4`（1080×1920、25 fps、普通话对白）、`分镜.md` 和 `验收.md`。续做时指向原工作目录。

## 安装一次

使用具备视频理解能力的模型和具备 Computer Use 能力的 Agent。当前只推荐 **Codex + GPT 6.3 Astra**，能力以运行时预检为准。

1. 检查并停用旧技能 `short-video-planning-master`、`libtv-cli`，保留 LibTV 命令行工具。只将 [单入口](skills/lulu-video/SKILL.md) 所在的整个 `skills/lulu-video/` 复制到 `~/.agents/skills/lulu-video/`，有同名目录先备份比对，勿覆盖。新开会话确认只触发一次。
2. 只策划可直接开始。剪辑需 Python 3.10+、FFmpeg 8（含 libx264、AAC、xfade、scale 的 reset_sar）及 FFprobe，加入 PATH。另建非同步本地工作目录，准备获授权的中文语音。[两镜示例与离线试跑](skills/lulu-video/references/post.md)。
3. 有本地素材可跳过云端。要生成画面，从 LibTV 官方渠道安装 CLI，运行 `libtv login web --open` 登录。网页增强和对外发布需明确授权。

## 开拍前只确认一次

助手先自动查询账户余额、项目和模型规格，核对 CLI 或官网公开价，标明来源与日期，分清公开价、账户价和平台硬限价。上传或付费前[一屏确认](skills/lulu-video/references/libtv.md)方案和台词、账户项目、上传与复用范围、规格报价、单镜和单次上限、全程和日限额、请求和重试次数、止损条件。

批准后助手在授权内自动串行核价、预留、执行、下载、审片、后期双验收和交付，无需用户核价或逐镜确认。报价不可靠且无硬限价、权限变化、回执不明或累计实扣与预留超预算时，在下一笔付费前停下，做完可做的离线工作并集中报告。静帧预演标为 `rehearsal`，只有 `production` 实拍通过验收才交正式成片。

## 分发白名单

根目录只收 `README.md`、`LICENSE`。技能目录 `skills/lulu-video/` 只收以下相对路径，排除 `tests/`、本地素材和工程记录。

- `SKILL.md`、`examples/cookie.json`
- `references/director.md`、`references/libtv.md`、`references/post.md`
- `scripts/render.py`、`scripts/check_master.py`、`scripts/check_dialogue.py`、`scripts/ledger.py`、`scripts/speak.ps1`

[MIT 许可](LICENSE)覆盖源码。素材、声音和平台服务的使用权另行核对。
