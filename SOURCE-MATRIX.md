# 信息源覆盖矩阵（2026-12-04 实测）

口径：只收官网公开 RSS/Atom/官方公开 JSON API（纯标准库可跑、无凭据）。
实测环境为本机出口 IP；标注「待 GitHub 验证」的源地址为官网公开接口、仅本地被拦/超时，
已纳入采集器，靠 `source_status` 透明记录，等 Actions 环境确认。
死链/停更/返回网页冒充 feed 的源一律进文末「已排除」表，不留在可用清单里。

本地全量实测（2026-12-04 17:51）：**91 源中 86 成功、去重后 1777 条、28 秒、latest.json 1.23 MB**。
第二批（RSS 转换 + 研报/公告接口，2026-12-04 18:06）：**114 源中 108 成功、去重后 2224 条、30 秒、latest.json 1.57 MB**。
（GitHub 首跑旧版 15 源曾 15/15；91 源版起各源在 GitHub 环境的真实状态待对应轮次 Actions 后确认。）

图例：✅已纳入并本地跑通 ｜ ⏳已纳入待 GitHub 验证 ｜ ❌缺口（无公开可跑源，需 Muse 侧抓取/登录）

## 一、金融投资分析空间

### 股市 · A股
| 源 | 类型 | 地址 | 实测 | 纳入 | 地区 | 备注 |
|---|---|---|---|---|---|---|
| IT之家 | RSS | ithome.com/rss/ | ✅ 25 条 | ✅ | 中国 | 科技/产业新闻含 A股公司 |
| 人民网 | RSS | people.com.cn/rss/politics.xml | ✅ 25 条 | ✅ | 中国 | 政策与社会 |
| 百度热搜/微博热搜/今日头条/知乎热榜/贴吧热议 | API | 见热榜节 | ✅ | ✅ | 中国 | A股话题热度侧写 |
| 东方财富公告 API | API | np-anotice-stock.eastmoney.com/api/security/ann | ✅ 30 条 | ✅ | 中国 | A股全市场公告（ann_type=A），带个股/栏目 |
| 巨潮资讯公告 API | API(POST) | cninfo.com.cn/new/hisAnnouncement/query | ✅ 30 条（首测超时、复测跑通） | ✅ | 中国 | AKShare 同款官方接口 |
| 上交所公告 API | API | query.sse.com.cn/security/stock/queryCompanyBulletin.do | ✅ 25 条 | ✅ | 中国 | 近 7 日沪市公告，链接为官方 PDF |
| 深交所公告 API | API(POST) | szse.cn/api/disc/announcement/annList | ✅ 30 条（首测超时、复测跑通） | ✅ | 中国 | AKShare 同款官方接口 |
| Google News A股 | RSS | news.google.com/rss/search?q=A股 | ✅ 20 条 | ✅ | 中国 | Google 聚合口径、非原站直供 |
| 财联社电报 | RSS（第三方 RSSHub 转换） | rsshub.liumingye.cn/cls/telegraph | ✅ 20 条（2026-12-05 本地实测） | 待 GitHub 环境验证 | 中国 | 官方接口需签名不可直抓，经第三方公共实例转 RSS；实例失效时源状态会如实显示失败 |
| 第一财经 | RSS（第三方 RSSHub 转换） | rsshub.liumingye.cn/yicai/latest | ✅ 30 条（2026-12-05 本地实测） | 待 GitHub 环境验证 | 中国 | 同上，第三方转换口径 |
| 每日经济新闻 | RSS（第三方 RSSHub 转换） | rsshub.liumingye.cn/nbd/daily | ✅ 20 条（2026-12-05 本地实测） | 待 GitHub 环境验证 | 中国 | 同上，第三方转换口径 |
| 华尔街见闻A股快讯 | JSON API | api-one-wscn.awtmt.com/apiv1/content/lives?channel=a-stock-channel | ✅ 17 条（2026-12-05 本地实测） | 待 GitHub 环境验证 | 中国 | 金融市场直供快讯，与 GN A股并列 |
| 华尔街见闻美股快讯 | JSON API | api-one-wscn.awtmt.com/apiv1/content/lives?channel=us-stock-channel | ✅ 20 条（2026-12-05 本地实测） | 待 GitHub 环境验证 | 美国 | 金融市场直供快讯 |
| 金十数据快讯 | JS 数据文件 | jin10.com/flash_newest.js | ✅ 25 条（2026-12-05 本地实测，已滤英文重复条） | 待 GitHub 环境验证 | 全球 | 政策宏观快讯 |
| 新浪财经滚动 | JSON API | feed.mix.sina.com.cn/api/roll/get?pageid=153&lid=2516 | ✅ 30 条（2026-12-05 本地实测） | 待 GitHub 环境验证 | 全球 | 股票滚动，含 A股/美股混合内容，按全球口径入池 |
| 龙虎榜/两融/北向 | — | AKShare 需非标准库依赖且上游为东财接口 | 未纳入 | ❌ | 中国 | **缺口：Muse 侧（AKShare）**（公告缺口第二批已补上） |

