#!/usr/bin/env python3
"""Hotspot intel collector - deterministic RSS/Atom/API collector.

Stdlib only. Each source fails independently; failures are recorded in
source_status and never abort the run. Output: data/latest.json plus a
per-day archive data/YYYY-MM-DD.json (Beijing date).

Sources: official public RSS/Atom feeds and public JSON APIs only.
No credentials, no login. Batch 2 (2026-12-04) adds Google News RSS
(official Google aggregation queries, labelled as such), Eastmoney
research-report/announcement APIs, SSE/CNINFO/SZSE/HKEX announcement
endpoints, SEC EDGAR full-text search and the Nasdaq earnings calendar.
RSSHub public instance was tested and excluded (403/404, unreliable).
Research-report items carry institution/analyst/rating/target-price as
institution-stance facts (not verified facts); paywalled full texts are
never fetched, only public metadata. See SOURCE-MATRIX.md.
"""
import concurrent.futures
import gzip
import hashlib
import html
import json
import re
import sys
import time
import urllib.request
from datetime import datetime, timezone, timedelta
from email.utils import parsedate_to_datetime
from pathlib import Path
from urllib.parse import urlsplit, urlunsplit, parse_qsl, urlencode, quote

ROOT = Path(__file__).resolve().parent.parent
DATA_DIR = ROOT / "data"
UA = "hotspot-intel-collector/0.2 (public collector)"
BROWSER_UA = "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/126 Safari/537.36"
# SEC EDGAR fair-access policy requires a declared UA with a contact.
SEC_UA = "hotspot-intel-collector/0.2 admin@example.com"
TIMEOUT = 25

