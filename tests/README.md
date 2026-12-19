# 离线回归

在仓库根目录运行。需 Python 3.10+ 标准库、根 README 指定的 FFmpeg / FFprobe，以及只读列出公开文件的 Git。无需登录、联网或付费。父子 Python 都禁写字节码，动态素材和输出随非同步系统临时目录清理。安装包沿用根 README 清单，不含 `tests/`。

**v2.1** 另需 Windows PowerShell 5.1、System.Speech 可用的 zh-CN 桌面语音、FFmpeg subtitles 滤镜和中文字库。实跑工程与旧数组试音，核尾静音和句中停顿，逐帧比对烧字副本与干净母版，查两种模式的元数据。合成画面只验接口和字幕区变化。另查前置核价与一次授权、跨日限额、并发预留、估算占用与实扣对账。

```powershell
python -B -X utf8 -m unittest discover -s tests -p 'test_*.py' -v
```

**M3 单入口**检查目录、许可和分发白名单，为[原样示例](../skills/lulu-video/examples/cookie.json)临时生成同名素材并实跑渲染和双验收。v1 用同一示例的旧数组投影保留旧接口断言。

**v1 冻结基线**必须全绿。实跑两镜导出和母版检查，独立解码计帧，核对两类不合格片及超时对白的拒绝原因。隐私检查查已跟踪与未忽略的新文件，只报序号和类别。正则筛查仍需配合发布前人工审查。

```powershell
python -B -X utf8 -m unittest discover -s tests -p "test_v1.py" -v
```

**v2 目标回归**必须全绿。逐项读 FAIL，ERROR 表示还要排查环境或夹具。缺入口、CLI 用法错误、错误原因不符都不能算拒绝成功。开发时不能跳过红项或降低母版标准。

```powershell
python -B -X utf8 -m unittest discover -s tests -p "test_v2*.py" -v
```

## M2 兼容接口

- 在 `skills/lulu-video/scripts/` 接生产入口。旧夹具用 `render.py timeline.json 输出目录`，沿用数组和原镜 WAV 名。镜头加 `overlapFrames` 与本地 `reference`，对白加全局唯一 `lineId`，可选 `captions` 为相对开口的 [起毫秒, 止毫秒, 原文] 列表。允许跨镜，禁止超过片尾。可传 `--shift-frames L3 -3` 仅移动指定句和关联字幕。
- 取[原三镜](test_v2_video.py)的 75/60/90 帧，只在第一处重叠 7 帧。直接解码检查 218 帧、128 帧直切、136 帧开口。每声道 418560 采样，按无损对白逐样比对，避开 AAC 填充。两句三条外挂字幕，6.20 秒空白。另用 `check_dialogue.py master.mp4 dialogue.wav` 对照干净版与混回源轨版。合成信号不验证发音、口型或烧录像素。
- `ledger.py project.json attempts.jsonl` 只记本地事件，绝不提交任务。日限额放项目，尝试独立追加。每进程从 stdin 接一个 JSON 请求，`reserve` 传 inputId、estimate，`charged`、`pendingRefund` 传 attemptId、amount，`unknown` 传 attemptId。成功追加一行含原字段和 attemptId 的记录，stdout 返回含该 ID 的 JSON。`today` 只读返回 charged、reserved 等，扩展字段见[本地预留](../skills/lulu-video/references/libtv.md)。拒绝不落预留。所有负例检查非零退出及 stderr 单一原因码，见用例。若接口定稿有变，只适配调用、字段和原因码映射，保留原始样本与产物断言。

## 留出题盲评

1. 饼干、护碗只供开发。独立保管人另封存未参与调试的剧本、参考图、验收点与题号映射，隔离于开发目录、示例和调参会话。先登记版本、唯一改动、预算、尝试数、停止条件和合格标准，再开题。见题后用于调参的题立即退役，记录原结果，换新题复测。
2. 每题 A/B 只变一项。固定其余输入、模型版本、参数、可控种子、重试规则与预算，事先确定选片方式。逐次记录题号、尝试 ID、实扣、已到账退款、产出秒数、弃用原因，保留失败和弃片。无片也占一次，禁止补抽后只报最佳。
3. 保管人去除版本线索，随机编号，给独立评委交叉安排 AB 和 BA，个人先锁定逐题记录再揭盲。逐镜核对剧情、角色、动作衔接、对白口型、字幕及母版，标记合格区间、失败原因和胜负或平局。无片判失败。
4. 按题和版本列总尝试、失败、弃片、交付合格秒数和净实扣。合格时段按最终时间线去重。每合格秒成本 = 全部尝试净实扣 ÷ 合格秒数，待退款不抵扣。零合格秒单列失败和费用，不作零成本，不从总账剔除。按同题配对汇总胜平负。