### 股市 · 美股
| 源 | 类型 | 地址 | 实测 | 纳入 | 地区 | 备注 |
|---|---|---|---|---|---|---|
| MarketWatch 头条 | RSS | feeds.content.dowjones.io/public/rss/mw_topstories | ✅ 10 | ✅ | 美国 | |
| CNBC Top News | RSS | search.cnbc.com/rs/search/combinedcms/view.xml?partnerId=wrss01&id=100003114 | ✅ 25 | ✅ | 美国 | 官方 RSS（平替原 CNBC 网页层） |
| Bloomberg Markets | RSS | feeds.bloomberg.com/markets/news.rss | ✅ 20 | ✅ | 美国 | 标题层 |
| SEC EDGAR 当前备案 | Atom | sec.gov/cgi-bin/browse-edgar?...output=atom | ✅ 25 | ✅ | 美国 | 公司公告/观察池触发 |
| SEC EDGAR 全文检索 (Form 4) | API | efts.sec.gov/LATEST/search-index | ✅ 6（近 7 日窗口） | ✅ | 美国 | 检索口径补充：内部人申报，链接为 Archives 原文 |
| MarketBeat | RSS | marketbeat.com/feed/ | ✅ 20 | ✅ | 美国 | 官方新闻 feed（含评级类文章）；/rss/ 路径为 Cloudflare 页，已弃 |
| Google News 美股/财报英文 | RSS | news.google.com/rss/search（earnings 查询） | ✅ 20 | ✅ | 美国 | Google 聚合口径 |
| Investing.com News | RSS | investing.com/rss/news.rss | ✅ 10 | ✅ | 全球 | |
| Stocktwits Trending | API | api.stocktwits.com/api/2/trending/symbols.json | ✅ 30 | ✅ | 美国 | 公开接口（非登录态），带关注数 |
| ApeWisdom | API | apewisdom.io/api/v1.0/filter/all-stocks/page/1 | ✅ 30 | ✅ | 美国 | Reddit 提及量，标注二手口径 |

### 股市 · 港台日韩
| 源 | 类型 | 地址 | 实测 | 纳入 | 地区 | 备注 |
|---|---|---|---|---|---|---|
| Nikkei Asia | RSS | asia.nikkei.com/rss/feed/nar | ✅ 25 | ✅ | 港台日韩 | 无发布时间字段 |
| SCMP | RSS | scmp.com/rss/91/feed | ✅ 25 | ✅ | 港台日韩 | |
| Hong Kong Free Press | RSS | hongkongfp.com/feed/ | ✅ 25 | ✅ | 港台日韩 | |
| Japan Times | RSS | japantimes.co.jp/feed/ | ✅ 25 | ✅ | 港台日韩 | |
| 韩联社 EN/KR/CN | RSS | en.yna.co.kr / www.yna.co.kr/rss / cn.yna.co.kr | ✅ 各 25 | ✅ | 港台日韩 | 三语种 |
| NHK | RSS | www3.nhk.or.jp/rss/news/cat0.xml | ✅ 7 | ✅ | 港台日韩 | 日文国内新闻 |
| 日本银行 BoJ | RSS | boj.or.jp/rss/whatsnew.xml | ✅ 20 | ✅ | 港台日韩 | 日文 |
| 自由时报 LTN | RSS | news.ltn.com.tw/rss/all.xml | ✅ 25 | ✅ | 港台日韩 | |
| 中央社 CNA 产经/政治 | RSS | feeds.feedburner.com/rsscna/finance、rss.cna.com.tw/rsscna/rss/politics.xml | ✅ 各 20 | ✅ | 港台日韩 | CNA 官网 RSS 服务页公布的官方 feed |
| Yahoo! Japan Topics | RSS | news.yahoo.co.jp/rss/topics/top-picks.xml | ✅ 8 | ✅ | 港台日韩 | |
| 港交所披露易公告 | API(POST) | www1.hkexnews.hk/search/titleSearchServlet.do | 本地 405（官方接口被拒） | ⏳ | 港台日韩 | 已纳入待 GitHub 验证；新闻层另由 SCMP/HKFP 覆盖 |
| 台交所/日交所/KRX 公告 | — | 无公开 RSS | 未纳入 | ❌ | 港台日韩 | **缺口：Muse 侧** |