# key, name, url, kind, region, category, ua, limit
SOURCES = [
    # ---- existing verified (2026-12-04 first run: 15/15 on GitHub) ----
    ("coindesk", "CoinDesk", "https://www.coindesk.com/arc/outboundfeeds/rss/", "rss", "美国", "加密货币", UA, 25),
    ("marketwatch", "MarketWatch", "https://feeds.content.dowjones.io/public/rss/mw_topstories", "rss", "美国", "金融市场", UA, 10),
    ("bbc", "BBC News", "https://feeds.bbci.co.uk/news/world/rss.xml", "rss", "全球", "国际新闻", UA, 25),
    ("sec_edgar", "SEC EDGAR", "https://www.sec.gov/cgi-bin/browse-edgar?action=getcurrent&type=&company=&dateb=&owner=include&count=40&output=atom", "atom", "美国", "公司公告", SEC_UA, 25),
    ("cointelegraph", "Cointelegraph", "https://cointelegraph.com/rss", "rss", "全球", "加密货币", UA, 25),
    ("dw", "Deutsche Welle", "https://rss.dw.com/rdf/rss-en-all", "rss", "欧洲", "国际新闻", UA, 25),
    ("guardian", "The Guardian", "https://www.theguardian.com/world/rss", "rss", "欧洲", "国际新闻", UA, 25),
    ("aljazeera", "Al Jazeera", "https://www.aljazeera.com/xml/rss/all.xml", "rss", "全球", "国际新闻", UA, 25),
    ("techcrunch", "TechCrunch", "https://techcrunch.com/feed/", "rss", "美国", "科技", UA, 20),
    ("theverge", "The Verge", "https://www.theverge.com/rss/index.xml", "atom", "美国", "科技", UA, 10),
    ("ars", "Ars Technica", "https://feeds.arstechnica.com/arstechnica/index", "rss", "美国", "科技", UA, 20),
    ("arxiv", "arXiv cs.AI", "https://rss.arxiv.org/rss/cs.AI", "rss", "全球", "科技/论文", UA, 20),
    ("yonhap", "Yonhap News (EN)", "https://en.yna.co.kr/RSS/news.xml", "rss", "港台日韩", "国际新闻", UA, 25),
    ("nhk", "NHK (JP)", "https://www3.nhk.or.jp/rss/news/cat0.xml", "rss", "港台日韩", "国际新闻", UA, 10),
    # ---- news / international (verified locally 2026-12-04) ----
    ("npr", "NPR", "https://feeds.npr.org/1001/rss.xml", "rss", "美国", "国际新闻", UA, 10),
    ("cnbc", "CNBC Top News", "https://search.cnbc.com/rs/search/combinedcms/view.xml?partnerId=wrss01&id=100003114", "rss", "美国", "金融市场", UA, 25),
    ("bloomberg", "Bloomberg Markets", "https://feeds.bloomberg.com/markets/news.rss", "rss", "美国", "金融市场", UA, 20),
    ("nikkei", "Nikkei Asia", "https://asia.nikkei.com/rss/feed/nar", "rss", "港台日韩", "金融市场", UA, 25),
    ("scmp", "South China Morning Post", "https://www.scmp.com/rss/91/feed", "rss", "港台日韩", "国际新闻", UA, 25),
    ("japantimes", "The Japan Times", "https://www.japantimes.co.jp/feed/", "rss", "港台日韩", "国际新闻", UA, 25),
    ("hkfp", "Hong Kong Free Press", "https://hongkongfp.com/feed/", "rss", "港台日韩", "国际新闻", UA, 25),
    ("politico_eu", "Politico Europe", "https://www.politico.eu/feed/", "rss", "欧洲", "国际新闻", UA, 10),
    ("guardian_business", "The Guardian Business", "https://www.theguardian.com/business/rss", "rss", "欧洲", "金融市场", UA, 20),
    ("guardian_tech", "The Guardian Technology", "https://www.theguardian.com/technology/rss", "rss", "欧洲", "科技", UA, 20),
    ("bbc_tech", "BBC Technology", "https://feeds.bbci.co.uk/news/technology/rss.xml", "rss", "全球", "科技", UA, 20),
    ("bbc_business", "BBC Business", "https://feeds.bbci.co.uk/news/business/rss.xml", "rss", "全球", "金融市场", UA, 25),
    ("dw_business", "DW Business", "https://rss.dw.com/rdf/rss-en-bus", "rss", "欧洲", "金融市场", UA, 20),
    ("dw_europe", "DW Europe", "https://rss.dw.com/rdf/rss-en-eu", "rss", "欧洲", "国际新闻", UA, 20),
    ("un_news", "UN News", "https://news.un.org/feed/subscribe/en/news/all/rss.xml", "rss", "全球", "国际新闻", UA, 25),
    ("people_cn", "人民网", "http://www.people.com.cn/rss/politics.xml", "rss", "中国", "社会", UA, 25),
    # ---- pending GitHub-env verification (official feed, blocked/timing out from local egress) ----
    ("euronews", "Euronews", "https://www.euronews.com/rss", "rss", "欧洲", "国际新闻", UA, 20),
    ("france24", "France 24", "https://www.france24.com/en/rss", "rss", "欧洲", "国际新闻", UA, 20),
    ("bls", "US BLS", "https://www.bls.gov/feed/bls_latest.rss", "rss", "美国", "政策宏观", UA, 15),
    ("fred_blog", "FRED Blog", "https://fredblog.stlouisfed.org/feed/", "rss", "美国", "政策宏观", UA, 10),
    ("huxiu", "虎嗅", "https://www.huxiu.com/rss/0.xml", "rss", "中国", "科技", UA, 20),
    # ---- tech / science ----
    ("wired", "Wired", "https://www.wired.com/feed/rss", "rss", "美国", "科技", UA, 25),
    ("mit_tr", "MIT Technology Review", "https://www.technologyreview.com/feed/", "rss", "美国", "科技", UA, 10),
    ("nature", "Nature", "https://www.nature.com/nature.rss", "rss", "全球", "科学", UA, 20),
    ("sciencedaily", "ScienceDaily", "https://www.sciencedaily.com/rss/all.xml", "rss", "全球", "科学", UA, 20),
    ("physorg", "Phys.org", "https://phys.org/rss-feed/", "rss", "全球", "科学", UA, 20),
    ("nasa", "NASA", "https://www.nasa.gov/feed/", "rss", "美国", "科学", UA, 10),
    ("arxiv_lg", "arXiv cs.LG", "https://rss.arxiv.org/rss/cs.LG", "rss", "全球", "科技/论文", UA, 15),
    ("arxiv_cl", "arXiv cs.CL", "https://rss.arxiv.org/rss/cs.CL", "rss", "全球", "科技/论文", UA, 15),
    ("arxiv_qfin", "arXiv q-fin", "https://rss.arxiv.org/rss/q-fin", "rss", "全球", "金融市场", UA, 15),
    ("producthunt", "Product Hunt", "https://www.producthunt.com/feed", "rss", "美国", "科技", UA, 20),
    ("ithome", "IT之家", "https://www.ithome.com/rss/", "rss", "中国", "科技", UA, 25),
    ("sspai", "少数派", "https://sspai.com/feed", "rss", "中国", "科技", UA, 10),
    # ---- AI dedicated (2026-12-13 user asked for more AI product coverage;
    # feeds verified locally with collect_feed; DeepMind needs BROWSER_UA,
    # plain UA gets a non-XML response; 机器之心 RSS is an empty shell, excluded) ----
    ("qbitai", "量子位", "https://www.qbitai.com/feed", "rss", "中国", "科技", BROWSER_UA, 20),
    ("aiera", "新智元", "https://www.aiera.com.cn/feed", "rss", "中国", "科技", BROWSER_UA, 20),
    ("leiphone", "雷锋网", "https://www.leiphone.com/feed", "rss", "中国", "科技", BROWSER_UA, 20),
    ("openai_blog", "OpenAI Blog", "https://openai.com/blog/rss.xml", "rss", "美国", "科技", BROWSER_UA, 15),
    ("hf_blog", "Hugging Face Blog", "https://huggingface.co/blog/feed.xml", "rss", "美国", "科技", BROWSER_UA, 15),
    ("deepmind_blog", "Google DeepMind Blog", "https://deepmind.google/blog/rss.xml", "rss", "全球", "科技", BROWSER_UA, 15),
    ("the_decoder", "The Decoder", "https://the-decoder.com/feed/", "rss", "欧洲", "科技", UA, 15),
    ("marktechpost", "MarkTechPost", "https://www.marktechpost.com/feed/", "rss", "美国", "科技", UA, 15),
    # ---- finance / crypto / policy ----
    ("decrypt", "Decrypt", "https://decrypt.co/feed", "rss", "全球", "加密货币", UA, 25),
    ("theblock", "The Block", "https://www.theblock.co/rss.xml", "rss", "全球", "加密货币", UA, 20),
    ("bitcoin_magazine", "Bitcoin Magazine", "https://bitcoinmagazine.com/feed", "rss", "美国", "加密货币", UA, 10),
    ("fed_press", "Federal Reserve Press", "https://www.federalreserve.gov/feeds/press_all.xml", "rss", "美国", "政策宏观", UA, 20),
    ("fed_speeches", "Federal Reserve Speeches", "https://www.federalreserve.gov/feeds/speeches.xml", "rss", "美国", "政策宏观", UA, 15),
    ("ecb_press", "ECB Press", "https://www.ecb.europa.eu/rss/press.xml", "rss", "欧洲", "政策宏观", UA, 15),
    ("boe", "Bank of England", "https://www.bankofengland.co.uk/rss/news", "rss", "欧洲", "政策宏观", UA, 20),
    ("boj", "Bank of Japan", "https://www.boj.or.jp/rss/whatsnew.xml", "rss", "港台日韩", "政策宏观", UA, 20),
    ("whitehouse", "The White House", "https://www.whitehouse.gov/news/feed/", "rss", "美国", "政策宏观", UA, 25),
    ("gov_uk", "GOV.UK News", "https://www.gov.uk/search/news-and-communications.atom", "atom", "欧洲", "政策宏观", UA, 20),
    ("investing_news", "Investing.com News", "https://www.investing.com/rss/news.rss", "rss", "全球", "金融市场", UA, 10),
    # ---- HK/TW/JP/KR ----
    ("yahoo_jp", "Yahoo! Japan Topics", "https://news.yahoo.co.jp/rss/topics/top-picks.xml", "rss", "港台日韩", "社会", UA, 10),
    ("yonhap_kr", "Yonhap News (KR)", "https://www.yna.co.kr/rss/news.xml", "rss", "港台日韩", "国际新闻", UA, 25),
    ("yonhap_cn", "Yonhap News (CN)", "https://cn.yna.co.kr/RSS/news.xml", "rss", "港台日韩", "国际新闻", UA, 25),
    ("ltn", "自由时报 LTN", "https://news.ltn.com.tw/rss/all.xml", "rss", "港台日韩", "社会", UA, 25),
    ("cna_finance", "中央社 CNA 产经", "https://feeds.feedburner.com/rsscna/finance", "rss", "港台日韩", "金融市场", UA, 20),
    ("cna_politics", "中央社 CNA 政治", "https://rss.cna.com.tw/rsscna/rss/politics.xml", "rss", "港台日韩", "政策宏观", UA, 20),
    # ---- culture / sports / commodities ----
    ("variety", "Variety", "https://variety.com/feed/", "rss", "美国", "文化娱乐", UA, 10),
    ("bbc_sport", "BBC Sport", "https://feeds.bbci.co.uk/sport/rss.xml", "rss", "全球", "体育", UA, 25),
    ("oilprice", "OilPrice", "https://oilprice.com/rss/main", "rss", "全球", "大宗商品", UA, 15),
    ("mining_com", "Mining.com", "https://www.mining.com/feed/", "rss", "全球", "大宗商品", BROWSER_UA, 25),
    ("eia", "US EIA Today in Energy", "https://www.eia.gov/rss/todayinenergy.xml", "rss", "美国", "大宗商品", UA, 15),
    # ---- batch 2: Google News RSS (official Google aggregation, NOT original-site feeds) ----
    ("gn_ashares", "Google News A股", "https://news.google.com/rss/search?q=" + quote("A股") + "&hl=zh-CN&gl=CN&ceid=CN:zh-Hans", "rss", "中国", "金融市场", BROWSER_UA, 20),
    ("cls_telegraph", "财联社电报", "https://rsshub.liumingye.cn/cls/telegraph", "rss", "中国", "金融市场", BROWSER_UA, 20),
    ("yicai_latest", "第一财经", "https://rsshub.liumingye.cn/yicai/latest", "rss", "中国", "金融市场", BROWSER_UA, 30),
    ("nbd_daily", "每日经济新闻", "https://rsshub.liumingye.cn/nbd/daily", "rss", "中国", "金融市场", BROWSER_UA, 20),
    ("gn_hkshares", "Google News 港股", "https://news.google.com/rss/search?q=" + quote("港股 恒生") + "&hl=zh-CN&gl=HK&ceid=HK:zh-Hant", "rss", "港台日韩", "金融市场", BROWSER_UA, 20),
    ("gn_usshares", "Google News 美股", "https://news.google.com/rss/search?q=" + quote("美股 纳斯达克") + "&hl=zh-CN&gl=CN&ceid=CN:zh-Hans", "rss", "美国", "金融市场", BROWSER_UA, 20),
    ("gn_commodities", "Google News 黄金原油", "https://news.google.com/rss/search?q=" + quote("黄金 原油 价格") + "&hl=zh-CN&gl=CN&ceid=CN:zh-Hans", "rss", "全球", "大宗商品", BROWSER_UA, 20),
    ("gn_ai", "Google News AI科技", "https://news.google.com/rss/search?q=" + quote("人工智能 AI 科技") + "&hl=zh-CN&gl=CN&ceid=CN:zh-Hans", "rss", "中国", "科技", BROWSER_UA, 20),
    ("gn_research_cn", "Google News 券商研报", "https://news.google.com/rss/search?q=" + quote("券商 研报 评级 目标价") + "&hl=zh-CN&gl=CN&ceid=CN:zh-Hans", "rss", "中国", "研报", BROWSER_UA, 20),
    ("gn_goldman", "Google News 高盛Insights", "https://news.google.com/rss/search?q=" + quote("site:goldmansachs.com") + "&hl=en-US&gl=US&ceid=US:en", "rss", "美国", "研报", BROWSER_UA, 15),
    ("gn_jpmorgan", "Google News 摩根大通", "https://news.google.com/rss/search?q=" + quote("site:jpmorgan.com") + "&hl=en-US&gl=US&ceid=US:en", "rss", "美国", "研报", BROWSER_UA, 15),
    ("gn_morganstanley", "Google News 摩根士丹利", "https://news.google.com/rss/search?q=" + quote("site:morganstanley.com") + "&hl=en-US&gl=US&ceid=US:en", "rss", "美国", "研报", BROWSER_UA, 15),
    ("gn_ubs", "Google News UBS", "https://news.google.com/rss/search?q=" + quote("site:ubs.com insights") + "&hl=en-US&gl=US&ceid=US:en", "rss", "欧洲", "研报", BROWSER_UA, 15),
    ("gn_blackrock", "Google News BlackRock", "https://news.google.com/rss/search?q=" + quote("site:blackrock.com insights") + "&hl=en-US&gl=US&ceid=US:en", "rss", "美国", "研报", BROWSER_UA, 15),
    ("gn_ratings_en", "Google News Analyst Ratings", "https://news.google.com/rss/search?q=" + quote("analyst rating price target upgrade downgrade") + "&hl=en-US&gl=US&ceid=US:en", "rss", "美国", "研报", BROWSER_UA, 20),
    ("gn_earnings_en", "Google News Earnings", "https://news.google.com/rss/search?q=" + quote("earnings results stock") + "&hl=en-US&gl=US&ceid=US:en", "rss", "美国", "金融市场", BROWSER_UA, 20),
    ("marketbeat", "MarketBeat", "https://www.marketbeat.com/feed/", "rss", "美国", "金融市场", BROWSER_UA, 20),
]

