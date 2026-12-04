# hotspot-intel-collector

公共热点采集试点仓库：把确定性的 RSS/Atom/API 抓取从 Muse 大模型任务里拆出来，
交给 GitHub Actions 用普通 Python 脚本（**仅标准库，零依赖**）定时运行。
Muse 侧只读取本仓库产出的 `data/latest.json` 做原因/影响/观点/评分等分析，
不再逐页抓取，以降低耗时与积分消耗。

## 架构

```
GitHub Actions (cron 每30分钟, 分钟错开为 :07/:37)
  ├─ collector/collect.py  并发抓取 114 个公开源 → 去重 → data/latest.json + data/YYYY-MM-DD.json
  └─ collector/quotes.py   行情/板块/热度池 → data/quotes.json + data/sectors.json + data/hotpool.json
        └─ github-actions[bot] 有变更才提交
              └─ Muse 摄取任务读 raw 数据文件 → 有新增才做分析 → 写入两个空间
```

> 工作流 `.github/workflows/collect.yml` 已于 2026-12-04 18:57 由仓库所有者在网页端更新
> （commit 192e1dc4）：含 quotes.py 步骤（continue-on-error、文件不存在则跳过）、15 分钟 cron 兜底
> + 运行结束自链触发下一轮；quotes.py 推送入库后，下一轮运行即自动产出行情三件套。

完整覆盖矩阵（按两个空间的细分板块逐项实测）见 [SOURCE-MATRIX.md](SOURCE-MATRIX.md)。

## 实测结果

- **GitHub 首跑（旧版 15 源，2026-12-04 17:40）**：15/15 全部成功、357 条，机器人自动提交。
  其中 CoinDesk 在 GitHub IP 下恢复正常（25 条、0.08 秒）。
- **扩源版本地全量实测（2026-12-04 17:51）**：**91 源中 86 成功**，去重后 **1777 条**，
  全程 **28 秒**，`latest.json` **1.23 MB**。失败的 5 源均为官网公开接口、仅本地出口被拦/超时，
  已纳入并标注「待 GitHub 验证」，等下一轮 Actions 确认（失败会如实出现在 `source_status`）。
- **第二批本地全量实测（2026-12-04 18:06）**：**114 源中 108 成功**，去重后 **2224 条**，
  全程 **30 秒**，`latest.json` **1.57 MB**。新增研报与公告层（见下）；港交所披露易本地返回
  405、其余 5 个待验证源仍被本地出口拦/超时，均已纳入等 GitHub 环境确认。
  注意：91 源版本起各源在 GitHub 环境的真实状态，要等对应轮次 Actions 跑完才落定。

### 已验证源（86，本地跑通）

新闻国际：BBC World/Tech/Business/体育、DW（综合/商业/欧洲）、卫报（国际/商业/科技）、
半岛、NPR、CNBC 头条、Bloomberg Markets、MarketWatch、Nikkei Asia、SCMP、日本时报、
香港自由新闻 HKFP、Politico Europe、UN News、人民网、白宫新闻、GOV.UK

科技科学：TechCrunch、The Verge、Ars、Wired、MIT Tech Review、Product Hunt、Hacker News、
arXiv（cs.AI/cs.LG/cs.CL/q-fin）、IT之家、少数派、Nature、ScienceDaily、Phys.org、NASA

财经加密政策：CoinDesk、Cointelegraph、Decrypt、The Block、Bitcoin Magazine、SEC EDGAR、
美联储（新闻稿/演讲）、欧央行、英格兰银行、日本银行、Investing.com、
CoinGecko Trending、DeFiLlama、恐慌贪婪指数

港台日韩：韩联社（英/韩/中）、NHK、自由时报、中央社 CNA（产经/政治）、Yahoo! Japan Topics

商品：OilPrice、Mining.com、EIA

热榜与社区（带 rank/热度字段）：百度热搜、微博热搜、今日头条热榜、知乎热榜、百度贴吧热议、
B站热门、Google Trends（US/JP/TW/HK/GB/DE）、Stocktwits Trending、ApeWisdom、
Bluesky Trending、Mastodon Trending、维基百科中文热文

事件日历：ForexFactory 本周经济日历 JSON、Nasdaq 财报日历 API

研报与公告（第二批新增）：东方财富研报 API（个股/行业，带机构/研究员/评级/目标价，
为机构立场事实）、东方财富 A股公告、上交所公告、巨潮资讯公告、深交所公告、
SEC EDGAR 全文检索（近 7 日 Form 4）、MarketBeat RSS；
Google News RSS 聚合查询 13 组（A股/港股/美股/黄金原油/AI科技/券商研报，
及高盛、摩根大通、摩根士丹利、UBS、BlackRock 官网 site: 查询与英文评级/财报查询）
——Google News 为聚合口径、非原站直供，链接为 Google 跳转链接；
研报付费墙全文不抓取，只取公开元数据与摘要。

### 待 GitHub 验证（6，已纳入、本地被拦/超时/405）