### 股市 · 欧洲
| 源 | 类型 | 地址 | 实测 | 纳入 | 地区 | 备注 |
|---|---|---|---|---|---|---|
| The Guardian（国际/商业/科技） | RSS | theguardian.com/{world,business,technology}/rss | ✅ 25/20/20 | ✅ | 欧洲 | |
| DW（综合/商业/欧洲） | RSS | rss.dw.com/rdf/rss-en-{all,bus,eu} | ✅ 25/20/20 | ✅ | 欧洲 | |
| BBC Business | RSS | feeds.bbci.co.uk/news/business/rss.xml | ✅ 25 | ✅ | 全球 | |
| Politico Europe | RSS | politico.eu/feed/ | ✅ 10 | ✅ | 欧洲 | |
| Euronews | RSS | euronews.com/rss | 本地隧道 403 | ⏳ | 欧洲 | 官网公开 feed，待 GitHub 验证 |
| France 24 | RSS | france24.com/en/rss | 本地隧道 403 | ⏳ | 欧洲 | 官网公开 feed，待 GitHub 验证 |
| Google Trends GB/DE | RSS | trends.google.com/trending/rss?geo=GB/DE | ✅ 各 10 | ✅ | 欧洲 | 带搜索量级 |

### 加密货币
| 源 | 类型 | 地址 | 实测 | 纳入 | 地区 | 备注 |
|---|---|---|---|---|---|---|
| CoinDesk | RSS | coindesk.com/arc/outboundfeeds/rss/ | ✅ 25（本地首轮曾 429，GitHub 首跑正常） | ✅ | 美国 | |
| Cointelegraph | RSS | cointelegraph.com/rss | ✅ 25 | ✅ | 全球 | |
| Decrypt | RSS | decrypt.co/feed | ✅ 25 | ✅ | 全球 | |
| The Block | RSS | theblock.co/rss.xml | ✅ 20 | ✅ | 全球 | |
| Bitcoin Magazine | RSS | bitcoinmagazine.com/feed | ✅ 10 | ✅ | 美国 | |
| CoinGecko Trending | API | api.coingecko.com/api/v3/search/trending | ✅ 15 | ✅ | 全球 | 带名次/24h 涨跌 |
| DeFiLlama Protocols | API | api.llama.fi/protocols | ✅ 30 | ✅ | 全球 | 链上 TVL 24h 异动 Top（全量协议按 TVL 前 300 再按异动排序） |
| 恐慌贪婪指数 | API | api.alternative.me/fng/ | ✅ 1 | ✅ | 全球 | 每日情绪值 |

### 大宗商品
| 源 | 类型 | 地址 | 实测 | 纳入 | 地区 | 备注 |
|---|---|---|---|---|---|---|
| OilPrice | RSS | oilprice.com/rss/main | ✅ 15 | ✅ | 全球 | 能源 |
| Mining.com | RSS | mining.com/feed/ | ✅ 25（需浏览器 UA） | ✅ | 全球 | 金属矿业 |
| EIA Today in Energy | RSS | eia.gov/rss/todayinenergy.xml | ✅ 15 | ✅ | 美国 | 官方能源数据 |
| Kitco | RSS | kitco.com/news/rss/ 返回 HTML 网页 | 排除 | ❌ | 全球 | 见已排除表 |
| CME | — | 未找到公开 RSS | 未纳入 | ❌ | 美国 | **缺口：Muse 侧** |