NS = {
    "atom": "http://www.w3.org/2005/Atom",
    "dc": "http://purl.org/dc/elements/1.1/",
    "content": "http://purl.org/rss/1.0/modules/content/",
    "rdf": "http://www.w3.org/1999/02/22-rdf-syntax-ns#",
    "rss1": "http://purl.org/rss/1.0/",
}


def fetch(url, ua, headers=None, timeout=TIMEOUT):
    h = {"User-Agent": ua, "Accept": "application/rss+xml, application/atom+xml, application/json, application/xml, */*"}
    if headers:
        h.update(headers)
    req = urllib.request.Request(url, headers=h)
    with urllib.request.urlopen(req, timeout=timeout) as r:
        raw = r.read()
        # Some feeds (e.g. Google DeepMind Blog, verified 2026-12-13)
        # intermittently return a gzip body even without Accept-Encoding;
        # urllib does not decompress, so handle it explicitly.
        if "gzip" in (r.headers.get("Content-Encoding") or "") or raw[:2] == b"\x1f\x8b":
            raw = gzip.decompress(raw)
        return raw


def fetch_json(url, ua=UA, headers=None, timeout=TIMEOUT):
    return json.loads(fetch(url, ua, headers=headers, timeout=timeout).decode("utf-8", "replace"))


def fetch_post(url, data, ua=BROWSER_UA, headers=None, timeout=TIMEOUT):
    h = {"User-Agent": ua}
    if headers:
        h.update(headers)
    req = urllib.request.Request(url, data=data, headers=h, method="POST")
    with urllib.request.urlopen(req, timeout=timeout) as r:
        return r.read()


def fetch_json_post(url, data, ua=BROWSER_UA, headers=None, timeout=TIMEOUT):
    return json.loads(fetch_post(url, data, ua, headers=headers, timeout=timeout).decode("utf-8", "replace"))


def clean(text):
    if not text:
        return ""
    text = html.unescape(re.sub(r"<[^>]+>", " ", str(text)))
    return re.sub(r"\s+", " ", text).strip()


def parse_date(s):
    if not s:
        return ""
    s = str(s).strip()
    try:
        dt = parsedate_to_datetime(s)
        if dt is not None:
            if dt.tzinfo is None:
                dt = dt.replace(tzinfo=timezone.utc)
            return dt.astimezone(timezone.utc).isoformat()
    except Exception:
        pass
    try:
        dt = datetime.fromisoformat(s.replace("Z", "+00:00"))
        if dt.tzinfo is None:
            dt = dt.replace(tzinfo=timezone.utc)
        return dt.astimezone(timezone.utc).isoformat()
    except Exception:
        return ""


def ts_to_iso(ts):
    try:
        return datetime.fromtimestamp(float(ts), tz=timezone.utc).isoformat()
    except Exception:
        return ""


def child_text(el, names):
    for name in names:
        if ":" in name:
            p, local = name.split(":", 1)
            found = el.find(f"{{{NS[p]}}}{local}")
        else:
            found = el.find(name)
        if found is not None and found.text:
            return found.text.strip()
    return ""


def atom_link(el):
    for link in el.findall(f"{{{NS['atom']}}}link"):
        if link.get("rel") in (None, "alternate"):
            return link.get("href", "")
    return ""


import xml.etree.ElementTree as ET


def parse_feed(raw):
    root = ET.fromstring(raw)
    items = []
    entries = root.findall(f".//{{{NS['atom']}}}entry")
    for e in entries:
        items.append({
            "title": clean(child_text(e, ["atom:title"])),
            "link": atom_link(e),
            "summary": clean(child_text(e, ["atom:summary", "atom:content"])),
            "published": parse_date(child_text(e, ["atom:published", "atom:updated"])),
        })
    if items:
        return items
    for e in root.iter():
        if e.tag.endswith("}item") or e.tag == "item":
            items.append({
                "title": clean(child_text(e, ["title", "rss1:title"])),
                "link": child_text(e, ["link", "rss1:link"]),
                "summary": clean(child_text(e, ["description", "rss1:description"])),
                "published": parse_date(child_text(e, ["pubDate", "dc:date"])),
            })
    return items


def status(key, name, t0, out, err=""):
    return key, {"name": name, "ok": not err, "count": len(out), "error": err, "seconds": round(time.time() - t0, 2)}, out


def collect_feed(src):
    key, name, url, kind, region, category, ua, limit = src
    t0 = time.time()
    try:
        raw = fetch(url, ua)
        parsed = parse_feed(raw)[:limit]
        out = []
        for it in parsed:
            if not it["title"] or not it["link"]:
                continue
            it.update({"source": name, "source_key": key, "region": region, "category": category})
            out.append(it)
        return status(key, name, t0, out)
    except Exception as e:
        return status(key, name, t0, [], f"{type(e).__name__}: {e}"[:300])


# ---------------- custom API collectors ----------------

def mk(key, name, region, category, title, link, summary="", published="", rank=None, heat=None, subtype=None):
    it = {"title": clean(title), "link": link, "summary": clean(summary)[:500],
          "published": published, "source": name, "source_key": key,
          "region": region, "category": category}
    if rank is not None:
        it["rank"] = rank
    if heat is not None:
        it["heat"] = heat
    if subtype is not None:
        it["subtype"] = subtype
    return it


def collect_hn():
    key, name, t0 = "hackernews", "Hacker News", time.time()
    try:
        ids = fetch_json("https://hacker-news.firebaseio.com/v0/topstories.json")[:30]

        def get_item(i):
            try:
                d = fetch_json(f"https://hacker-news.firebaseio.com/v0/item/{i}.json")
                if not d or d.get("type") != "story":
                    return None
                return mk(key, name, "全球", "科技/社区", d.get("title", ""),
                          d.get("url") or f"https://news.ycombinator.com/item?id={i}",
                          d.get("text", ""), ts_to_iso(d.get("time")), heat=d.get("score"))
            except Exception:
                return None

        with concurrent.futures.ThreadPoolExecutor(max_workers=10) as ex:
            out = [x for x in ex.map(get_item, ids) if x and x["title"]]
        return status(key, name, t0, out)
    except Exception as e:
        return status(key, name, t0, [], f"{type(e).__name__}: {e}"[:300])