| 源 | 本地结果 | 说明 |
|---|---|---|
| Euronews | 隧道 403 | 官网公开 feed euronews.com/rss |
| France 24 | 隧道 403 | 官网公开 feed france24.com/en/rss |
| 美国劳工统计局 BLS | 403 | 官方 feed bls.gov/feed/bls_latest.rss |
| FRED Blog | 超时 | 圣路易斯联储官方博客 feed |
| 虎嗅 | 超时 | 官方 feed huxiu.com/rss/0.xml |
| 港交所披露易公告 | 405 | 官方 titleSearchServlet POST 接口，本地被拒，待 GitHub 环境验证 |

### 已排除（死链/停更/伪 feed，不留在可用清单）

AP RSS（不可用）、Korea Herald（空 feed）、Korea Times（404）、RTHK（返回网页）、
Kitco（返回网页）、36氪 feed（已下线）、UDN（条目全空）、ESPN（空响应）、
WHO（内容陈旧）、GitHub Trending 第三方 API（全部不可用）、GDELT（超时且需预设检索式）、
抖音热榜（需签名）、B站排行榜（风控 -352）、新华社 RSS（404）、美国财政部/BIS RSS（404）等。
第二批新增排除：RSSHub 公共实例（本地 403/断连、此前有路由 404 记录，不稳定中转不纳入）、
投行官网直供 feed（高盛/摩根士丹利/摩根大通/BlackRock/Schwab 常见 feed 路径全 404、
Fidelity/UBS 403 或返回网页——这些官网无公开 RSS，观点层改由 Google News site: 查询覆盖）、
StockAnalysis RSS（404）、LSE RNS（未找到公开 feed，Investegate 返回网页冒充 feed）、
发现报告 fxbaogao（Next.js 应用、未找到公开列表接口）、同花顺研报页（404）/慧博（登录制）。
逐项原因见 SOURCE-MATRIX.md 文末。

## 第三批：行情 / 热点板块 / 动态热度池（collector/quotes.py，2026-12-04）

与新闻分开产出三个文件，全部数值来自公开接口实测、每条带数据时点，取不到标 `ok:false`+原因，绝不编造：

- **`data/quotes.json`（市场概览指数截面）**：25 个指数本地实测 **25/25 全通**——
  A股四指（上证/深成/创业板/沪深300，新浪）、美股三指（道指/纳指/标普500，新浪 gb_，Yahoo 兜底）、
  港台日韩六指（恒生/恒生科技/台湾加权/日经225/KOSPI 新浪 znb_；**TOPIX 无免费直供源，
  以东京上市 TOPIX ETF 1306.T 涨跌代理、已在数据内注明**）、欧洲五指（富时100/DAX/CAC40 新浪 znb_，
  欧洲斯托克50/600 Yahoo chart）、加密 BTC/ETH（OKX，CoinGecko 兜底）、
  商品五品种（金/WTI原油/银/铜/天然气，新浪全球期货 hf_，涨跌幅对昨结算，Yahoo 兜底）。
  Stooq 本地实测被其 JavaScript 浏览器校验页拦截、**未采用**；腾讯行情本地无响应、未采用（新浪已覆盖同批标的）。
- **`data/sectors.json`（热点板块，参考图口径）**：每市场 `sectors` 涨跌榜 + `top1` 今日风口（理由文案不写、留给 Muse 分析层）。
  A股=东方财富行业板块（涨幅前30+跌幅前10，带领涨股/成交额/主力净流入）+概念板块；
  美股=11 只 SPDR 板块 ETF（新浪）；加密=CoinGecko 分类市值前25（风口在市值前10分类中取涨幅第一，
  避免小分类成分变动造成的假涨幅）；商品=分品种涨跌；
  **港股/日韩/欧洲无轻量公开行业板块源**，以恒生系列/日经/TOPIX/KOSPI/欧洲宽基等指数代理，数据内 `note` 已注明口径。
  （此口径已被第四批修订：日本、欧洲已换真行业板块源，港股、韩国仍为代理，见下方第四批节。）
  ⚠️ 东财 push2 镜像群从本机出口间歇断连（独立调用可通、全量跑 5 次中 2 次全通，其余轮次 A股板块如实标 ok:false），
  GitHub 环境表现待落定；代码内已做多镜像+三轮重试+整块重试。
- **`data/hotpool.json`（动态观察池原料）**：不固定监控具体公司，按当天热度自动入池——
  A股东方财富人气榜 100 只（带名次/名次变化+新浪现价涨跌）、美股 Stocktwits Trending+ApeWisdom 合并 50+ 只
  （带关注数/Reddit 提及+新浪美股现价）、加密 CoinGecko Trending 15 只（带价格/24h涨跌）、
  港股东财成交额榜正股 30 只（成交额口径、非人气榜，已过滤窝轮/牛熊证）。

Muse 侧消费地址：`data/quotes.json` / `data/sectors.json` / `data/hotpool.json`（同仓库 raw 路径）。

## 第四批：TradingView 链接 + 日/欧真行业板块（2026-12-04）