### 机构资金流动 / 机构研报与观点
| 源 | 类型 | 地址 | 实测 | 纳入 | 地区 | 备注 |
|---|---|---|---|---|---|---|
| 美联储新闻稿/演讲 | RSS | federalreserve.gov/feeds/{press_all,speeches}.xml | ✅ 20/15 | ✅ | 美国 | 机构观点一手 |
| 欧央行 ECB Press | RSS | ecb.europa.eu/rss/press.xml | ✅ 15 | ✅ | 欧洲 | |
| 英格兰银行 BoE | RSS | bankofengland.co.uk/rss/news | ✅ 20 | ✅ | 欧洲 | |
| 日本银行 BoJ | RSS | 见港台日韩节 | ✅ | ✅ | 港台日韩 | |
| FRED Blog | RSS | fredblog.stlouisfed.org/feed/ | 本地超时 | ⏳ | 美国 | 圣路易斯联储官方博客，待 GitHub 验证 |
| BLS 新闻稿 | RSS | bls.gov/feed/bls_latest.rss | 本地 403 | ⏳ | 美国 | 官方 feed，待 GitHub 验证 |
| 东方财富研报 API（个股） | API | reportapi.eastmoney.com/report/list?qType=0 | ✅ 30 | ✅ | 中国 | 带机构/研究员/评级/目标价（机构立场事实）+PDF 编号链接 |
| 东方财富研报 API（行业） | API | reportapi.eastmoney.com/report/list?qType=1 | ✅ 30 | ✅ | 中国 | 行业/策略研报，同上口径 |
| Google News 券商研报（中文） | RSS | news.google.com/rss/search?q=券商+研报+评级+目标价 | ✅ 20 | ✅ | 中国 | Google 聚合口径 |
| Google News 英文评级 | RSS | news.google.com/rss/search?q=analyst+rating+price+target… | ✅ 20 | ✅ | 美国 | Google 聚合口径，覆盖 TipRanks/MarketBeat 类评级新闻 |
| 投行观点（高盛/摩根大通/摩根士丹利/UBS/BlackRock） | RSS | Google News site: 查询 ×5 | ✅ 各 15 | ✅ | 美国/欧洲 | 官网无公开 RSS（见排除表），改由 GN site: 查询覆盖其公开 Insights |
| 券商/投行研报**全文** | — | 付费墙 | 不抓取 | ❌ | 全球 | **只取公开元数据与摘要，不绕墙不订阅**（用户既定规则）；评级/目标价记为机构立场、预测注明机构/分析师/日期 |
| 13F/机构持仓明细 | API | SEC EDGAR 全文检索已部分条目化（Form 4） | ✅ 部分 | ✅ | 美国 | 13F 仍为 Muse 侧按季处理 |

### 观察池 / 预测日志 / 事件日历 / 市场趋势
| 板块 | 可用源 | 实测 | 纳入 | 备注 |
|---|---|---|---|---|
| 观察池触发 | SEC EDGAR 备案流、CoinGecko/DeFiLlama 异动、恐慌贪婪 | ✅ | ✅ | |
| 观察池名单（第三批修订） | 改为**动态热度池**（用户 2026-12-04 18:41 明确不强制监控具体公司）：东财人气榜 100 ✅、Stocktwits+ApeWisdom 50+ ✅、CoinGecko Trending 15 ✅、东财港股成交额榜正股 30 ✅ | ✅ | ✅ | data/hotpool.json，带现价/涨跌/热度指标，每轮更新 |
| 预测日志 | —（非外部数据源，由分析侧生成结算） | — | ❌ | Muse 侧 |
| 事件日历 | ForexFactory 本周日历 JSON（nfs.faireconomy.media/ff_calendar_thisweek.json）✅ 21 条未来事件；央行 feed 群；Nasdaq 财报日历 API（api.nasdaq.com/api/calendar/earnings）✅ 13 条（当日+次日，带 EPS 预期/分析师数） | ✅ | ✅ | 带影响等级/预期/前值 |
| 市场趋势 | Google Trends 六地区、热榜群、Stocktwits/ApeWisdom 情绪 | ✅ | ✅ | |

### 市场概览指数截面（第三批新增，collector/quotes.py → data/quotes.json）
本地全量实测（2026-12-04 18:47–19:05）：**25/25 指数全部取到真实数值**（每条带数据时点与来源）。
| 分组 | 指数 | 源 | 实测 |
|---|---|---|---|
| A股 | 上证/深证成指/创业板指/沪深300 | 新浪行情 hq.sinajs.cn（需 Referer） | ✅ 4/4 |
| 美股 | 道指/纳指/标普500 | 新浪 gb_ 系列；Yahoo chart 兜底 | ✅ 3/3 |
| 港台日韩 | 恒生/恒生科技 | 新浪 hk 系列 | ✅ 2/2 |
| 港台日韩 | 台湾加权/日经225/KOSPI | 新浪 znb_ 系列；Yahoo 兜底 | ✅ 3/3 |
| 港台日韩 | TOPIX | 无免费直供源 → Yahoo 1306.T（TOPIX ETF）代理 | ✅ 代理（数据内注明） |
| 欧洲 | 富时100/DAX/CAC40 | 新浪 znb_ 系列；Yahoo 兜底 | ✅ 3/3 |
| 欧洲 | 欧洲斯托克50/斯托克600 | Yahoo Finance chart API | ✅ 2/2 |
| 加密 | BTC/ETH | OKX 公开行情；CoinGecko simple/price 兜底 | ✅ 2/2 |
| 商品 | 金/WTI原油/银/铜/天然气 | 新浪全球期货 hf_（涨跌幅对昨结算）；Yahoo 期货兜底 | ✅ 5/5 |
| — | Stooq CSV | 本地返回 JavaScript 浏览器校验页，纯 HTTP 客户端不可用 | ❌ 未采用（见排除表） |
| — | 腾讯行情 qt.gtimg.cn | 本地两批请求均无响应 | ❌ 未采用（新浪覆盖同批标的） |