def collect_baidu():
    key, name, t0 = "baidu_hot", "百度热搜", time.time()
    try:
        d = fetch_json("https://top.baidu.com/api/board?platform=wise&tab=realtime", BROWSER_UA)
        entries = []

        def find_words(o):
            if isinstance(o, dict):
                if o.get("word"):
                    entries.append(o)
                for v in o.values():
                    find_words(v)
            elif isinstance(o, list):
                for v in o:
                    find_words(v)

        find_words(d.get("data", {}).get("cards", []))
        out = []
        for i, e in enumerate(entries[:50]):
            out.append(mk(key, name, "中国", "热榜", e.get("word", ""), e.get("url", ""),
                          e.get("desc", ""), "", rank=e.get("index") or i + 1, heat=e.get("hotScore")))
        return status(key, name, t0, out)
    except Exception as e:
        return status(key, name, t0, [], f"{type(e).__name__}: {e}"[:300])


def collect_weibo():
    # Official public ajax endpoint; often anti-bot (403) depending on egress IP.
    key, name, t0 = "weibo_hot", "微博热搜", time.time()
    try:
        d = fetch_json("https://weibo.com/ajax/side/hotSearch", BROWSER_UA,
                       headers={"Referer": "https://weibo.com/"})
        realtime = d.get("data", {}).get("realtime", [])
        out = []
        for i, e in enumerate(realtime[:50]):
            word = e.get("word", "")
            if not word:
                continue
            out.append(mk(key, name, "中国", "热榜", word, "https://weibo.com/hot/search",
                          e.get("note", ""), "", rank=i + 1, heat=e.get("num")))
        return status(key, name, t0, out)
    except Exception as e:
        return status(key, name, t0, [], f"{type(e).__name__}: {e}"[:300])


def collect_tieba():
    key, name, t0 = "tieba_hot", "百度贴吧热议", time.time()
    try:
        d = fetch_json("https://tieba.baidu.com/hottopic/browse/topicList", BROWSER_UA)

        def find_topics(o):
            if isinstance(o, list) and o and isinstance(o[0], dict) and "topic_name" in o[0]:
                return o
            if isinstance(o, dict):
                for v in o.values():
                    r = find_topics(v)
                    if r is not None:
                        return r
            if isinstance(o, list):
                for v in o:
                    r = find_topics(v)
                    if r is not None:
                        return r
            return None

        topics = find_topics(d) or []
        out = []
        for i, e in enumerate(topics[:50]):
            out.append(mk(key, name, "中国", "热榜", e.get("topic_name", ""),
                          "https://tieba.baidu.com/hottopic/browse/topicList",
                          e.get("topic_desc", "") or e.get("abstract", ""),
                          ts_to_iso(e.get("create_time")), rank=e.get("idx_num") or i + 1,
                          heat=e.get("discuss_num")))
        return status(key, name, t0, out)
    except Exception as e:
        return status(key, name, t0, [], f"{type(e).__name__}: {e}"[:300])


def collect_toutiao():
    key, name, t0 = "toutiao_hot", "今日头条热榜", time.time()
    try:
        d = fetch_json("https://www.toutiao.com/hot-event/hot-board/?origin=toutiao_pc", BROWSER_UA)
        out = []
        for i, e in enumerate(d.get("data", [])[:50]):
            out.append(mk(key, name, "中国", "热榜", e.get("Title", ""), e.get("Url", ""),
                          "", "", rank=i + 1, heat=e.get("HotValue")))
        return status(key, name, t0, out)
    except Exception as e:
        return status(key, name, t0, [], f"{type(e).__name__}: {e}"[:300])


def collect_zhihu():
    key, name, t0 = "zhihu_hot", "知乎热榜", time.time()
    try:
        d = fetch_json("https://api.zhihu.com/topstory/hot-lists/total?limit=50", BROWSER_UA)
        out = []
        for i, e in enumerate(d.get("data", [])[:50]):
            t = e.get("target", {})
            url = (t.get("url", "") or "").replace("api.zhihu.com/questions/", "www.zhihu.com/question/")
            out.append(mk(key, name, "中国", "热榜", t.get("title", ""), url,
                          e.get("detail_text", ""), ts_to_iso(t.get("created")),
                          rank=i + 1, heat=e.get("detail_text", "")))
        return status(key, name, t0, out)
    except Exception as e:
        return status(key, name, t0, [], f"{type(e).__name__}: {e}"[:300])


def collect_bilibili(kind):
    key = f"bilibili_{kind}"
    name = "B站热门" if kind == "popular" else "B站排行榜"
    t0 = time.time()
    url = ("https://api.bilibili.com/x/web-interface/popular?ps=50&pn=1" if kind == "popular"
           else "https://api.bilibili.com/x/web-interface/ranking/v2?rid=0&type=all")
    try:
        d = fetch_json(url, BROWSER_UA, headers={"Referer": "https://www.bilibili.com/"})
        if d.get("code") != 0:
            raise ValueError(f"bilibili code={d.get('code')} {d.get('message', '')}")
        out = []
        for i, e in enumerate(d.get("data", {}).get("list", [])[:50]):
            stat = e.get("stat", {}) or {}
            out.append(mk(key, name, "中国", "热榜", e.get("title", ""),
                          f"https://www.bilibili.com/video/{e.get('bvid', '')}",
                          e.get("desc", ""), ts_to_iso(e.get("pubdate")),
                          rank=i + 1, heat=stat.get("view")))
        return status(key, name, t0, out)
    except Exception as e:
        return status(key, name, t0, [], f"{type(e).__name__}: {e}"[:300])


GT_GEOS = [("US", "美国"), ("JP", "港台日韩"), ("TW", "港台日韩"), ("HK", "港台日韩"), ("GB", "欧洲"), ("DE", "欧洲")]


def collect_gtrends(geo, region):
    key, name, t0 = f"gtrends_{geo.lower()}", f"Google Trends {geo}", time.time()
    try:
        raw = fetch(f"https://trends.google.com/trending/rss?geo={geo}", BROWSER_UA)
        root = ET.fromstring(raw)
        out = []
        for i, e in enumerate(root.iter()):
            pass
        items = [e for e in root.iter() if e.tag.endswith("}item") or e.tag == "item"]
        for i, e in enumerate(items[:10]):
            traffic = ""
            for ch in e:
                if ch.tag.endswith("approx_traffic"):
                    traffic = ch.text or ""
            out.append(mk(key, name, region, "热榜", child_text(e, ["title"]),
                          child_text(e, ["link"]),
                          f"近24h搜索量 {traffic}" if traffic else "",
                          parse_date(child_text(e, ["pubDate"])), rank=i + 1, heat=traffic))
        return status(key, name, t0, out)
    except Exception as e:
        return status(key, name, t0, [], f"{type(e).__name__}: {e}"[:300])


def collect_stocktwits():
    key, name, t0 = "stocktwits_trending", "Stocktwits Trending", time.time()
    try:
        d = fetch_json("https://api.stocktwits.com/api/2/trending/symbols.json", BROWSER_UA)
        out = []
        for i, s in enumerate(d.get("symbols", [])[:30]):
            sym = s.get("symbol_display") or s.get("symbol", "")
            out.append(mk(key, name, "美国", "社区情绪", f"{sym} {s.get('title', '')}",
                          f"https://stocktwits.com/symbol/{sym}", "",
                          "", rank=i + 1, heat=s.get("watchlist_count")))
        return status(key, name, t0, out)
    except Exception as e:
        return status(key, name, t0, [], f"{type(e).__name__}: {e}"[:300])


