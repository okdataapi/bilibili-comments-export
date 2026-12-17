# B站评论怎么导出？贴视频链接或 BV 号，评论和楼中楼回复存成 Excel / CSV

B站评论导出工具：把哔哩哔哩视频链接、BV 号或 b23.tv 短链交给 `bilibili_comments.py`，评论（加 `--replies` 连楼中楼回复一起）
存成 Excel 能直接打开的 CSV，也能另存 `.xlsx` 和 JSON Lines，带点赞数、回复数、发布时间和 IP 属地，可以按热门或最新排序。
**不用登录 B 站，不用 Cookie，不开浏览器，也不用自己写爬虫**：一个 Python 文件，只用标准库，Python 3.9 以上就能跑。

适合：B站评论采集做口碑分析、把一条视频的评论批量导出到 Excel、整理弹幕之外的观众反馈、把评论喂给 AI 做总结。

[网页版：贴链接先看第一页评论](https://okdata.online/zh/tools/bilibili-comments/?src=gh-bilibili-comments-export) ·
[注册拿 Key](https://okdata.online/zh/signup/?src=gh-bilibili-comments-export)（新 key 自带 $0.20 试用额度） ·
[评论接口文档](https://okdata.online/zh/apis/bilibili/videos/comments/list/?src=gh-bilibili-comments-export) ·
[回复接口文档](https://okdata.online/zh/apis/bilibili/comments/replies/list/?src=gh-bilibili-comments-export) ·
[English](#english)

## 安装

```bash
npx skills add okdataapi/bilibili-comments-export     # 装成 AI 助手的 Skill（Claude Code、Codex、Cursor 等）
# 或者直接用脚本：
git clone https://github.com/okdataapi/bilibili-comments-export && cd bilibili-comments-export
```

## 用法

```bash
export OKDATA_API_KEY=okd_...      # 或者 cp .env.example .env 再填进去；不要写进代码或提交到仓库

python3 bilibili_comments.py https://www.bilibili.com/video/BV1xNm2zGEAD          # 默认 5 页，约 100 条，热门在前
python3 bilibili_comments.py BV1xNm2zGEAD --sort latest --pages 10                 # 最新的评论在前
python3 bilibili_comments.py BV1xNm2zGEAD --replies --reply-threads 20 --xlsx      # 前 20 条热评带楼中楼回复，另存 Excel
python3 bilibili_comments.py --file videos.txt --all --budget 1                    # 一行一个视频，读到最后一页，整次最多 $1
python3 bilibili_comments.py BV1xNm2zGEAD --pages 20 --replies --dry-run           # 只看计划和最多花多少，不调用
```

还没有 Key 也可以先跑：脚本只打印这次要读几页、最多花多少和去哪注册，不调用收费接口。

链接里有 BV 号就行，`?p=2`、`spm_id_from` 这些参数不影响；App 分享出来的“【标题-哔哩哔哩】 https://b23.tv/…”整段粘贴也行，
b23.tv 短链要先解析出 BV 号，多一次调用。

## 真实运行

2026 年 12 月 18 日，导出 12 月 17 日 [B站热门视频榜](https://okdata.online/zh/tools/hot-search/bilibili/videos/2026-12-17/?src=gh-bilibili-comments-export)
上一条《复联5》无剧透点评的评论，读 2 页，给前 3 条热评各读 1 页楼中楼回复：

```text
$ python3 bilibili_comments.py https://www.bilibili.com/video/BV1xNm2zGEAD --pages 2 --replies --reply-threads 3 --hide-names --json --budget 0.05
计划：1 条视频，每条最多 2 页评论（约 40 条）；最多 $0.0125
  --replies：前 3 条有回复的评论再读 1 页回复，每页 $0.0025
[1/1] https://www.bilibili.com/video/BV1xNm2zGEAD
  评论第 1 页：20 条，扣费 $0.0025
    回复 327268414560：20 条
    回复 323328901569：20 条
    回复 323334825105：20 条
  评论第 2 页：20 条，扣费 $0.0025
  评论 40 条，回复 60 条，存到 out/BV1xNm2zGEAD.csv, out/BV1xNm2zGEAD.jsonl
调用 5 次，共扣费 $0.0125，余额 $…。
```

导出的一部分在 [examples/BV1xNm2zGEAD.csv](examples/BV1xNm2zGEAD.csv)（用了 `--hide-names`，评论者昵称换成了 用户1、用户2……）。其中几行：

| type | published_at_beijing | text | likes | replies | ip_location |
|---|---|---|---:|---:|---|
| comment | 2026-12-17 11:54:48 | 如果时间线是连续的，那他就是复联嘴最严的人（ | 3114 | 69 | |
| reply | 2026-12-17 12:33:55 | 打完56一句话都不说这一块[笑哭] | 1205 | | 江西 |
| comment | 2026-12-16 14:18:56 | 通关五六而不剧透之人[doge] | 3580 | 68 | |
| reply | 2026-12-16 14:22:44 | 看完5感觉这位不会是熟悉的老美队[笑哭] | 124 | | 云南 |

这一次一级评论没有带 IP 属地，楼中楼回复带了；平台没给的就留空。

## 导出哪些列

每个视频一个 `out/<BV 号>.csv`（带 BOM，Excel 打开中文不乱码）；加 `--xlsx` 另存 `.xlsx`，加 `--json` 另存 `.jsonl`。

| 列 | 意思 |
|---|---|
| `bvid` | 视频 BV 号 |
| `type` | `comment` 一级评论，`reply` 楼中楼回复（紧跟在它的评论后面） |
| `comment_id` | 评论或回复的 ID |
| `reply_to` | 回复的是哪一条（一级评论为空） |
| `published_at_beijing` / `published_at_utc` | 发布时间，北京时间和 UTC 各一列 |
| `text` | 评论正文，表情写成 `[doge]` 这样 |
| `likes` | 点赞数 |
| `replies` | 这条评论下的回复数（只有一级评论有） |
| `ip_location` | IP 属地，平台给了才有 |
| `author_name` / `author_id` | 评论者昵称和 UID（`--hide-names` 时换成 用户1、用户2……） |

以 `=`、`+`、`-`、`@` 开头的文字，CSV 里会在前面加一个 `'`，免得 Excel 把它当公式执行；要原样的文字用 `--xlsx` 或 `--json`。

## 花多少

| 做什么 | 接口 | 价格 |
|---|---|---|
| 评论，每页约 20 条 | `bilibili.list.video_comments` | $0.0025 / 页 |
| 楼中楼回复（`--replies`），每页约 20 条 | `bilibili.list.comment_replies` | $0.0025 / 页 |
| 解析 b23.tv 短链 | `bilibili.get.video` | $0.0025 / 次 |

价格以 [接口目录](https://api.okdata.online/v1/catalog) 为准，脚本每次运行前会读一次。按次计费，没有订阅，详见 [计费说明](https://okdata.online/zh/docs/billing/?src=gh-bilibili-comments-export)。

- 开跑前先打印最多花多少；超过 `--budget`（默认 $0.5）就不跑。
- `--all` 和不限 `--reply-threads` 的 `--replies` 事先算不出总数：读到 `--budget` 就停，已经拿到的照样存下。
- 翻页时和前面重复的评论按 ID 去掉；一整页都重复就不再往下翻。
- 每次调用带一个新的 `Idempotency-Key`；网络断了重试同一页时沿用同一个，服务端直接返回第一次的结果。

## 参数

| 参数 | 默认 | 说明 |
|---|---|---|
| 视频 | | 链接、BV 号或 b23.tv 短链，可以给多个 |
| `--file` | | 一行一个视频的文本文件（`#` 开头的行跳过） |
| `--pages N` | 5 | 每个视频读几页评论 |
| `--all` | 关 | 读到最后一页（受 `--budget` 限制） |
| `--sort` | `hot` | `hot` 热门在前，`latest` 最新在前 |
| `--replies` | 关 | 同时导出楼中楼回复 |
| `--reply-pages N` | 1 | 每条评论读几页回复 |
| `--reply-threads N` | 不限 | 最多给几条评论读回复（按评论顺序） |
| `--hide-names` | 关 | 评论者昵称换成 用户1、用户2……，正文里的 @昵称 换成 @某用户 |
| `--xlsx` | 关 | 另存 Excel（需要 `pip install openpyxl`） |
| `--json` | 关 | 另存 JSON Lines |
| `--out` | `out` | 输出目录 |
| `--budget` | 0.5 | 这次最多花多少美元 |
| `--dry-run` | 关 | 只看计划和最多花多少 |

## 在 AI 助手里用

装成 Skill（`npx skills add okdataapi/bilibili-comments-export`）后直接说：“把这个 B 站视频的评论导出成 Excel，前 20 条热评带回复，
再总结观众最在意的三件事，先告诉我最多花多少。”写法见 [SKILL.md](SKILL.md)。

也可以把 okdata 的远程 MCP（`https://api.okdata.online/mcp`）接进 Claude Code、Cursor 等，让 AI 直接调同样的接口。
Claude Code 在项目里放一个 `.mcp.json`，Key 从环境变量 `OKDATA_API_KEY` 读，不写进文件：

```json
{
  "mcpServers": {
    "okdata": {
      "type": "http",
      "url": "https://api.okdata.online/mcp",
      "headers": { "Authorization": "Bearer ${OKDATA_API_KEY}" }
    }
  }
}
```

其他客户端看 [MCP 接入说明](https://okdata.online/zh/mcp/?src=gh-bilibili-comments-export)。抖音评论用姊妹仓库
[douyin-comments-export](https://github.com/okdataapi/douyin-comments-export)。

## 常见问题

**导出 B 站评论要登录吗？** 不用。脚本用你的 okdata Key 调接口，不需要 B 站账号、Cookie 或浏览器。

**能批量导出多个视频的评论吗？** 能。命令后面给多个链接或 BV 号，或者用 `--file` 给一个列表，每个视频各存一个文件。

**楼中楼回复怎么导出？** 加 `--replies`。每条有回复的评论默认读 1 页（约 20 条），要更多用 `--reply-pages`；只想要前几条热评的回复，用 `--reply-threads`。

**能导出全部评论吗？** 加 `--all` 一页页往下读，评论多的视频把 `--budget` 调大。

**弹幕能导出吗？** 这个脚本只导评论。弹幕接口见 [B站弹幕](https://okdata.online/zh/apis/bilibili/videos/danmaku/list/?src=gh-bilibili-comments-export)。

---

## English

**Export Bilibili comments to Excel or CSV, no login.** Give `bilibili_comments.py` one or more Bilibili video links, BV IDs or b23.tv
short links. It saves the comments, hottest or newest first, and with `--replies` the replies under them, to a CSV per video that
opens in Excel (`--xlsx` for an .xlsx file, `--json` for JSON Lines): text, likes, reply count, time and IP region where Bilibili shows it.
No Bilibili account, no cookies, no browser, no scraper to maintain: one Python 3.9+ file, standard library only.

```bash
git clone https://github.com/okdataapi/bilibili-comments-export && cd bilibili-comments-export
export OKDATA_API_KEY=okd_...
python3 bilibili_comments.py "https://www.bilibili.com/video/<BV id>" --pages 10 --sort latest --replies --xlsx
```

A page of about 20 comments is $0.0025, pay per call with no subscription; the script prints the most a run can cost before it starts
and stops at `--budget`. Without a key it prints the plan and where to sign up, and calls nothing.
[Get a key](https://okdata.online/signup/?src=gh-bilibili-comments-export): a new key comes with $0.20 of trial credit.
[Endpoint docs](https://okdata.online/apis/bilibili/videos/comments/list/?src=gh-bilibili-comments-export) ·
[MCP server](https://okdata.online/mcp/?src=gh-bilibili-comments-export)

## 说明

- 这是 [okdata](https://okdata.online/zh/?src=gh-bilibili-comments-export) 的示例工具，和哔哩哔哩没有关系；脚本只调用 okdata 的接口，本身没有爬虫。
- 只导出公开评论。请尊重评论者的隐私：分析说了什么，不要给评论者建档。
- 测试：`python3 -m unittest discover -s tests`（本地模拟服务器，不联网、不花钱）。
- 问题和建议请提 issue。MIT 许可证。