### 热点板块（第三批新增，collector/quotes.py → data/sectors.json，参考图口径）
| 市场 | 源 | 实测 | 备注 |
|---|---|---|---|
| A股 | 东财 clist 行业板块 m:90+t:2（涨30+跌10，带领涨股/成交额/主力净流入）+概念板块 t:3 | ✅ 取到（白酒Ⅲ +2.13% 居首样本） | push2 镜像群本地间歇断连：全量跑 5 次中 2 次全通，失败轮次如实标 ok:false；多镜像+重试已内置，GitHub 环境待落定 |
| 美股 | SPDR 板块 ETF ×11（新浪 gb_） | ✅ 11/11 | 科技 +1.84% 居首样本 |
| 加密货币 | CoinGecko /coins/categories 市值前 25 | ✅ 24–25 | 风口在市值前 10 分类中取涨幅第一（防小分类成分变动假涨幅） |
| 大宗商品 | 分品种期货涨跌（新浪 hf_） | ✅ 5/5 | 品种即板块 |
| 港股 | 无轻量公开行业板块源 → 恒生系列指数代理 | ⚠️ 仍未解决 | 第四批逐一实测东财港股板块 fs（m:116+t:7/8/11/12、m:90+t:4/5/6）均为空/无效清单；恒生/恒生科技/国企/红筹四指数代理，note 注明非行业板块 |
| 日本 | NEXT FUNDS TOPIX-17 行业ETF ×17（Yahoo chart，1617.T–1633.T） | ✅ 真源（ETF代理） | 第四批新增：代码与行业对应按 JPX 官方ETF清单；样本零售 +0.40% 居首；口径为行业ETF涨跌、非指数本体，note 注明 |
| 韩国 | Naver 업종 未打通 → KOSPI 代理 | ⚠️ 仍未解决 | 第四批实测：Naver 金融旧页面已重定向至客户端渲染的 stock.naver.com 新站，内部行业接口 13+ 个候选地址均 404、页面 JS 无接口路径；暂以 KOSPI 代理，source_status 标 ok:false |
| 欧洲 | iShares STOXX Europe 600 行业ETF ×19（Yahoo chart，Xetra .DE） | ✅ 真源（ETF代理） | 第四批新增：覆盖全部 supersector；样本食品饮料 +1.61% 居首；口径为行业ETF涨跌、非指数本体，note 注明 |

### TradingView 链接（第四批新增，三份行情文件通用）

每条目带 `tv_symbol` / `tv_url`（`https://www.tradingview.com/symbols/<EXCHANGE>-<SYMBOL>/`），空间点击直达 TV。
代码经 TradingView symbol search 接口逐个核对（本机出口需带 Origin 头），易混项另开 symbol 页实证
（TVC:DEU40、EURONEXT:PX1、FTSE:UKX、INDEX:TAIEX、COMEX:HG1!、HKEX:700 均打开为正确标的）；
`TVC:NATURALGAS` 实测 404 不存在，天然气用 `NYMEX:NG1!`。本地实测覆盖：指数 25/25；板块美股 11/11、
日本 17/17、欧洲 19/19、商品 5/5（东财 BK 板块与 CoinGecko 分类无 TV 对应代码，标 null；A股板块附
领涨股 `leader_tv_url`）；热度池 A股 100/100、港股 30/30（HKEX 去前导零）、美股 49/57（每只运行时经
TV 搜索核对主上市交易所，未核对者 tv_symbol=null + 图表页直填链接 + tv_note）、加密 11/15
（Binance USDT 对经 TV 搜索确认，长尾币无对者标 null）。加密指数链接用 Binance 口径（行情源 OKX/CoinGecko）。

## 二、全球热点与科技金融趋势空间