def collect_apewisdom():
    key, name, t0 = "apewisdom", "ApeWisdom (Reddit提及)", time.time()
    try:
        d = fetch_json("https://apewisdom.io/api/v1.0/filter/all-stocks/page/1", BROWSER_UA)
        out = []
        for e in d.get("results", [])[:30]:
            out.append(mk(key, name, "美国", "社区情绪",
                          f"{e.get('ticker', '')} {e.get('name', '')}",
                          "https://apewisdom.io/",
                          f"Reddit 24h提及 {e.get('mentions')} 次，上次排名 {e.get('rank_24h_ago')}，赞 {e.get('upvotes')}",
                          "", rank=e.get("rank"), heat=e.get("mentions")))
        return status(key, name, t0, out)
    except Exception as e:
        return status(key, name, t0, [], f"{type(e).__name__}: {e}"[:300])


def collect_coingecko():
    key, name, t0 = "coingecko_trending", "CoinGecko Trending", time.time()
    try:
        d = fetch_json("https://api.coingecko.com/api/v3/search/trending", BROWSER_UA)
        out = []
        for i, c in enumerate(d.get("coins", [])[:15]):
            it = c.get("item", {})
            chg = ""
            try:
                chg = f"24h {it['data']['price_change_percentage_24h']['usd']:+.1f}%"
            except Exception:
                pass
            out.append(mk(key, name, "全球", "加密货币",
                          f"{it.get('name', '')} ({it.get('symbol', '')})",
                          f"https://www.coingecko.com/en/coins/{it.get('id', '')}",
                          f"市值排名 {it.get('market_cap_rank')}，{chg}",
                          "", rank=i + 1, heat=it.get("score")))
        return status(key, name, t0, out)
    except Exception as e:
        return status(key, name, t0, [], f"{type(e).__name__}: {e}"[:300])


def collect_defillama():
    key, name, t0 = "defillama", "DeFiLlama", time.time()
    try:
        d = fetch_json("https://api.llama.fi/protocols", BROWSER_UA)
        top = sorted([p for p in d if p.get("tvl")], key=lambda p: p["tvl"], reverse=True)[:300]
        top.sort(key=lambda p: abs(p.get("change_1d") or 0), reverse=True)
        out = []
        for p in top[:30]:
            out.append(mk(key, name, "全球", "加密货币",
                          f"{p.get('name', '')} ({p.get('symbol', '')})",
                          f"https://defillama.com/protocol/{p.get('slug', '')}",
                          f"链上 TVL ${p['tvl']:,.0f}，24h 变化 {(p.get('change_1d') or 0):+.2f}%，链 {p.get('chain', '')}",
                          "", heat=round(p.get("change_1d") or 0, 2)))
        return status(key, name, t0, out)
    except Exception as e:
        return status(key, name, t0, [], f"{type(e).__name__}: {e}"[:300])


def collect_ff_calendar():
    key, name, t0 = "ff_calendar", "ForexFactory 经济日历", time.time()
    try:
        d = fetch_json("https://nfs.faireconomy.media/ff_calendar_thisweek.json", BROWSER_UA)
        now = datetime.now(timezone.utc) - timedelta(days=1)
        evs = []
        for e in d:
            dt = parse_date(e.get("date", ""))
            if dt and datetime.fromisoformat(dt) >= now:
                evs.append((dt, e))
        evs.sort(key=lambda x: x[0])
        out = []
        for dt, e in evs[:40]:
            parts = [f"影响 {e.get('impact', '')}"]
            if e.get("forecast"):
                parts.append(f"预期 {e['forecast']}")
            if e.get("previous"):
                parts.append(f"前值 {e['previous']}")
            out.append(mk(key, name, "全球", "事件日历",
                          f"{e.get('country', '')} {e.get('title', '')}",
                          "https://www.forexfactory.com/calendar", "，".join(parts), dt))
        return status(key, name, t0, out)
    except Exception as e:
        return status(key, name, t0, [], f"{type(e).__name__}: {e}"[:300])


def collect_fng():
    key, name, t0 = "fear_greed", "加密恐慌贪婪指数", time.time()
    try:
        d = fetch_json("https://api.alternative.me/fng/?limit=1", BROWSER_UA)
        e = d["data"][0]
        out = [mk(key, name, "全球", "加密货币",
                  f"恐慌贪婪指数 {e.get('value')}（{e.get('value_classification')}）",
                  "https://alternative.me/crypto/fear-and-greed-index/",
                  "alternative.me 每日恐慌贪婪指数（0=极度恐慌，100=极度贪婪）",
                  ts_to_iso(e.get("timestamp")), heat=e.get("value"))]
        return status(key, name, t0, out)
    except Exception as e:
        return status(key, name, t0, [], f"{type(e).__name__}: {e}"[:300])


def collect_bluesky():
    key, name, t0 = "bluesky_trending", "Bluesky Trending", time.time()
    try:
        d = fetch_json("https://public.api.bsky.app/xrpc/app.bsky.unspecced.getTrendingTopics?limit=25", BROWSER_UA)
        out = []
        for i, t in enumerate(d.get("topics", [])[:25]):
            topic = t.get("topic", "") or t.get("displayName", "")
            if not topic:
                continue
            out.append(mk(key, name, "全球", "社区情绪", topic,
                          f"https://bsky.app/search?q={quote(topic)}",
                          t.get("description", ""), "", rank=i + 1))
        return status(key, name, t0, out)
    except Exception as e:
        return status(key, name, t0, [], f"{type(e).__name__}: {e}"[:300])


def collect_mastodon():
    key, name, t0 = "mastodon_trending", "Mastodon Trending", time.time()
    try:
        d = fetch_json("https://mastodon.social/api/v1/trends/tags?limit=20", BROWSER_UA)
        out = []
        for i, t in enumerate(d[:20]):
            uses = ""
            try:
                uses = t["history"][0]["uses"]
            except Exception:
                pass
            out.append(mk(key, name, "全球", "社区情绪", f"#{t.get('name', '')}",
                          t.get("url", ""), f"当日使用 {uses} 次", "", rank=i + 1, heat=uses))
        return status(key, name, t0, out)
    except Exception as e:
        return status(key, name, t0, [], f"{type(e).__name__}: {e}"[:300])


def collect_wikimedia():
    key, name, t0 = "wikimedia_top_zh", "维基百科中文热文", time.time()
    try:
        yday = datetime.now(timezone.utc) - timedelta(days=1)
        url = (f"https://wikimedia.org/api/rest_v1/metrics/pageviews/top/"
               f"zh.wikipedia/all-access/{yday:%Y/%m/%d}")
        d = fetch_json(url, BROWSER_UA)
        arts = d["items"][0]["articles"]
        out = []
        for a in arts:
            title = a.get("article", "")
            if ":" in title or title in ("Main_Page",):
                continue
            out.append(mk(key, name, "中国", "社会", title.replace("_", " "),
                          f"https://zh.wikipedia.org/wiki/{title}",
                          f"昨日浏览量 {a.get('views')}", "", rank=a.get("rank"), heat=a.get("views")))
            if len(out) >= 25:
                break
        return status(key, name, t0, out)
    except Exception as e:
        return status(key, name, t0, [], f"{type(e).__name__}: {e}"[:300])


# ---------------- batch 2: research reports & announcements ----------------

EM_HEADERS = {"Referer": "https://data.eastmoney.com/report/"}


