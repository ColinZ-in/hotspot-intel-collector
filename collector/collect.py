#!/usr/bin/env python3
"""Hotspot intel collector - deterministic RSS/Atom/API collector.

Stdlib only. Each source fails independently; failures are recorded in
source_status and never abort the run. Output: data/latest.json plus a
per-day archive data/YYYY-MM-DD.json (Beijing date).
"""
import concurrent.futures
import hashlib
import html
import json
import re
import sys
import time
import urllib.request
import xml.etree.ElementTree as ET
from datetime import datetime, timezone, timedelta
from email.utils import parsedate_to_datetime
from pathlib import Path
from urllib.parse import urlsplit, urlunsplit, parse_qsl, urlencode

ROOT = Path(__file__).resolve().parent.parent
DATA_DIR = ROOT / "data"
UA = "hotspot-intel-collector/0.1 (public pilot collector)"
# SEC EDGAR fair-access policy requires a declared UA with a contact.
SEC_UA = "hotspot-intel-collector/0.1 admin@example.com"
TIMEOUT = 25
MAX_PER_SOURCE = 30

SOURCES = [
    # key, name, url, kind, region, category, ua
    ("coindesk", "CoinDesk", "https://www.coindesk.com/arc/outboundfeeds/rss/", "rss", "美国", "加密货币", UA),
    ("marketwatch", "MarketWatch", "https://feeds.content.dowjones.io/public/rss/mw_topstories", "rss", "美国", "金融市场", UA),
    ("bbc", "BBC News", "https://feeds.bbci.co.uk/news/world/rss.xml", "rss", "全球", "国际新闻", UA),
    ("sec_edgar", "SEC EDGAR", "https://www.sec.gov/cgi-bin/browse-edgar?action=getcurrent&type=&company=&dateb=&owner=include&count=40&output=atom", "atom", "美国", "公司公告", SEC_UA),
    ("cointelegraph", "Cointelegraph", "https://cointelegraph.com/rss", "rss", "全球", "加密货币", UA),
    ("dw", "Deutsche Welle", "https://rss.dw.com/rdf/rss-en-all", "rss", "欧洲", "国际新闻", UA),
    ("guardian", "The Guardian", "https://www.theguardian.com/world/rss", "rss", "欧洲", "国际新闻", UA),
    ("aljazeera", "Al Jazeera", "https://www.aljazeera.com/xml/rss/all.xml", "rss", "全球", "国际新闻", UA),
    ("techcrunch", "TechCrunch", "https://techcrunch.com/feed/", "rss", "美国", "科技", UA),
    ("theverge", "The Verge", "https://www.theverge.com/rss/index.xml", "atom", "美国", "科技", UA),
    ("ars", "Ars Technica", "https://feeds.arstechnica.com/arstechnica/index", "rss", "美国", "科技", UA),
    ("arxiv", "arXiv cs.AI", "https://rss.arxiv.org/rss/cs.AI", "rss", "全球", "科技/论文", UA),
    ("yonhap", "Yonhap News", "https://en.yna.co.kr/RSS/news.xml", "rss", "港台日韩", "国际新闻", UA),
    ("nhk", "NHK World", "https://www3.nhk.or.jp/rss/news/cat0.xml", "rss", "港台日韩", "国际新闻", UA),
]

NS = {
    "atom": "http://www.w3.org/2005/Atom",
    "dc": "http://purl.org/dc/elements/1.1/",
    "content": "http://purl.org/rss/1.0/modules/content/",
    "rdf": "http://www.w3.org/1999/02/22-rdf-syntax-ns#",
    "rss1": "http://purl.org/rss/1.0/",
}


def fetch(url, ua):
    req = urllib.request.Request(url, headers={"User-Agent": ua, "Accept": "application/rss+xml, application/atom+xml, application/xml, */*"})
    with urllib.request.urlopen(req, timeout=TIMEOUT) as r:
        return r.read()


def clean(text):
    if not text:
        return ""
    text = html.unescape(re.sub(r"<[^>]+>", " ", text))
    return re.sub(r"\s+", " ", text).strip()


def parse_date(s):
    if not s:
        return ""
    s = s.strip()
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


def child_text(el, names):
    for name in names:
        # namespaced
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


def parse_feed(raw):
    """Return list of raw item dicts from RSS 2.0 / RSS 1.0 (RDF) / Atom."""
    root = ET.fromstring(raw)
    items = []
    # Atom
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
    # RSS 2.0 <item> and RSS 1.0 <item>
    for e in root.iter():
        if e.tag.endswith("}item") or e.tag == "item":
            link = child_text(e, ["link", "rss1:link"])
            items.append({
                "title": clean(child_text(e, ["title", "rss1:title"])),
                "link": link,
                "summary": clean(child_text(e, ["description", "rss1:description"])),
                "published": parse_date(child_text(e, ["pubDate", "dc:date"])),
            })
    return items