### 社会 / 国际 / 地区分类
| 地区 | 源 | 实测 | 纳入 | 备注 |
|---|---|---|---|---|
| 全球 | BBC World、Al Jazeera、UN News、BBC Tech/Business | ✅ | ✅ | |
| 中国 | 人民网 ✅25、IT之家、少数派、虎嗅 ⏳、维基中文热文 API ✅25 | ✅/⏳ | ✅ | 政府网/新华社 RSS 已停用或 404，见排除表 |
| 美国 | NPR ✅10、CNBC、Bloomberg、白宫 RSS ✅25 | ✅ | ✅ | |
| 港台日韩 | SCMP、HKFP、LTN、CNA×2、Nikkei、Japan Times、韩联社×3、NHK、Yahoo JP | ✅ | ✅ | 港/台/日/韩四地均有本地源 |
| 欧洲 | Guardian、DW、Politico EU、GOV.UK ✅20、Euronews/France24 ⏳ | ✅/⏳ | ✅ | |
| 其他 | Al Jazeera（中东）、UN News | ✅ | ✅ | 非洲/拉美本地源暂缺，靠国际通讯社覆盖，如实标注 |

### 政策与宏观
| 源 | 实测 | 纳入 | 备注 |
|---|---|---|---|
| 美联储/欧央行/英央行/日央行/白宫/GOV.UK | ✅ | ✅ | 见金融空间节 |
| BLS、FRED Blog | 本地被拦/超时 | ⏳ | 待 GitHub 验证 |
| 中国政府网/发改委/央行/证监会 | 此前实测无 RSS、无公开列表 JSON | ❌ | **缺口：Muse 侧抓取（官方层此前已验证网页可读）** |

### AI 与科技
| 源 | 实测 | 纳入 | 备注 |
|---|---|---|---|
| TechCrunch、The Verge、Ars、Wired、MIT TR、Product Hunt、Hacker News API | ✅ | ✅ | |
| arXiv cs.AI/cs.LG/cs.CL/q-fin | ✅ 各 15–20 | ✅ | 论文层 |
| Guardian Tech、BBC Tech、IT之家、少数派 | ✅ | ✅ | |
| 虎嗅 | 本地超时 | ⏳ | 待 GitHub 验证 |
| Google News AI科技（中文聚合） | ✅ 20 | ✅ | 第二批：Google 聚合口径补充 |

### 社区情绪 / 热榜趋势
| 源 | 类型 | 实测 | 纳入 | 地区 | 备注 |
|---|---|---|---|---|---|
| 百度热搜 | API top.baidu.com/api/board | ✅ 50 | ✅ | 中国 | 带名次 |
| 微博热搜 | API weibo.com/ajax/side/hotSearch | ✅ 50（间歇反爬，首测曾 403） | ✅ | 中国 | 带热度值；失败轮次会在 source_status 如实显示 |
| 今日头条热榜 | API toutiao.com/hot-event/hot-board/ | ✅ 50 | ✅ | 中国 | 带 HotValue |
| 知乎热榜 | API api.zhihu.com/topstory/hot-lists/total | ✅ 30 | ✅ | 中国 | 带「万热度」文本（此前登录墙结论已过时，公开 API 现可跑） |
| 百度贴吧热议 | API tieba.baidu.com/hottopic/browse/topicList | ✅ 30 | ✅ | 中国 | 带讨论数 |
| B站热门 | API api.bilibili.com/x/web-interface/popular（需 Referer） | ✅ 50 | ✅ | 中国 | 带播放量 |
| B站热搜 | API app.bilibili.com/x/v2/search/trending/ranking | ✅ 20（2026-12-05 本地实测） | 待 GitHub 环境验证 | 中国 | 搜索热词榜，与热门视频榜互补 |
| X趋势（Trends24 美国/日本/全球） | HTML 解析 trends24.in | ✅ 各 20（2026-12-05 本地实测） | 待 GitHub 环境验证 | 美国/港台日韩/全球 | 二手查看器口径，带推文量；X 原站云端 403 的趋势平替 |
| GitHub Trending 开源榜 | HTML 解析 github.com/trending?since=daily | ✅ 11（2026-12-05 本地实测，页面当日条数） | 待 GitHub 环境验证 | 全球 | 仓库名+简介+语言+今日新增 stars |
| Google Trends（US/JP/TW/HK/GB/DE） | RSS trends.google.com/trending/rss | ✅ 各 10 | ✅ | 分地区 | 带搜索量级 |
| Hacker News | API hacker-news.firebaseio.com | ✅ 30 | ✅ | 全球 | 带分数 |
| Stocktwits / ApeWisdom | API | ✅ 30/30 | ✅ | 美国 | 投资者情绪 |
| Bluesky Trending | API public.api.bsky.app/xrpc/...getTrendingTopics | ✅ 25 | ✅ | 全球 | 无需登录 |
| Mastodon Trending | API mastodon.social/api/v1/trends/tags | ✅ 20 | ✅ | 全球 | 带使用次数 |
| 维基百科中文热文 | API wikimedia.org/api/rest_v1/metrics/pageviews/top/zh.wikipedia | ✅ 25 | ✅ | 中国 | 昨日浏览量排行（已过滤功能页） |
| X（原站）/ Reddit 正文 | — | 云端 403 / 正文被拦 | ❌ | 全球 | **缺口：Muse 侧替代组合（TwStalker/ApeWisdom 等），不硬搬** |
| 抖音热搜 | 官方接口需签名；DailyHotApi 公共实例断连；RSSHub 无该路由（2026-12-05 复测） | ❌ | ❌ | 中国 | 暂无可用公开口径，待新路线 |
| 小红书热搜 / 微信热搜 | 官方均不公开热搜榜（仅付费数据商/不开放） | ❌ | ❌ | 中国 | 无免费公开口径，不接入 |
| 抖音热榜 | API 需签名参数 | 放弃 | ❌ | 中国 | **缺口：Muse 侧实时浏览器** |