def collect_em_reports(qtype):
    key = "em_report_stock" if qtype == 0 else "em_report_industry"
    name = "东方财富研报(个股)" if qtype == 0 else "东方财富研报(行业)"
    t0 = time.time()
    try:
        now = datetime.now(timezone.utc)
        from urllib.parse import urlencode as _ue
        q = _ue({"cb": "", "pageSize": 30,
                 "beginTime": (now - timedelta(days=30)).strftime("%Y-%m-%d"),
                 "endTime": (now + timedelta(days=1)).strftime("%Y-%m-%d"),
                 "pageNo": 1, "fields": "", "qType": qtype, "orgCode": "", "code": "",
                 "rcode": "", "p": 1, "pageNum": 1, "pageNumber": 1})
        d = fetch_json(f"https://reportapi.eastmoney.com/report/list?{q}", BROWSER_UA, headers=EM_HEADERS)
        out = []
        for e in d.get("data", [])[:30]:
            parts = []
            if e.get("orgSName"):
                parts.append(f"机构 {e['orgSName']}")
            if e.get("researcher"):
                parts.append(f"研究员 {e['researcher']}")
            if e.get("emRatingName"):
                parts.append(f"评级 {e['emRatingName']}（机构立场）")
            if e.get("indvAimPriceT"):
                parts.append(f"目标价 {e['indvAimPriceT']}")
            if e.get("stockName"):
                parts.append(f"个股 {e['stockName']}（{e.get('stockCode', '')}）")
            if e.get("industryName"):
                parts.append(f"行业 {e['industryName']}")
            title = e.get("title", "")
            if e.get("stockName") and e["stockName"] not in title:
                title = f"{e['stockName']}：{title}"
            out.append(mk(key, name, "中国", "研报", title,
                          f"https://pdf.dfcfw.com/pdf/H3_{e.get('infoCode', '')}_1.pdf",
                          "｜".join(parts), parse_date(e.get("publishDate", "")), subtype="研报"))
        return status(key, name, t0, out)
    except Exception as e:
        return status(key, name, t0, [], f"{type(e).__name__}: {e}"[:300])


def collect_em_ann():
    key, name, t0 = "em_ann", "东方财富公告(A股)", time.time()
    try:
        from urllib.parse import urlencode as _ue
        q = _ue({"sr": -1, "page_size": 30, "page_index": 1, "ann_type": "A",
                 "client_source": "web", "stock_list": "", "f_node": 0, "s_node": 0})
        d = fetch_json(f"https://np-anotice-stock.eastmoney.com/api/security/ann?{q}",
                       BROWSER_UA, headers={"Referer": "https://data.eastmoney.com/notices/"})
        out = []
        for e in d.get("data", {}).get("list", [])[:30]:
            codes = e.get("codes") or [{}]
            code = codes[0].get("stock_code", "")
            cols = e.get("columns") or [{}]
            summary = f"{codes[0].get('short_name', '')}（{code}）"
            if cols[0].get("column_name"):
                summary += f"｜{cols[0]['column_name']}"
            out.append(mk(key, name, "中国", "公司公告", e.get("title_ch") or e.get("title", ""),
                          f"https://data.eastmoney.com/notices/detail/{code}/{e.get('art_code', '')}.html",
                          summary, parse_date(e.get("notice_date", "")), subtype="公告"))
        return status(key, name, t0, out)
    except Exception as e:
        return status(key, name, t0, [], f"{type(e).__name__}: {e}"[:300])


def collect_sse_ann():
    key, name, t0 = "sse_ann", "上交所公告", time.time()
    try:
        from urllib.parse import urlencode as _ue
        now = datetime.now(timezone.utc)
        q = _ue({"isPagination": "true", "securityType": "0101,120100,020100,020200,120200",
                 "pageHelp.pageSize": 25, "pageHelp.pageNo": 1, "pageHelp.beginPage": 1,
                 "pageHelp.endPage": 1,
                 "beginDate": (now - timedelta(days=7)).strftime("%Y-%m-%d"),
                 "endDate": now.strftime("%Y-%m-%d")})
        d = fetch_json(f"https://query.sse.com.cn/security/stock/queryCompanyBulletin.do?{q}",
                       BROWSER_UA, headers={"Referer": "https://www.sse.com.cn/disclosure/listedinfo/announcement/"})
        out = []
        for e in d.get("pageHelp", {}).get("data", [])[:25]:
            url = e.get("URL", "")
            if url and not url.startswith("http"):
                url = "https://www.sse.com.cn" + url
            title = e.get("TITLE", "")
            if e.get("SECURITY_NAME") and e["SECURITY_NAME"] not in title:
                title = f"{e['SECURITY_NAME']}：{title}"
            out.append(mk(key, name, "中国", "公司公告", title, url,
                          f"{e.get('SECURITY_CODE', '')}｜{e.get('BULLETIN_TYPE', '')}",
                          parse_date(e.get("ADDDATE", "")), subtype="公告"))
        return status(key, name, t0, out)
    except Exception as e:
        return status(key, name, t0, [], f"{type(e).__name__}: {e}"[:300])


def collect_cninfo():
    # Official CNINFO POST API (used by AKShare). Timed out from local egress
    # 2026-12-04; kept as an official public endpoint pending GitHub-env check.
    key, name, t0 = "cninfo_ann", "巨潮资讯公告", time.time()
    try:
        from urllib.parse import urlencode as _ue
        form = _ue({"pageNum": 1, "pageSize": 30, "column": "szse", "tabName": "fulltext",
                    "plate": "", "stock": "", "searchkey": "", "secid": "", "category": "",
                    "trade": "", "seDate": "", "sortName": "", "sortType": "",
                    "isHLtitle": "true"}).encode()
        d = fetch_json_post("https://www.cninfo.com.cn/new/hisAnnouncement/query", form,
                            headers={"Content-Type": "application/x-www-form-urlencoded; charset=UTF-8",
                                     "Referer": "https://www.cninfo.com.cn/new/commonUrl?url=disclosure/list/notice",
                                     "Origin": "https://www.cninfo.com.cn",
                                     "X-Requested-With": "XMLHttpRequest"}, timeout=20)
        out = []
        for e in d.get("announcements", [])[:30]:
            adj = e.get("adjunctUrl", "")
            link = f"https://static.cninfo.com.cn/{adj}" if adj else "https://www.cninfo.com.cn/"
            out.append(mk(key, name, "中国", "公司公告", e.get("announcementTitle", ""), link,
                          f"{e.get('secName', '')}（{e.get('secCode', '')}）",
                          ts_to_iso((e.get("announcementTime") or 0) / 1000), subtype="公告"))
        if not out:
            raise ValueError("cninfo returned no announcements")
        return status(key, name, t0, out)
    except Exception as e:
        return status(key, name, t0, [], f"{type(e).__name__}: {e}"[:300])


def collect_szse_ann():
    # Official SZSE POST API (used by AKShare). Timed out from local egress
    # 2026-12-04; defensive parsing - unexpected shapes fail loudly.
    key, name, t0 = "szse_ann", "深交所公告", time.time()
    try:
        payload = json.dumps({"seDate": ["", ""], "channelCode": ["listedNotice_disc"],
                              "pageSize": 30, "pageNum": 1}).encode()
        d = fetch_json_post("https://www.szse.cn/api/disc/announcement/annList?random=0.5", payload,
                            headers={"Content-Type": "application/json",
                                     "Referer": "https://www.szse.cn/disclosure/listed/notice/index.html"},
                            timeout=20)
        rows = d.get("data") if isinstance(d, dict) else None
        if not isinstance(rows, list):
            raise ValueError("unexpected SZSE response structure")
        out = []
        for e in rows[:30]:
            title = e.get("annTitle") or e.get("title") or ""
            attach = e.get("attachPath") or e.get("annPath") or ""
            link = ("https://disc.static.szse.cn" + attach) if attach.startswith("/") else (
                attach or "https://www.szse.cn/disclosure/listed/notice/index.html")
            out.append(mk(key, name, "中国", "公司公告", title, link,
                          f"{e.get('secName', '')}（{e.get('secCode', '')}）",
                          parse_date(e.get("publishTime", "")), subtype="公告"))
        if not out:
            raise ValueError("SZSE returned no announcements")
        return status(key, name, t0, out)
    except Exception as e:
        return status(key, name, t0, [], f"{type(e).__name__}: {e}"[:300])