- **TradingView 链接随数据返回**：`quotes.json` 每个指数、`sectors.json` 每个板块条目、`hotpool.json`
  每只个股/加密资产新增 `tv_symbol` / `tv_url`（`https://www.tradingview.com/symbols/<EXCHANGE>-<SYMBOL>/`）。
  代码逐个用 TradingView 自家 symbol search 接口核对，易混的（DAX、CAC40、富时100、台湾加权、铜、
  港股 700）另开 symbol 页实证；`TVC:NATURALGAS` 实测 404 不存在，天然气改用 `NYMEX:NG1!`
  （与铜 `COMEX:HG1!` 同为连续期货口径）。覆盖（本地实测）：指数 **25/25**；美股板块 ETF 11/11、
  日本板块 17/17、欧洲板块 19/19、商品 5/5；热度池 A股 100/100、港股 30/30、美股 49/57
  （未核对的 8 只为 Stocktwits 加密符号与境外上市符号，`tv_symbol=null` 并附图表页直填链接与
  `tv_note` 说明）、加密 11/15（4 只长尾币在 Binance 无 USDT 对，如实标 null）。
  东财 BK 板块与 CoinGecko 分类在 TV 无对应代码，条目 `tv_symbol=null`；A股板块另附领涨股的
  `leader_tv_url`。加密指数链接用 Binance USDT 交易对（行情源为 OKX/CoinGecko，口径在此注明）。
- **日本板块换真源**：`sectors.json` 新增 `日本` 市场——NEXT FUNDS TOPIX-17 行业ETF（东证
  1617–1633，代码与行业对应按 JPX 官方 ETF 清单）经 Yahoo chart 取涨跌，17/17 实测取到；
  口径为行业ETF代理（非指数本体），数据内 `note` 注明。
- **欧洲板块换真源**：`欧洲` 改为 iShares STOXX Europe 600 行业ETF（Xetra 19 只，覆盖全部
  supersector）经 Yahoo chart 取涨跌，19/19 实测取到；同为ETF代理口径，`note` 注明。
- **港股、韩国仍未解决（如实）**：港股——东财港股板块 fs（`m:116+t:7/8/11/12`、`m:90+t:4/5/6`）
  逐一实测均为空/无效清单，未找到可靠公开源，继续恒生系列指数代理；韩国——Naver 金融 업종
  旧页面已重定向到客户端渲染的新站 stock.naver.com，其内部行业接口路径未能确认（13+ 个候选
  API 地址均 404、页面 JS 无接口路径），继续 KOSPI 代理。两处 `note` 与 `source_status`
  （`kr_sectors: ok:false`）均已如实标注，不粉饰。`sectors.json` 市场键由 `日韩` 拆为 `日本`/`韩国`。

## 数据格式

`data/latest.json`：

- `generated_at`（UTC）/ `generated_at_beijing`（北京时间）
- `collector_seconds` 本轮耗时
- `source_status`：每源 `ok / count / error / seconds`
- `items[]`：`id`（URL+标题哈希）、`title`、`summary`、`url`（规范化）、`link`（原始）、
  `published`（UTC ISO）、`source`、`source_key`、`region`（全球/中国/美国/港台日韩/欧洲/其他）、
  `category`；热榜类条目另带 `rank` / `heat`（接口给的热度值）；
  研报/公告类条目另带 `subtype`（研报/公告/财报日历），研报条目的 summary 含
  机构/研究员/评级/目标价（接口给的才写，均为机构立场、非已证实事实）
- 去重：规范化 URL（去 utm 等跟踪参数）与标题的组合哈希

Muse 侧消费地址：
`https://raw.githubusercontent.com/ColinZ-in/hotspot-intel-collector/main/data/latest.json`

## 安全

- **本仓库不含任何密钥、token、账号或个人信息**，只抓公开 RSS/API，不需要任何凭据。
- 公开仓库意味着代码、数据、运行日志全部公开，不要往这里提交任何敏感内容。

## 已知限制（不硬搬的源）

- GitHub Actions 的 cron **不保证准时**，高峰期延迟 5–30 分钟常见；适合热点抓取，
  不适合卡点报告（如 09:27 开盘），卡点任务仍留 Muse。
- 需要登录态 / 人机验证 / 真实浏览器的源不搬，继续由 Muse 低频兜底：
  雪球（登录）、抖音（实时浏览器/签名）、Reuters（DataDome 拦截）、X（云端 403）等。
- 板块缺口现状（第三批后）：A股公告与研报元数据已接入（东财/巨潮/上深交易所）；
  指数行情截面、A股/美股/加密/商品板块榜、动态热度池已接入（见第三批节）；
  港交所披露易已纳入待 GitHub 验证；仍无公开可跑源的只剩龙虎榜/两融（AKShare 非标准库）、
  券商研报**全文**（付费墙，只取公开元数据）、中国政策官方层、CME、港股与韩国的行业板块细分
  （日本、欧洲已于第四批换成行业ETF真源；港股/韩国暂以指数代理，原因见第四批节）——维持
  Muse 侧处理或代理口径，逐项缺口见 SOURCE-MATRIX.md。
- GitHub 机房为境外 IP，个别国内源可能不通；已逐源实测，状态以 `source_status` 为准。
- Actions 定时任务在仓库 60 天无活动后会被停用；机器人自身的数据提交即算活动。