### 文化娱乐 / 体育 / 科学（低热度高价值雷达）
| 板块 | 源 | 实测 | 纳入 | 备注 |
|---|---|---|---|---|
| 文化娱乐 | Variety ✅10、B站热门 ✅ | ✅ | ✅ | |
| 体育 | BBC Sport ✅25 | ✅ | ✅ | ESPN feed 返回空响应，见排除表 |
| 科学 | Nature ✅20、ScienceDaily ✅20、Phys.org ✅20、NASA ✅10 | ✅ | ✅ | WHO feed 内容陈旧混杂，见排除表 |
| 低热度雷达 | arXiv 群、EIA、央行演讲、DeFiLlama 异动 | ✅ | ✅ | |

### 未来观察清单（24h/3d/7d）
| 源 | 实测 | 纳入 | 备注 |
|---|---|---|---|
| ForexFactory 经济日历 | ✅ | ✅ | 未来一周事件带时间/影响 |
| 央行政策 feed 群（Fed/ECB/BoE/BoJ） | ✅ | ✅ | 决议与演讲预告在新闻稿内 |

## 三、已排除源（死链/停更/伪 feed，执行渠道维护规则）
| 源 | 地址 | 排除原因（2026-12-04 实测） |
|---|---|---|
| AP News RSS | feeds.apnews.com/rss/apf-topnews（连接被断）、apnews.com/rss（403） | 官方 RSS 不可用，与此前「AP RSS 被 Cloudflare 拦」结论一致；Muse 侧网页层 |
| Korea Herald RSS | koreaherald.com/rss/020000000000.xml | 返回 200 但 channel 内 **0 条目**（空 feed） |
| Korea Times RSS | koreatimes.co.kr/www/rss/news.xml 等 3 个路径 | 全部 404 |
| RTHK RSS | rthk.hk/rthk/news/rss/c_expressnews_elocal.xml | 返回 HTML 网站首页而非 XML，RSS 已下线 |
| Kitco RSS | kitco.com/news/rss/ | 返回 HTML 网页而非 feed |
| 36氪 feed | 36kr.com/feed | 返回 HTML 网页而非 XML，公开 feed 已下线 |
| UDN 联合新闻网 RSS | udn.com/rssfeed/news/2/6638 | 返回 200 但每条 item 的标题/链接**全为空**、日期为 1970，feed 已损坏 |
| ESPN RSS | espn.com/espn/rss/news | 返回空响应体 |
| WHO News RSS | who.int/rss-feeds/news-english.xml | 内容陈旧混杂（最新 2026-10、混有 2020 年条目），不可作时效源 |
| GitHub Trending 第三方 API | github-trending-api.now.sh / .vercel.app（451）、ghapi.huchen.dev（断连） | 第三方中转全部不可用；GitHub 无官方 Trending 接口，放弃并标注第三方口径风险 |
| GDELT Doc API | api.gdeltproject.org/api/v2/doc/doc | 本地 20s 超时且需预设检索式、不适合无差别条目化采集，放弃 |
| 抖音热榜 API | douyin.com/aweme/v1/web/hot/search/list/ | 需签名参数，裸调返回不稳定/非 JSON，放弃 |
| B站排行榜 API | api.bilibili.com/x/web-interface/ranking/v2 | 返回风控码 -352（需 wbi 签名）；B站热门已覆盖该板块 |
| 新华社 RSS | xinhuanet.com/rss/native.xml | 404，已下线 |
| 美国财政部 RSS | home.treasury.gov/news/press-releases/rss 等 | 404，未找到公开 feed |
| BIS RSS | bis.org/rss/speeches.xml | 404 |
| Reddit RSS | reddit.com/r/popular/top/.rss | 404（且正文此前实测被拦） |
| Focus Taiwan（CNA 英文） | focustaiwan.tw/rss | 404，英文站无公开 RSS；以 CNA 中文 feed 替代 |
| NHK World 英文 RSS | www3.nhk.or.jp/nhkworld/en/topstories/rss.xml | 404；以 NHK 日文 feed 替代 |
| RSSHub 公共实例 | rsshub.app（东财研报/财联社/华尔街见闻/雪球/知乎日报/36氪等 8 路由） | 本地全部 403 或断连，且此前有 X 路由 404 记录；第三方公共实例不稳定，不纳入（第二批实测） |
| 投行官网直供 feed | goldmansachs.com / morganstanley.com / jpmorgan.com / blackrock.com / schwab.com 的 /feed、/insights/feed 等；fidelity.com、ubs.com 同类路径 | 前者全 404 且官网页面无 RSS link 标签，后者 403/返回网页——官网无公开 RSS；改由 Google News site: 查询覆盖（第二批实测） |
| StockAnalysis RSS | stockanalysis.com/feed/ 与 /rss/ | 均 404，无公开 RSS/API（评级页维持 Muse 侧网页层） |
| 财联社电报（官方接口） | cls.cn/nodeapi/telegraphList、updateTelegraphList | 均 404，新版接口需签名参数（2026-12-05 实测），裸调不可用；已改走第三方 RSSHub 转换（见可用清单） |
| 东方财富快讯 | np-listapi.eastmoney.com getFastNewsList | 参数组合实测均返回 0 条（2026-12-05），不可用，排除（东财研报/公告接口不受影响） |
| 网易财经 RSS | money.163.com 的 /rss 路径 | 404，无公开 RSS（2026-12-05 实测），排除（第一财经/每日经济新闻已改走 RSSHub 转换） |
| LSE RNS 监管公告 | londonstockexchange.com/news/rss 等；investegate.co.uk/Rss.aspx | LSE 路径 404、未找到公开 feed；Investegate 返回 HTML 首页冒充 feed，排除 |
| 发现报告 fxbaogao | fxbaogao.com / api.fxbaogao.com 猜测接口 | 站点为 Next.js 应用、猜测接口 404，未找到公开列表接口；研报层由东财 API 覆盖 |
| 同花顺研报页 | data.10jqka.com.cn/financial/yypp/ | 404；慧博 hibor 为登录制——国内研报聚合以东财 API 为准 |
| Stooq CSV 行情 | stooq.com/q/l/ 与 /q/d/l/ | 返回 JavaScript 浏览器校验页（PoW challenge），纯标准库 HTTP 客户端不可用；行情改走新浪/Yahoo/OKX（第三批实测） |
| 腾讯行情 | qt.gtimg.cn/q= | 本地两批批量请求均返回空响应，未采用；同批标的由新浪行情覆盖（第三批实测） |