def collect_hkex_ann():
    # HKEXnews title-search servlet (official POST). Timed out from local
    # egress 2026-12-04; kept pending GitHub-env verification.
    key, name, t0 = "hkex_ann", "港交所披露易公告", time.time()
    try:
        from urllib.parse import urlencode as _ue
        now = datetime.now(timezone.utc)
        form = _ue({"lang": "EN", "category": "0", "market": "SEHK", "searchType": "1",
                    "documentType": "-1", "t1code": "-2", "t2Gcode": "-2", "t2code": "-2",
                    "fromDate": (now - timedelta(days=3)).strftime("%Y%m%d"),
                    "toDate": now.strftime("%Y%m%d"),
                    "rowRange": "30", "currRow": "0", "MB-Daterange": "0",
                    "stockId": "", "title": ""}).encode()
        raw = fetch_post("https://www1.hkexnews.hk/search/titleSearchServlet.do", form,
                         headers={"Content-Type": "application/x-www-form-urlencoded",
                                  "Referer": "https://www1.hkexnews.hk/search/titlesearch.xhtml"},
                         timeout=20)
        d = json.loads(raw.decode("utf-8", "replace"))
        rows = json.loads(d["result"]) if isinstance(d.get("result"), str) else d.get("result", [])
        out = []
        for e in rows[:30]:
            link = e.get("FILE_LINK", "")
            if link and not link.startswith("http"):
                link = "https://www1.hkexnews.hk" + link
            out.append(mk(key, name, "港台日韩", "公司公告", e.get("TITLE", ""),
                          link or "https://www1.hkexnews.hk/search/titlesearch.xhtml",
                          f"{e.get('STOCK_NAME', '')}（{e.get('STOCK_CODE', '')}）",
                          parse_date(e.get("DATE_TIME", "")), subtype="公告"))
        if not out:
            raise ValueError("HKEX returned no announcements")
        return status(key, name, t0, out)
    except Exception as e:
        return status(key, name, t0, [], f"{type(e).__name__}: {e}"[:300])


def collect_edgar_fts():
    # SEC EDGAR full-text search (efts) - supplementary to the Atom filing
    # stream: recent Form 4 (insider) filings from the last 7 days.
    key, name, t0 = "edgar_fts", "SEC EDGAR 全文检索(Form 4)", time.time()
    try:
        from urllib.parse import urlencode as _ue
        now = datetime.now(timezone.utc)
        q = _ue({"q": '"insider"', "forms": "4", "dateRange": "custom",
                 "startdt": (now - timedelta(days=7)).strftime("%Y-%m-%d"),
                 "enddt": now.strftime("%Y-%m-%d")})
        d = fetch_json(f"https://efts.sec.gov/LATEST/search-index?{q}", SEC_UA)
        out = []
        for h in d.get("hits", {}).get("hits", [])[:20]:
            src = h.get("_source", {})
            names = src.get("display_names") or [""]
            adsh, _, fname = (h.get("_id") or "").partition(":")
            ciks = src.get("ciks") or ["0"]
            try:
                cik = str(int(ciks[0]))
            except Exception:
                cik = "0"
            link = (f"https://www.sec.gov/Archives/edgar/data/{cik}/"
                    f"{adsh.replace('-', '')}/{fname}") if adsh and fname else "https://www.sec.gov/cgi-bin/browse-edgar?action=getcurrent"
            out.append(mk(key, name, "美国", "公司公告",
                          f"{names[0]} — Form {src.get('form', '')}", link,
                          "EDGAR 全文检索口径：近7日 Form 4 内部人申报",
                          parse_date(src.get("file_date", "")), subtype="公告"))
        return status(key, name, t0, out)
    except Exception as e:
        return status(key, name, t0, [], f"{type(e).__name__}: {e}"[:300])


def collect_nasdaq_calendar():
    key, name, t0 = "nasdaq_earnings_cal", "Nasdaq 财报日历", time.time()
    try:
        out = []
        now = datetime.now(timezone.utc)
        for delta in (0, 1):
            day = (now + timedelta(days=delta)).strftime("%Y-%m-%d")
            d = fetch_json(f"https://api.nasdaq.com/api/calendar/earnings?date={day}",
                           BROWSER_UA, headers={"Accept": "application/json", "Accept-Language": "en-US"})
            for r in (d.get("data", {}).get("rows") or [])[:20]:
                out.append(mk(key, name, "美国", "事件日历",
                              f"{r.get('symbol', '')} {r.get('name', '')} 财报（{r.get('fiscalQuarterEnding', '')}）",
                              f"https://www.nasdaq.com/market-activity/earnings?date={day}",
                              f"EPS预期 {r.get('epsForecast', '')}｜分析师数 {r.get('noOfEsts', '')}｜"
                              f"去年同期EPS {r.get('lastYearEPS', '')}｜市值 {r.get('marketCap', '')}｜时段 {r.get('time', '')}",
                              parse_date(day), subtype="财报日历"))
        return status(key, name, t0, out[:30])
    except Exception as e:
        return status(key, name, t0, [], f"{type(e).__name__}: {e}"[:300])


def collect_wscn(channel):
    conf = {
        "a-stock-channel": ("wscn_astock", "华尔街见闻A股快讯", "中国", "金融市场"),
        "us-stock-channel": ("wscn_usstock", "华尔街见闻美股快讯", "美国", "金融市场"),
    }
    key, name, region, category = conf[channel]
    t0 = time.time()
    try:
        d = fetch_json(f"https://api-one-wscn.awtmt.com/apiv1/content/lives?channel={channel}&limit=20", BROWSER_UA)
        out = []
        for e in (d.get("data") or {}).get("items", [])[:20]:
            body = clean(e.get("content_text") or "")
            title = clean(e.get("title") or "").rstrip("#").strip()
            if not title:
                title = body[:80]
            if not title or not e.get("uri"):
                continue
            out.append(mk(key, name, region, category, title, e["uri"], body,
                          ts_to_iso(e.get("display_time"))))
        return status(key, name, t0, out)
    except Exception as e:
        return status(key, name, t0, [], f"{type(e).__name__}: {e}"[:300])


def collect_jin10():
    key, name, t0 = "jin10", "金十数据快讯", time.time()
    try:
        raw = fetch("https://www.jin10.com/flash_newest.js", BROWSER_UA).decode("utf-8", "replace").strip()
        raw = re.sub(r"^var newest =\s*", "", raw).rstrip(";")
        arr = json.loads(raw)
        bj = timezone(timedelta(hours=8))
        out = []
        for e in arr:
            data = e.get("data") or {}
            content = clean(data.get("content") or "")
            if not content or not re.search(r"[\u4e00-\u9fff]", content):
                continue  # skip English duplicate flashes
            m = re.match(r"【(.+?)】", content)
            title = m.group(1) if m else content[:60]
            published = ""
            try:
                published = datetime.strptime(e.get("time", ""), "%Y-%m-%d %H:%M:%S").replace(tzinfo=bj).astimezone(timezone.utc).isoformat()
            except Exception:
                pass
            out.append(mk(key, name, "全球", "政策宏观", title,
                          data.get("source_link") or "https://www.jin10.com/",
                          content, published))
            if len(out) >= 25:
                break
        return status(key, name, t0, out)
    except Exception as e:
        return status(key, name, t0, [], f"{type(e).__name__}: {e}"[:300])


def collect_bilibili_trending():
    key, name, t0 = "bilibili_trending", "B站热搜", time.time()
    try:
        d = fetch_json("https://app.bilibili.com/x/v2/search/trending/ranking", BROWSER_UA)
        if d.get("code") != 0:
            raise ValueError(f"bilibili code={d.get('code')}")
        out = []
        for i, e in enumerate((d.get("data") or {}).get("list", [])[:20]):
            word = e.get("show_name") or e.get("keyword") or ""
            kw = e.get("keyword") or word
            if not word:
                continue
            out.append(mk(key, name, "中国", "热榜", word,
                          "https://search.bilibili.com/all?keyword=" + quote(kw),
                          "", "", rank=i + 1))
        return status(key, name, t0, out)
    except Exception as e:
        return status(key, name, t0, [], f"{type(e).__name__}: {e}"[:300])


