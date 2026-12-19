# LibTV · 每次提交都有去处

## 先定位，再查价

优先 CLI。用干净工作目录，不读取或打印凭据。查询 `node` 时保持 stdin 为空，管道里的 JSON 可能造成意外连边。以下占位符按本次帮助和查询结果替换。

```text
libtv --help
libtv project list
libtv node list -p <UUID>
libtv model search -t video
libtv model <modelKey>
```

确认登录账户、个人或团队空间、项目名称和画布内容，重名以 UUID 定位。新建或切换须获准。`project list -p` 表示页码。上传、节点、下载均显式带项目 `-p <UUID>`，有分组时另核 `-g <分组ID>` 和上下游范围。

核 `properties` 枚举、`modeType.items` 入边类型和数量、`config` 字段映射、`rules` 组合限制。图生图定妆与视频生成分别查模式。核图序、比例、时长、分辨率、声音、输出数、并发和账户实际权限。确认当前计价单位、报价上界、已有在途与剩余额度。默认复用合格片，不花钱做模型竞赛。在线语音另查 `libtv model search -t audio`，只发送获准台词。

**2026-12 排障样例**。当时图片可用 `image2image`，下列视频用 `mixed2video`。图数不能从模式名推断。每次提交前重新查能力和价格。

| 模型 | 当时试拍档 | 竖屏键 | 遇错先查 |
| --- | --- | --- | --- |
| `magi-2` | `1080p` | `ratio=9:16` | 后端仅收单图，用同场图，勿再挂尾帧 |
| `happywan` | `480P` | `ratio=9:16` | 大写 P |
| `pixverse-v7` | `480P` | `ratio_mixed=9:16` | 只传这个比例键 |
| `star-video2.5` | `480p` | `ratio=9:16` | 小写 p，核说话人 |

## 建节点与运行分开

只上传获准且画布尚缺的素材。先按[后期试镜顺序](post.md)选镜。以下单图示意只用当前支持的字段，`-s` 写生成参数，`-u` 写节点属性。支持且报价获准时可开声定位口型，交付另配干声。

```text
libtv upload "定妆-v1" -p <UUID> -f "<图片文件>"
libtv node create "S01-01-v1" -p <UUID> -t video --left <图片节点ID> -s "model=<modelKey>" -s "modeType=mixed2video" -s "resolution=<档位>" -s "duration=<秒>" -s "<比例键>=9:16" -s "enableSound=on" --prompt "<单镜提示词>"
libtv node <生成节点ID> -p <UUID>
```

核对实际入边和参数。任何可能扣费的动作都先过以下预留，包括付费试镜、补镜、语音和增强。

### 本地预留

按账户与授权范围固定一份本机独立追加账本 `attempts.jsonl`，放在可回滚版本目录之外。回退 `project.json` 时不换账本，重新核实其数值字段 `dailyLimit` 与有效授权。不同机器不得各记各的并发提交。

```text
python -B -X utf8 scripts/ledger.py project.json attempts.jsonl
```

将路径替换为实际位置，每进程 stdin 送一个 JSON 后结束输入。脚本只记账，不调用平台。

1. `{"event":"today"}` 返回本机当日实扣 `charged` 和仍占用的 `reserved`（含跨日未结）。历史项目缺账本先核查，不能把返回零当余额。总额、请求和重试次数由 Agent 跨日逐次核对，串行决策，脚本仅校验日限。
2. 用账户项目、镜号、素材版本、模型参数和提示词等生成稳定输入标识，同输入保持不变。示例 `{"event":"reserve","inputId":"S01-01-v1","estimate":10}`，金额换成现场报价上界。锁内重放校验，实扣加在途再加本次估价不得超日限，追加落盘返回新 `attemptId` 才可提交一次。报价不明、拒绝、账本损坏或写入失败即停。
3. 本地按尝试关联镜号、版本、节点、参数、提交时间、任务号、输出 ID、回执、下载位置和实长。账本事件只传规定字段。回执不明追加 `{"event":"unknown","attemptId":"<原尝试号>"}`，保留占用，只查账单和任务历史，不重投、不换输入绕过。
4. 核实实际扣款后追加 `{"event":"charged","attemptId":"<原尝试号>","amount":9}`，从 reserve 或 unknown 结算，零扣也须有凭据。已扣待退用 `pendingRefund` 加同一尝试号和待退金额。待退款不抵扣。到账另存对账凭据，脚本无退款入账事件，不改旧行回补日限。

### 提交与恢复

下列首行才运行生成，有扣费风险。之后只查任务，按实际有媒体的**输出节点**下载。

```text
libtv node <生成节点ID> -p <UUID> -r
libtv node <生成节点ID> -p <UUID>
libtv download -p <UUID> -n <输出节点ID> -o "<本地版本目录>"
```

超时、写回失败、用户接手或进度停滞先核原任务、账单和产物。下载坏了只重下。一次多输出只计一次实扣。确认终止、无合格产物、原因已处理且授权仍足，才可重新预留。即使同输入再抽也要新 `attemptId`。连续两次同类失败改镜头设计，保留旧版记录。

## 网页接力

只有 CLI 不支持所需动作时才用 Computer Use 操作官方网页。例如整片高清增强，须已通过[母版验收](post.md)、确有需求并单独获准网页操作、上传和费用。复核账号、项目、输入整片版本、同名在途和最终报价，保留 25 fps，不插帧。完成预留后只提交一次，记回执即释放前台。前台被占或用户接手立即停，不抢焦点，不自动改用 DevTools。结果不明按 unknown 处理。

保留原母版。增强版按 2160×3840 另验帧数、声画、字幕、切点和细节收益，对照实际播放中的脸、字边和闪烁。无增益或未通过就交原版。发布另需授权。