## 增补（2026-12-13）：AI 专门源 8 个

用户反馈 AI 新产品覆盖不足（科技板块 AI 条目以泛科技媒体与 Google News 聚合为主），新增以下源，全部归「科技」类，本地用 collect_feed 实测跑通，待 GitHub 环境轮次确认：

| 源 | 类型 | 地址 | 本地实测 | 地区 | 备注 |
|---|---|---|---|---|---|
| 量子位 | RSS | qbitai.com/feed | ✅ 10 条 | 中国 | AI 专门媒体 |
| 新智元 | RSS | aiera.com.cn/feed | ✅ 15 条 | 中国 | AI 专门媒体 |
| 雷锋网 | RSS | leiphone.com/feed | ✅ 20 条 | 中国 | AI/科技媒体 |
| OpenAI Blog | RSS | openai.com/blog/rss.xml | ✅ 15 条 | 美国 | 官方博客，新模型首发 |
| Hugging Face Blog | RSS | huggingface.co/blog/feed.xml | ✅ 15 条 | 美国 | 官方博客，模型/产品发布 |
| Google DeepMind Blog | RSS | deepmind.google/blog/rss.xml | ✅ 15 条（须 BROWSER_UA，普通 UA 返回非 XML） | 全球 | 官方博客 |
| The Decoder | RSS | the-decoder.com/feed/ | ✅ 10 条 | 欧洲 | AI 新闻站 |
| MarkTechPost | RSS | marktechpost.com/feed/ | ✅ 10 条 | 美国 | AI 发布资讯 |

已排除：机器之心 RSS（jiqizhixin.com/rss 返回空壳页、0 条）、AIbase（404）、智东西（500）、Anthropic News（无 RSS，404）、VentureBeat AI（429）。