def collect_trends24(slug, region):
    key, name, t0 = f"trends24_{slug.replace('-', '_')}", f"X趋势 Trends24 {slug}", time.time()
    try:
        page = "https://trends24.in/" if slug == "worldwide" else f"https://trends24.in/{slug}/"
        raw = fetch(page, BROWSER_UA).decode("utf-8", "replace")
        block = re.search(r'<div class=list-container>(.*?)</ol>', raw, re.S)
        if not block:
            raise ValueError("trend list not found")
        seg = block.group(1)
        ts = re.search(r'data-timestamp=([\d.]+)', seg)
        published = ts_to_iso(float(ts.group(1))) if ts else ""
        out = []
        for i, m in enumerate(re.finditer(
                r'<a href="(https://twitter\.com/search\?q=[^"]+)" class=trend-link>(.*?)</a>'
                r'(?:<span class=tweet-count data-count=(\d+)>)?', seg, re.S)):
            title = clean(m.group(2))
            if not title:
                continue
            heat = int(m.group(3)) if m.group(3) else None
            out.append(mk(key, name, region, "热榜", title, m.group(1),
                          "X（Twitter）趋势，Trends24 二手查看器口径", published,
                          rank=i + 1, heat=heat))
            if len(out) >= 20:
                break
        return status(key, name, t0, out)
    except Exception as e:
        return status(key, name, t0, [], f"{type(e).__name__}: {e}"[:300])


def collect_github_trending():
    key, name, t0 = "github_trending", "GitHub Trending 开源榜", time.time()
    try:
        raw = fetch("https://github.com/trending?since=daily", BROWSER_UA).decode("utf-8", "replace")
        out = []
        for art in re.findall(r'<article class="Box-row">(.*?)</article>', raw, re.S):
            m = re.search(r'lh-condensed[^>]*>\s*<a[^>]*href="/([^"/]+/[^"/]+)"', art)
            if not m:
                continue
            repo = m.group(1)
            desc = re.search(r'<p class="col-9[^"]*">(.*?)</p>', art, re.S)
            lang = re.search(r'itemprop="programmingLanguage">(.*?)<', art)
            stars = re.search(r'([\d,]+) stars today', art)
            parts = []
            if lang:
                parts.append(f"语言 {clean(lang.group(1))}")
            if stars:
                parts.append(f"今日 +{stars.group(1)} stars")
            out.append(mk(key, name, "全球", "科技/社区", repo,
                          f"https://github.com/{repo}",
                          (clean(desc.group(1)) if desc else "") + ("｜" + "｜".join(parts) if parts else ""),
                          "", rank=len(out) + 1))
            if len(out) >= 25:
                break
        return status(key, name, t0, out)
    except Exception as e:
        return status(key, name, t0, [], f"{type(e).__name__}: {e}"[:300])


def collect_sina_roll():
    key, name, t0 = "sina_roll", "新浪财经滚动", time.time()
    try:
        d = fetch_json("https://feed.mix.sina.com.cn/api/roll/get?pageid=153&lid=2516&num=30&page=1", BROWSER_UA)
        out = []
        for e in (d.get("result") or {}).get("data", [])[:30]:
            if not e.get("title") or not e.get("url"):
                continue
            out.append(mk(key, name, "全球", "金融市场", e["title"], e["url"],
                          e.get("intro") or e.get("summary") or "", ts_to_iso(e.get("ctime"))))
        return status(key, name, t0, out)
    except Exception as e:
        return status(key, name, t0, [], f"{type(e).__name__}: {e}"[:300])


CUSTOM = [collect_hn, collect_baidu, collect_weibo, collect_tieba, collect_toutiao,
          collect_zhihu, lambda: collect_bilibili("popular"),
          collect_stocktwits, collect_apewisdom, collect_coingecko, collect_defillama,
          collect_ff_calendar, collect_fng, collect_bluesky, collect_mastodon, collect_wikimedia,
          lambda: collect_em_reports(0), lambda: collect_em_reports(1),
          collect_em_ann, collect_sse_ann, collect_cninfo, collect_szse_ann,
          collect_hkex_ann, collect_edgar_fts, collect_nasdaq_calendar,
          lambda: collect_wscn("a-stock-channel"), lambda: collect_wscn("us-stock-channel"),
          collect_jin10, collect_sina_roll, collect_bilibili_trending,
          lambda: collect_trends24("united-states", "美国"),
          lambda: collect_trends24("japan", "港台日韩"),
          lambda: collect_trends24("worldwide", "全球"),
          collect_github_trending]
CUSTOM += [lambda g=g, r=r: collect_gtrends(g, r) for g, r in GT_GEOS]


def normalize_url(url):
    try:
        p = urlsplit(url.strip())
        q = [(k, v) for k, v in parse_qsl(p.query) if not k.lower().startswith(("utm_", "fbclid", "gclid"))]
        return urlunsplit((p.scheme.lower(), p.netloc.lower(), p.path.rstrip("/") or "/", urlencode(q), ""))
    except Exception:
        return url.strip()


def main():
    started = time.time()
    status_map, items = {}, []
    with concurrent.futures.ThreadPoolExecutor(max_workers=12) as ex:
        futs = [ex.submit(collect_feed, s) for s in SOURCES] + [ex.submit(f) for f in CUSTOM]
        for f in concurrent.futures.as_completed(futs):
            key, st, out = f.result()
            status_map[key] = st
            items.extend(out)

    seen, deduped = set(), []
    for it in items:
        nurl = normalize_url(it["link"])
        h = hashlib.sha256((nurl + "|" + it["title"].lower()).encode()).hexdigest()[:16]
        if h in seen:
            continue
        seen.add(h)
        it["url"] = nurl
        it["id"] = h
        it["summary"] = it["summary"][:400]
        deduped.append(it)
    deduped.sort(key=lambda x: x.get("published") or "", reverse=True)

    now_utc = datetime.now(timezone.utc)
    bj = now_utc.astimezone(timezone(timedelta(hours=8)))
    payload = {
        "generated_at": now_utc.isoformat(),
        "generated_at_beijing": bj.isoformat(),
        "collector_seconds": round(time.time() - started, 2),
        "total_items": len(deduped),
        "source_status": status_map,
        "items": deduped,
    }
    DATA_DIR.mkdir(parents=True, exist_ok=True)
    text = json.dumps(payload, ensure_ascii=False, indent=1)
    (DATA_DIR / "latest.json").write_text(text, encoding="utf-8")
    (DATA_DIR / f"{bj.strftime('%Y-%m-%d')}.json").write_text(text, encoding="utf-8")
    apply_retention(bj.date())
    ok = sum(1 for s in status_map.values() if s["ok"])
    print(f"sources ok {ok}/{len(status_map)} | items {len(deduped)} | {payload['collector_seconds']}s | bytes {len(text.encode())}")
    for k, s in sorted(status_map.items()):
        print(f"  {'OK ' if s['ok'] else 'FAIL'} {k}: {s['count']} ({s['seconds']}s) {s['error']}")
    return 0


def apply_retention(today):
    """Archive retention (user policy, 2026-12-04): per-day archives stay
    as-is while fresh; once older than 30 days they are gzipped in place
    (YYYY-MM-DD.json -> YYYY-MM-DD.json.gz); older than 365 days they are
    deleted. Runs every round; failures never abort collection."""
    try:
        pat = re.compile(r"^(\d{4}-\d{2}-\d{2})\.json(\.gz)?$")
        compressed = deleted = 0
        for f in sorted(DATA_DIR.iterdir()):
            m = pat.match(f.name)
            if not m:
                continue
            try:
                d = datetime.strptime(m.group(1), "%Y-%m-%d").date()
            except ValueError:
                continue
            age = (today - d).days
            if age > 365:
                f.unlink()
                deleted += 1
            elif age > 30 and not m.group(2):
                gz = f.with_name(f.name + ".gz")
                with open(f, "rb") as src, gzip.open(gz, "wb", compresslevel=9) as dst:
                    dst.write(src.read())
                f.unlink()
                compressed += 1
        if compressed or deleted:
            print(f"retention: compressed {compressed}, deleted {deleted}")
    except Exception as e:
        print(f"retention skipped: {e}")


if __name__ == "__main__":
    sys.exit(main())