def collect_feed(src):
    key, name, url, kind, region, category, ua = src
    t0 = time.time()
    try:
        raw = fetch(url, ua)
        parsed = parse_feed(raw)[:MAX_PER_SOURCE]
        out = []
        for it in parsed:
            if not it["title"] or not it["link"]:
                continue
            it.update({"source": name, "source_key": key, "region": region, "category": category})
            out.append(it)
        return key, {"name": name, "ok": True, "count": len(out), "error": "", "seconds": round(time.time() - t0, 2)}, out
    except Exception as e:
        return key, {"name": name, "ok": False, "count": 0, "error": f"{type(e).__name__}: {e}"[:300], "seconds": round(time.time() - t0, 2)}, []


def collect_hn():
    key, name = "hackernews", "Hacker News"
    t0 = time.time()
    try:
        ids = json.loads(fetch("https://hacker-news.firebaseio.com/v0/topstories.json", UA))[:MAX_PER_SOURCE]

        def get_item(i):
            try:
                d = json.loads(fetch(f"https://hacker-news.firebaseio.com/v0/item/{i}.json", UA))
                if not d or d.get("type") != "story":
                    return None
                return {
                    "title": clean(d.get("title", "")),
                    "link": d.get("url") or f"https://news.ycombinator.com/item?id={i}",
                    "summary": clean(d.get("text", ""))[:500],
                    "published": datetime.fromtimestamp(d["time"], tz=timezone.utc).isoformat() if d.get("time") else "",
                    "source": name, "source_key": key, "region": "全球", "category": "科技/社区",
                }
            except Exception:
                return None

        with concurrent.futures.ThreadPoolExecutor(max_workers=10) as ex:
            out = [x for x in ex.map(get_item, ids) if x and x["title"]]
        return key, {"name": name, "ok": True, "count": len(out), "error": "", "seconds": round(time.time() - t0, 2)}, out
    except Exception as e:
        return key, {"name": name, "ok": False, "count": 0, "error": f"{type(e).__name__}: {e}"[:300], "seconds": round(time.time() - t0, 2)}, []


def normalize_url(url):
    try:
        p = urlsplit(url.strip())
        q = [(k, v) for k, v in parse_qsl(p.query) if not k.lower().startswith(("utm_", "fbclid", "gclid"))]
        return urlunsplit((p.scheme.lower(), p.netloc.lower(), p.path.rstrip("/") or "/", urlencode(q), ""))
    except Exception:
        return url.strip()


def main():
    started = time.time()
    status, items = {}, []
    with concurrent.futures.ThreadPoolExecutor(max_workers=8) as ex:
        futs = [ex.submit(collect_feed, s) for s in SOURCES] + [ex.submit(collect_hn)]
        for f in concurrent.futures.as_completed(futs):
            key, st, out = f.result()
            status[key] = st
            items.extend(out)

    seen, deduped = set(), []
    for it in items:
        nurl = normalize_url(it["link"])
        h = hashlib.sha256((nurl + "|" + it["title"].lower()).encode()).hexdigest()[:16]
        if nurl in seen or h in seen:
            continue
        seen.add(nurl); seen.add(h)
        it["url"] = nurl
        it["id"] = h
        it["summary"] = it["summary"][:600]
        deduped.append(it)
    deduped.sort(key=lambda x: x.get("published") or "", reverse=True)

    now_utc = datetime.now(timezone.utc)
    bj = now_utc.astimezone(timezone(timedelta(hours=8)))
    payload = {
        "generated_at": now_utc.isoformat(),
        "generated_at_beijing": bj.isoformat(),
        "collector_seconds": round(time.time() - started, 2),
        "total_items": len(deduped),
        "source_status": status,
        "items": deduped,
    }
    DATA_DIR.mkdir(parents=True, exist_ok=True)
    (DATA_DIR / "latest.json").write_text(json.dumps(payload, ensure_ascii=False, indent=1), encoding="utf-8")
    archive = DATA_DIR / f"{bj.strftime('%Y-%m-%d')}.json"
    archive.write_text(json.dumps(payload, ensure_ascii=False, indent=1), encoding="utf-8")
    ok = sum(1 for s in status.values() if s["ok"])
    print(f"sources ok {ok}/{len(status)} | items {len(deduped)} | {payload['collector_seconds']}s")
    for k, s in status.items():
        print(f"  {'OK ' if s['ok'] else 'FAIL'} {k}: {s['count']} ({s['seconds']}s) {s['error']}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
