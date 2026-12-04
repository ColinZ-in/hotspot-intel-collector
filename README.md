# hotspot-intel-collector

公共热点采集试点仓库：把确定性的 RSS/Atom/API 抓取从 Muse 大模型任务里拆出来，
交给 GitHub Actions 用普通 Python 脚本（**仅标准库，零依赖**）定时运行。
Muse 侧只读取本仓库产出的 `data/latest.json` 做原因/影响/观点/评分等分析，
不再逐页抓取，以降低耗时与积分消耗。

## 架构

```
GitHub Actions (cron 每30分钟, 分钟错开为 :07/:37)
  └─ collector/collect.py  并发抓取 15 个公开源 → 去重 → data/latest.json + data/YYYY-MM-DD.json
        └─ github-actions[bot] 有变更才提交
              └─ Muse 摄取任务读 raw latest.json → 有新增才做分析 → 写入两个空间
```

## 本地首跑实测（2026-12-04 17:15 北京时间，本机）

- 全程 **4.8 秒**，15 源中 **14 源成功**，去重后 **332 条**，`latest.json` JSON 合法。
- 对比此前 Muse 逐页抓一轮约十几分钟，采集环节快约两个数量级。

| 源 | 状态 | 首跑条数 | 备注 |
|---|---|---|---|
| CoinDesk | ⚠️ 间歇 429 | 0（首测曾 200/25 条） | 对当前出口 IP 限流；脚本已纳入，失败如实记入 `source_status`，下一轮自动重试 |
| MarketWatch 头条 | ✅ | 10 | Dow Jones 官方 feed |
| BBC News | ✅ | 30（上限截断） | |
| SEC EDGAR 当前备案 Atom | ✅ | 30（上限截断） | 须用带联系方式格式的声明 UA，否则 403（已在脚本中处理） |
| Cointelegraph | ✅ | 30（上限截断） | |
| DW | ✅ | 30（原 feed 149 条，上限截断） | |
| The Guardian | ✅ | 30（原 feed 45 条，上限截断） | |
| Al Jazeera | ✅ | 25 | |
| TechCrunch | ✅ | 20 | |
| The Verge | ✅ | 10 | Atom |
| Ars Technica | ✅ | 20 | |
| Hacker News | ✅ | 30 | 官方 Firebase API，Top Stories |
| arXiv cs.AI | ✅ | 30（原 feed 419 条，上限截断） | |
| Yonhap 韩联社英文 | ✅ | 30（原 feed 93 条，上限截断） | 地区=港台日韩 |
| NHK | ✅ | 7 | 地区=港台日韩 |

每源上限 30 条（`MAX_PER_SOURCE`），单源失败不中断整体，失败原因写进 `source_status`。

## 数据格式

`data/latest.json`：

- `generated_at`（UTC）/ `generated_at_beijing`（北京时间）
- `collector_seconds` 本轮耗时
- `source_status`：每源 `ok / count / error / seconds`
- `items[]`：`id`（URL+标题哈希）、`title`、`summary`、`url`（规范化）、`link`（原始）、
  `published`（UTC ISO）、`source`、`source_key`、`region`（全球/中国/美国/港台日韩/欧洲/其他）、`category`
- 去重：规范化 URL（去 utm 等跟踪参数）+ 标题哈希

Muse 侧消费地址（仓库建好后）：
`https://raw.githubusercontent.com/ColinZ-in/hotspot-intel-collector/main/data/latest.json`

## 安全

- **本仓库不含任何密钥、token、账号或个人信息**，只抓公开 RSS/API，不需要任何凭据。
- 公开仓库意味着代码、数据、运行日志全部公开，不要往这里提交任何敏感内容。

## 已知限制（不硬搬的源）

- GitHub Actions 的 cron **不保证准时**，高峰期延迟 5–30 分钟常见；适合热点抓取，
  不适合卡点报告（如 09:27 开盘），卡点任务仍留 Muse。
- 需要登录态 / 人机验证 / 真实浏览器的源不搬，继续由 Muse 低频兜底：
  雪球（登录）、Stocktwits（登录）、抖音（实时浏览器）、Reuters（DataDome 拦截）、
  X（云端 403）、知乎热榜（登录墙）等。
- GitHub 机房为境外 IP，个别国内源可能不通，逐源实测后再纳入，不通的不硬写进清单。
- Actions 定时任务在仓库 60 天无活动后会被停用；机器人自身的数据提交即算活动。
