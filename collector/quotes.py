#!/usr/bin/env python3
"""Market quotes / sector heat / hot-pool collector (batch 3).

Stdlib only, companion to collect.py. Produces three files separate from
the news payload:
  data/quotes.json   - index snapshot (market overview)
  data/sectors.json  - per-market sector gain/loss boards + top1 "wind"
  data/hotpool.json  - today's most-watched companies per market (raw
                       material for the dynamic watchlist)

Sources are all public endpoints, no credentials. Every value comes from
an interface response and carries its own data timestamp; anything that
cannot be fetched is recorded ok:false with the error, never invented.

Primary/fallback chains (locally verified 2026-12-04):
  A-share indices   Sina hq (Referer required)
  US indices / sector ETFs  Sina gb_ series (Yahoo chart fallback)
  HK indices        Sina hk series
  TW/JP/KR indices  Sina znb_ series (Yahoo chart fallback);
                    TOPIX has no free direct feed -> Yahoo 1306.T
                    (TOPIX ETF) proxy, labelled as such
  Europe            Sina znb_ (FTSE/DAX/CAC) + Yahoo chart (STOXX 50/600)
  Crypto            OKX public ticker (CoinGecko simple/price fallback)
  Commodities       Sina hf_ global futures (Yahoo chart fallback)
  A-share sectors   Eastmoney clist API (numbered push2 mirrors, the
                    main host 502s from some egresses)
  Crypto sectors    CoinGecko /coins/categories
  HK/JP/KR/EU sectors: no lightweight public sector feed found ->
                    broad/thematic index proxies, labelled in `note`
  Hot pool          Eastmoney popularity rank (A), Stocktwits trending +
                    ApeWisdom (US), CoinGecko trending (crypto),
                    Eastmoney HK turnover list (HK, warrants filtered)
Stooq was tested and is NOT used: it serves a JavaScript browser-check
page to plain HTTP clients from this egress.
Tencent qt.gtimg.cn returned empty responses from this egress and is
not used; Sina covers the same instruments.
"""
import concurrent.futures
import json
import random
import re
import sys
import time
import urllib.request
from datetime import datetime, timezone, timedelta
from pathlib import Path
from urllib.parse import quote

ROOT = Path(__file__).resolve().parent.parent
DATA_DIR = ROOT / "data"
UA = "hotspot-intel-collector/0.3 (public collector)"
BROWSER_UA = "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/126 Safari/537.36"
TIMEOUT = 20
SINA_REFERER = {"Referer": "https://finance.sina.com.cn/"}
EM_REFERER = {"Referer": "https://quote.eastmoney.com/"}
EM_HOSTS = ["push2.eastmoney.com", "82.push2.eastmoney.com",
            "48.push2.eastmoney.com", "7.push2.eastmoney.com",
            "91.push2.eastmoney.com"]


def fetch(url, ua=BROWSER_UA, headers=None, timeout=TIMEOUT):
    h = {"User-Agent": ua}
    if headers:
        h.update(headers)
    req = urllib.request.Request(url, headers=h)
    with urllib.request.urlopen(req, timeout=timeout) as r:
        return r.read()


def fetch_json(url, ua=BROWSER_UA, headers=None, timeout=TIMEOUT):
    return json.loads(fetch(url, ua, headers=headers, timeout=timeout).decode("utf-8", "replace"))


def fetch_json_post(url, payload, ua=BROWSER_UA, headers=None, timeout=TIMEOUT):
    h = {"User-Agent": ua, "Content-Type": "application/json"}
    if headers:
        h.update(headers)
    req = urllib.request.Request(url, data=json.dumps(payload).encode(),
                                 headers=h, method="POST")
    with urllib.request.urlopen(req, timeout=timeout) as r:
        return json.loads(r.read().decode("utf-8", "replace"))


def fnum(x):
    try:
        v = float(x)
        return v
    except (TypeError, ValueError):
        return None


def pct(now, prev):
    if now is None or prev in (None, 0):
        return None
    return round((now - prev) / prev * 100, 2)


def iso_from_ts(ts):
    try:
        return datetime.fromtimestamp(float(ts), tz=timezone.utc).isoformat()
    except Exception:
        return ""


# ---------------- Sina batch ----------------

def sina_batch(codes):
    """Return {code: [fields]} from hq.sinajs.cn (GBK). Empty string -> []."""
    if not codes:
        return {}
    url = "https://hq.sinajs.cn/list=" + ",".join(codes)
    raw = fetch(url, headers=SINA_REFERER).decode("gbk", "replace")
    out = {}
    for m in re.finditer(r'var hq_str_([^=]+)="(.*?)";', raw, re.S):
        out[m.group(1)] = m.group(2).split(",") if m.group(2) else []
    return out


def sina_chunks(codes, size=60):
    out = {}
    for i in range(0, len(codes), size):
        out.update(sina_batch(codes[i:i + size]))
    return out


# ---------------- Yahoo chart (fallback / STOXX / TOPIX proxy) ----------------

def yahoo_chart(symbol):
    url = ("https://query1.finance.yahoo.com/v8/finance/chart/"
           + quote(symbol, safe="") + "?range=5d&interval=1d")
    d = fetch_json(url)
    res = d["chart"]["result"][0]
    meta = res["meta"]
    price = fnum(meta.get("regularMarketPrice"))
    closes = [c for c in res["indicators"]["quote"][0]["close"] if c]
    prev = None
    if len(closes) >= 2:
        tol = max(0.02, abs(price or 0) * 0.001)
        prev = closes[-2] if abs(closes[-1] - (price or 0)) <= tol else closes[-1]
    elif closes:
        prev = fnum(meta.get("chartPreviousClose"))
    return {"price": price, "prev_close": prev, "change_pct": pct(price, prev),
            "data_time": iso_from_ts(meta.get("regularMarketTime")),
            "currency": meta.get("currency")}


def yahoo_many(symbols):
    out = {}
    with concurrent.futures.ThreadPoolExecutor(max_workers=8) as ex:
        futs = {ex.submit(yahoo_chart, s): s for s in symbols}
        for f in concurrent.futures.as_completed(futs):
            s = futs[f]
            try:
                out[s] = f.result()
            except Exception as e:
                out[s] = {"error": f"{type(e).__name__}: {e}"[:200]}
    return out


# ---------------- quote entry builders ----------------

def entry(name, group, price, change_pct, data_time, source, prev_close=None,
          symbol="", note=""):
    e = {"name": name, "group": group, "symbol": symbol, "price": price,
         "change_pct": change_pct, "data_time": data_time, "source": source,
         "ok": price is not None}
    if prev_close is not None:
        e["prev_close"] = prev_close
    if note:
        e["note"] = note
    if price is None:
        e["error"] = note or "no data"
    return e


def from_sina_ashare(fields, name, group):
    # [0]name [2]prev_close [3]last ... [30]date [31]time
    if len(fields) < 32:
        return entry(name, group, None, None, "", "新浪行情", note="empty/short fields")
    prev, last = fnum(fields[2]), fnum(fields[3])
    return entry(name, group, last, pct(last, prev),
                 f"{fields[30]}T{fields[31]}", "新浪行情", prev)


def from_sina_hk(fields, name, group):
    # [1]name [3]prev_close [6]last [7]chg [8]chg% [17]date [18]time
    if len(fields) < 19:
        return entry(name, group, None, None, "", "新浪行情", note="empty/short fields")
    return entry(name, group, fnum(fields[6]), fnum(fields[8]),
                 f"{fields[17]}T{fields[18]}", "新浪行情", fnum(fields[3]))


def from_sina_gb(fields, name, group):
    # [0]name [1]last [2]chg% [3]datetime [4]chg
    if len(fields) < 5:
        return entry(name, group, None, None, "", "新浪行情", note="empty/short fields")
    return entry(name, group, fnum(fields[1]), fnum(fields[2]),
                 fields[3], "新浪行情")


def from_sina_znb(fields, name, group):
    # [0]name [1]last [2]chg [3]chg% ... date/time found by regex scan
    if len(fields) < 4:
        return entry(name, group, None, None, "", "新浪行情", note="empty/short fields")
    dt = ""
    for i, v in enumerate(fields):
        if re.fullmatch(r"\d{4}-\d{2}-\d{2}", v or ""):
            tm = fields[i + 1] if i + 1 < len(fields) else ""
            dt = f"{v}T{tm}" if re.fullmatch(r"\d{2}:\d{2}:\d{2}", tm or "") else v
            break
    return entry(name, group, fnum(fields[1]), fnum(fields[3]), dt, "新浪行情")


def from_sina_hf(fields, name, group):
    # [0]last [6]time [7]prev_settle [12]date [13]name ; chg% vs prev settlement
    if len(fields) < 13:
        return entry(name, group, None, None, "", "新浪期货行情", note="empty/short fields")
    last, prev = fnum(fields[0]), fnum(fields[7])
    return entry(name, group, last, pct(last, prev),
                 f"{fields[12]}T{fields[6]}", "新浪期货行情（涨跌幅对昨结算）", prev)


def from_yahoo(y, name, group, symbol, note=""):
    if not y or "error" in y:
        return entry(name, group, None, None, "", "Yahoo Finance chart",
                     symbol=symbol, note=(y or {}).get("error", "no data"))
    return entry(name, group, y["price"], y["change_pct"], y["data_time"],
                 "Yahoo Finance chart", y["prev_close"], symbol=symbol, note=note)


# ---------------- index collection ----------------

def collect_quotes(status_map):
    t0 = time.time()
    sina_codes = ["sh000001", "sz399001", "sz399006", "sh000300",
                  "hkHSI", "hkHSTECH",
                  "gb_$dji", "gb_ixic", "gb_inx",
                  "znb_TWJQ", "znb_NKY", "znb_KOSPI",
                  "znb_FTSE", "znb_DAX", "znb_CAC",
                  "hf_GC", "hf_CL", "hf_SI", "hf_HG", "hf_NG"]
    sina, sina_err = {}, ""
    try:
        sina = sina_batch(sina_codes)
        got = sum(1 for c in sina_codes if sina.get(c))
        status_map["sina_hq"] = {"name": "新浪行情（指数/期货批量）", "ok": got > 0,
                                 "count": got, "error": "", "seconds": round(time.time() - t0, 2)}
    except Exception as e:
        sina_err = f"{type(e).__name__}: {e}"[:300]
        status_map["sina_hq"] = {"name": "新浪行情（指数/期货批量）", "ok": False,
                                 "count": 0, "error": sina_err, "seconds": round(time.time() - t0, 2)}

    yahoo_syms = ["^STOXX50E", "^STOXX", "1306.T", "^FTSE", "^GDAXI", "^FCHI",
                  "^TWII", "^N225", "^KS11", "^DJI", "^IXIC", "^GSPC",
                  "GC=F", "CL=F", "SI=F", "HG=F", "NG=F"]
    t0 = time.time()
    yahoo = yahoo_many(yahoo_syms)
    yok = sum(1 for v in yahoo.values() if "error" not in v)
    status_map["yahoo_chart"] = {"name": "Yahoo Finance chart API", "ok": yok > 0,
                                 "count": yok, "error": "" if yok else "all symbols failed",
                                 "seconds": round(time.time() - t0, 2)}

    def pick(sina_e, yahoo_sym, name, group, note=""):
        if sina_e["ok"]:
            return sina_e
        y = from_yahoo(yahoo.get(yahoo_sym), name, group, yahoo_sym, note)
        return y if y["ok"] else sina_e

    groups = {}
    groups["A股"] = [
        from_sina_ashare(sina.get("sh000001", []), "上证指数", "A股"),
        from_sina_ashare(sina.get("sz399001", []), "深证成指", "A股"),
        from_sina_ashare(sina.get("sz399006", []), "创业板指", "A股"),
        from_sina_ashare(sina.get("sh000300", []), "沪深300", "A股"),
    ]
    groups["美股"] = [
        pick(from_sina_gb(sina.get("gb_$dji", []), "道琼斯工业平均", "美股"), "^DJI", "道琼斯工业平均", "美股"),
        pick(from_sina_gb(sina.get("gb_ixic", []), "纳斯达克综合", "美股"), "^IXIC", "纳斯达克综合", "美股"),
        pick(from_sina_gb(sina.get("gb_inx", []), "标普500", "美股"), "^GSPC", "标普500", "美股"),
    ]
    topix = from_yahoo(yahoo.get("1306.T"), "TOPIX", "港台日韩", "1306.T",
                       note="TOPIX 无免费直供源，以东京上市 TOPIX ETF（1306.T）价格涨跌代理")
    groups["港台日韩"] = [
        from_sina_hk(sina.get("hkHSI", []), "恒生指数", "港台日韩"),
        from_sina_hk(sina.get("hkHSTECH", []), "恒生科技指数", "港台日韩"),
        pick(from_sina_znb(sina.get("znb_TWJQ", []), "台湾加权指数", "港台日韩"), "^TWII", "台湾加权指数", "港台日韩"),
        pick(from_sina_znb(sina.get("znb_NKY", []), "日经225", "港台日韩"), "^N225", "日经225", "港台日韩"),
        topix,
        pick(from_sina_znb(sina.get("znb_KOSPI", []), "KOSPI", "港台日韩"), "^KS11", "KOSPI", "港台日韩"),
    ]
    groups["欧洲"] = [
        pick(from_sina_znb(sina.get("znb_FTSE", []), "富时100", "欧洲"), "^FTSE", "富时100", "欧洲"),
        pick(from_sina_znb(sina.get("znb_DAX", []), "德国DAX", "欧洲"), "^GDAXI", "德国DAX", "欧洲"),
        pick(from_sina_znb(sina.get("znb_CAC", []), "法国CAC40", "欧洲"), "^FCHI", "法国CAC40", "欧洲"),
        from_yahoo(yahoo.get("^STOXX50E"), "欧洲斯托克50", "欧洲", "^STOXX50E"),
        from_yahoo(yahoo.get("^STOXX"), "欧洲斯托克600", "欧洲", "^STOXX"),
    ]

    # crypto: OKX primary, CoinGecko fallback
    t0 = time.time()
    crypto, okx_err = [], ""
    try:
        for inst, nm in [("BTC-USDT", "比特币 BTC"), ("ETH-USDT", "以太坊 ETH")]:
            d = fetch_json(f"https://www.okx.com/api/v5/market/ticker?instId={inst}")
            tk = d["data"][0]
            last, op = fnum(tk["last"]), fnum(tk["open24h"])
            crypto.append(entry(nm, "加密货币", last, pct(last, op),
                                iso_from_ts(int(tk["ts"]) / 1000), "OKX 公开行情（24h涨跌）",
                                op, symbol=inst))
        status_map["okx"] = {"name": "OKX 公开行情", "ok": True, "count": 2,
                             "error": "", "seconds": round(time.time() - t0, 2)}
    except Exception as e:
        okx_err = f"{type(e).__name__}: {e}"[:300]
        status_map["okx"] = {"name": "OKX 公开行情", "ok": False, "count": 0,
                             "error": okx_err, "seconds": round(time.time() - t0, 2)}
    if not crypto or not all(c["ok"] for c in crypto):
        t0 = time.time()
        try:
            d = fetch_json("https://api.coingecko.com/api/v3/simple/price?ids=bitcoin,ethereum"
                           "&vs_currencies=usd&include_24hr_change=true&include_last_updated_at=true")
            crypto = [entry("比特币 BTC", "加密货币", fnum(d["bitcoin"]["usd"]),
                            round(d["bitcoin"]["usd_24h_change"], 2),
                            iso_from_ts(d["bitcoin"]["last_updated_at"]), "CoinGecko（24h涨跌）", symbol="BTC"),
                      entry("以太坊 ETH", "加密货币", fnum(d["ethereum"]["usd"]),
                            round(d["ethereum"]["usd_24h_change"], 2),
                            iso_from_ts(d["ethereum"]["last_updated_at"]), "CoinGecko（24h涨跌）", symbol="ETH")]
            status_map["coingecko_price"] = {"name": "CoinGecko simple/price", "ok": True, "count": 2,
                                             "error": "", "seconds": round(time.time() - t0, 2)}
        except Exception as e:
            status_map["coingecko_price"] = {"name": "CoinGecko simple/price", "ok": False, "count": 0,
                                             "error": f"{type(e).__name__}: {e}"[:300],
                                             "seconds": round(time.time() - t0, 2)}
    groups["加密货币"] = crypto

    comm_defs = [("hf_GC", "黄金（COMEX）", "GC=F"), ("hf_CL", "WTI原油", "CL=F"),
                 ("hf_SI", "白银（COMEX）", "SI=F"), ("hf_HG", "铜（COMEX）", "HG=F"),
                 ("hf_NG", "天然气（NYMEX）", "NG=F")]
    groups["大宗商品"] = [pick(from_sina_hf(sina.get(c, []), nm, "大宗商品"), ys, nm, "大宗商品")
                        for c, nm, ys in comm_defs]
    return groups


# ---------------- Eastmoney helpers ----------------

def em_clist(fs, fid, pz, po=1, fields="f12,f14,f2,f3,f6", pn=1):
    """Try numbered push2 mirrors, 3 rounds with pauses: individual
    mirrors intermittently drop connections from any given egress, but
    at least one is up in practice. Return diff list or raise."""
    last_err = None
    hosts = list(EM_HOSTS)
    random.shuffle(hosts)
    for attempt in range(3):
        for host in hosts:
            url = (f"https://{host}/api/qt/clist/get?pn={pn}&pz={pz}&po={po}&np=1"
                   f"&fltt=2&invt=2&fid={fid}&fs={quote(fs, safe='')}&fields={fields}")
            try:
                d = fetch_json(url, headers=EM_REFERER, timeout=12)
                diff = (d.get("data") or {}).get("diff")
                if diff:
                    return diff, host
                last_err = RuntimeError("empty diff")
            except Exception as e:
                last_err = e
            time.sleep(0.4)
        time.sleep(1.0 * (attempt + 1))
    raise RuntimeError(f"all EM mirrors failed after retries: {last_err}")


# ---------------- sectors ----------------

def sector_block(entries, source, note=""):
    ok = [e for e in entries if e.get("change_pct") is not None]
    ok.sort(key=lambda e: e["change_pct"], reverse=True)
    for i, e in enumerate(ok):
        e["rank"] = i + 1
    top1 = None
    if ok:
        t = ok[0]
        top1 = {"name": t["name"], "change_pct": t["change_pct"]}
        for k in ("leader", "leader_code"):
            if t.get(k):
                top1[k] = t[k]
    return {"source": source, "note": note, "sectors": ok, "top1": top1,
            "ok": bool(ok)}


def collect_sectors(status_map, quotes_groups):
    markets = {}

    # A-share industry + concept boards (Eastmoney). The push2 mirrors
    # drop connections intermittently from some egresses, so the whole
    # block gets one extra attempt after a pause.
    t0 = time.time()
    try:
        fields = "f12,f14,f3,f6,f62,f128,f140,f141"
        try:
            top, host = em_clist("m:90+t:2", "f3", 30, po=1, fields=fields)
            bottom, _ = em_clist("m:90+t:2", "f3", 10, po=0, fields=fields)
        except Exception:
            time.sleep(5)
            top, host = em_clist("m:90+t:2", "f3", 30, po=1, fields=fields)
            bottom, _ = em_clist("m:90+t:2", "f3", 10, po=0, fields=fields)
        seen, ents = set(), []
        for d in top + bottom:
            if d["f12"] in seen:
                continue
            seen.add(d["f12"])
            ents.append({"name": d.get("f14"), "code": d.get("f12"),
                         "change_pct": fnum(d.get("f3")),
                         "turnover": fnum(d.get("f6")),
                         "main_net_inflow": fnum(d.get("f62")),
                         "leader": d.get("f128"), "leader_code": d.get("f140")})
        blk = sector_block(ents, f"东方财富行业板块（{host}）")
        try:
            ctop, _ = em_clist("m:90+t:3", "f3", 30, po=1, fields=fields)
            cbottom, _ = em_clist("m:90+t:3", "f3", 10, po=0, fields=fields)
            seen, cents = set(), []
            for d in ctop + cbottom:
                if d["f12"] in seen:
                    continue
                seen.add(d["f12"])
                cents.append({"name": d.get("f14"), "code": d.get("f12"),
                              "change_pct": fnum(d.get("f3")),
                              "turnover": fnum(d.get("f6")),
                              "main_net_inflow": fnum(d.get("f62")),
                              "leader": d.get("f128"), "leader_code": d.get("f140")})
            blk["concept_sectors"] = sector_block(cents, f"东方财富概念板块（{host}）")["sectors"]
            blk["concept_top1"] = sector_block(cents, "")["top1"]
        except Exception:
            blk["concept_sectors"] = []
        markets["A股"] = blk
        status_map["em_sectors"] = {"name": "东方财富板块 clist", "ok": True,
                                    "count": len(ents), "error": "",
                                    "seconds": round(time.time() - t0, 2)}
    except Exception as e:
        markets["A股"] = sector_block([], "东方财富板块 clist", note=f"failed: {e}"[:200])
        status_map["em_sectors"] = {"name": "东方财富板块 clist", "ok": False, "count": 0,
                                    "error": f"{type(e).__name__}: {e}"[:300],
                                    "seconds": round(time.time() - t0, 2)}

    # US sector SPDR ETFs via Sina gb_
    t0 = time.time()
    etfs = [("gb_xlk", "科技"), ("gb_xlf", "金融"), ("gb_xle", "能源"),
            ("gb_xlv", "医疗健康"), ("gb_xly", "可选消费"), ("gb_xlp", "必需消费"),
            ("gb_xli", "工业"), ("gb_xlb", "原材料"), ("gb_xlu", "公用事业"),
            ("gb_xlre", "房地产"), ("gb_xlc", "通信服务")]
    try:
        d = sina_batch([c for c, _ in etfs])
        ents = []
        for code, nm in etfs:
            f = d.get(code, [])
            if len(f) >= 3:
                ents.append({"name": nm, "symbol": code[3:].upper(),
                             "raw_name": f[0], "price": fnum(f[1]),
                             "change_pct": fnum(f[2])})
        markets["美股"] = sector_block(ents, "新浪行情 SPDR 板块 ETF（Select Sector SPDR）")
        status_map["sina_us_sectors"] = {"name": "新浪 SPDR 板块 ETF", "ok": bool(ents),
                                         "count": len(ents), "error": "",
                                         "seconds": round(time.time() - t0, 2)}
    except Exception as e:
        markets["美股"] = sector_block([], "新浪行情 SPDR 板块 ETF", note=f"failed: {e}"[:200])
        status_map["sina_us_sectors"] = {"name": "新浪 SPDR 板块 ETF", "ok": False, "count": 0,
                                         "error": f"{type(e).__name__}: {e}"[:300],
                                         "seconds": round(time.time() - t0, 2)}

    # HK / JP-KR / EU: index proxies (no free sector feed found), labelled
    def proxy_entries(group_names, group_key):
        return [{"name": q["name"], "change_pct": q["change_pct"], "price": q["price"],
                 "proxy_for": group_key}
                for q in quotes_groups.get(group_key, []) if q["ok"]]
    markets["港股"] = sector_block(
        proxy_entries(None, "港台日韩")[:2] +
        [{"name": q["name"], "change_pct": q["change_pct"], "price": q["price"], "proxy_for": "港股"}
         for q in quotes_groups.get("港台日韩", []) if q["ok"] and "恒生" in q["name"]],
        "新浪行情恒生系列指数",
        note="港股无轻量公开行业板块源；以恒生/恒生科技/国企/红筹指数涨跌代理板块热度，口径为指数代理、非行业板块")
    # rebuild HK proxies cleanly (dedupe by name)
    hk_seen, hk_ents = set(), []
    for q in quotes_groups.get("港台日韩", []):
        if q["ok"] and q["name"] in ("恒生指数", "恒生科技指数") and q["name"] not in hk_seen:
            hk_seen.add(q["name"])
            hk_ents.append({"name": q["name"], "change_pct": q["change_pct"],
                            "price": q["price"], "proxy_for": "港股"})
    try:
        d = sina_batch(["hkHSCEI", "hkHSCCI"])
        for code, nm in [("hkHSCEI", "恒生中国企业指数"), ("hkHSCCI", "恒生香港中资企业指数")]:
            f = d.get(code, [])
            if len(f) >= 19:
                hk_ents.append({"name": nm, "change_pct": fnum(f[8]),
                                "price": fnum(f[6]), "proxy_for": "港股"})
    except Exception:
        pass
    markets["港股"] = sector_block(hk_ents, "新浪行情恒生系列指数",
                                   note="港股无轻量公开行业板块源；以恒生系列宽基/主题指数涨跌代理，口径为指数代理、非行业板块")

    jpkr = [{"name": q["name"], "change_pct": q["change_pct"], "price": q["price"],
             "proxy_for": "日韩"}
            for q in quotes_groups.get("港台日韩", [])
            if q["ok"] and q["name"] in ("日经225", "TOPIX", "KOSPI")]
    markets["日韩"] = sector_block(jpkr, "新浪行情/Yahoo（指数代理）",
                                   note="日韩无轻量公开行业板块源；以日经225/TOPIX（ETF代理）/KOSPI 宽基涨跌代理，口径为指数代理、非行业板块")
    eu = [{"name": q["name"], "change_pct": q["change_pct"], "price": q["price"],
           "proxy_for": "欧洲"}
          for q in quotes_groups.get("欧洲", []) if q["ok"]]
    markets["欧洲"] = sector_block(eu, "新浪行情/Yahoo（指数代理）",
                                   note="欧洲无轻量公开行业板块源；以国家宽基与斯托克宽基涨跌代理，口径为指数代理、非行业板块")

    # Crypto categories (CoinGecko)
    t0 = time.time()
    try:
        cats = fetch_json("https://api.coingecko.com/api/v3/coins/categories")
        cats = [c for c in cats if c.get("market_cap")]
        cats.sort(key=lambda c: c["market_cap"], reverse=True)
        ents = [{"name": c.get("name"), "id": c.get("id"),
                 "change_pct": round(c["market_cap_change_24h"], 2)
                 if c.get("market_cap_change_24h") is not None else None,
                 "market_cap": c.get("market_cap"),
                 "top_coins": c.get("top_3_coins_id")}
                for c in cats[:25]]
        blk = sector_block(ents, "CoinGecko /coins/categories（市值前25分类，24h市值涨跌）")
        # Wind pick among the 10 largest categories only: small/odd
        # categories show composition-change spikes (e.g. +130%) that are
        # not a tradable "wind". Full list stays in sectors[].
        big = sorted([e for e in ents if e.get("change_pct") is not None],
                     key=lambda e: e.get("market_cap") or 0, reverse=True)[:10]
        if big:
            t = max(big, key=lambda e: e["change_pct"])
            blk["top1"] = {"name": t["name"], "change_pct": t["change_pct"],
                           "note": "市值前10分类中涨幅第一（全分类原始榜见 sectors）"}
        markets["加密货币"] = blk
        status_map["coingecko_categories"] = {"name": "CoinGecko 板块分类", "ok": bool(ents),
                                              "count": len(ents), "error": "",
                                              "seconds": round(time.time() - t0, 2)}
    except Exception as e:
        markets["加密货币"] = sector_block([], "CoinGecko /coins/categories", note=f"failed: {e}"[:200])
        status_map["coingecko_categories"] = {"name": "CoinGecko 板块分类", "ok": False, "count": 0,
                                              "error": f"{type(e).__name__}: {e}"[:300],
                                              "seconds": round(time.time() - t0, 2)}

    # Commodities: varieties as sectors
    comm = [{"name": q["name"], "change_pct": q["change_pct"], "price": q["price"]}
            for q in quotes_groups.get("大宗商品", []) if q["ok"]]
    markets["大宗商品"] = sector_block(comm, "新浪期货行情/Yahoo（分品种涨跌）",
                                       note="商品无统一板块榜；以分品种期货涨跌充当板块榜")
    return markets


# ---------------- hot pool ----------------

def collect_hotpool(status_map):
    pool = {}

    # A-share: Eastmoney popularity rank + Sina quotes
    t0 = time.time()
    try:
        d = fetch_json_post("https://emappdata.eastmoney.com/stockrank/getAllCurrentList",
                            {"appId": "appId01", "globalId": "786e4c21-70dc-435a-93bb-38",
                             "pageNo": 1, "pageSize": 100})
        rows = d.get("data") or []
        codes = [r["sc"].lower() for r in rows]
        q = sina_chunks(codes)
        ents = []
        for r in rows:
            code = r["sc"].lower()
            f = q.get(code, [])
            name, price, chg = "", None, None
            if len(f) >= 32:
                name = f[0]
                prev, last = fnum(f[2]), fnum(f[3])
                price, chg = last, pct(last, prev)
            ents.append({"code": r["sc"], "name": name, "market": "A股",
                         "price": price, "change_pct": chg,
                         "heat": {"rank": r.get("rk"), "rank_change": r.get("rc"),
                                  "prev_rank": r.get("hisRc")},
                         "source": "东方财富人气榜 + 新浪行情"})
        pool["A股"] = ents
        status_map["em_hotrank"] = {"name": "东方财富人气榜", "ok": bool(ents),
                                    "count": len(ents), "error": "",
                                    "seconds": round(time.time() - t0, 2)}
    except Exception as e:
        pool["A股"] = []
        status_map["em_hotrank"] = {"name": "东方财富人气榜", "ok": False, "count": 0,
                                    "error": f"{type(e).__name__}: {e}"[:300],
                                    "seconds": round(time.time() - t0, 2)}

    # US: Stocktwits trending + ApeWisdom, prices via Sina gb_
    t0 = time.time()
    try:
        merged = {}
        try:
            d = fetch_json("https://api.stocktwits.com/api/2/trending/symbols.json")
            for i, s in enumerate(d.get("symbols", [])[:30]):
                sym = s.get("symbol", "")
                if sym:
                    merged[sym] = {"code": sym, "name": s.get("title", ""), "market": "美股",
                                   "heat": {"stocktwits_rank": i + 1,
                                            "watchlist_count": s.get("watchlist_count")},
                                   "source": "Stocktwits Trending"}
        except Exception:
            pass
        try:
            d = fetch_json("https://apewisdom.io/api/v1.0/filter/all-stocks/page/1")
            for e in d.get("results", [])[:30]:
                sym = e.get("ticker", "")
                if not sym:
                    continue
                if sym in merged:
                    merged[sym]["heat"]["apewisdom_rank"] = e.get("rank")
                    merged[sym]["heat"]["reddit_mentions"] = e.get("mentions")
                    merged[sym]["source"] += " + ApeWisdom"
                else:
                    merged[sym] = {"code": sym, "name": e.get("name", ""), "market": "美股",
                                   "heat": {"apewisdom_rank": e.get("rank"),
                                            "reddit_mentions": e.get("mentions")},
                                   "source": "ApeWisdom（Reddit 提及）"}
        except Exception:
            pass
        syms = list(merged)[:45]
        q = sina_chunks(["gb_" + s.lower() for s in syms])
        for s in syms:
            f = q.get("gb_" + s.lower(), [])
            if len(f) >= 3:
                merged[s]["price"] = fnum(f[1])
                merged[s]["change_pct"] = fnum(f[2])
            else:
                merged[s]["price"] = None
                merged[s]["change_pct"] = None
        ents = sorted(merged.values(),
                      key=lambda e: e["heat"].get("stocktwits_rank") or 999)
        pool["美股"] = ents
        status_map["us_hotpool"] = {"name": "Stocktwits/ApeWisdom 热度池", "ok": bool(ents),
                                    "count": len(ents), "error": "",
                                    "seconds": round(time.time() - t0, 2)}
    except Exception as e:
        pool["美股"] = []
        status_map["us_hotpool"] = {"name": "Stocktwits/ApeWisdom 热度池", "ok": False, "count": 0,
                                    "error": f"{type(e).__name__}: {e}"[:300],
                                    "seconds": round(time.time() - t0, 2)}

    # Crypto: CoinGecko trending (price + 24h change included)
    t0 = time.time()
    try:
        d = fetch_json("https://api.coingecko.com/api/v3/search/trending")
        ents = []
        for i, c in enumerate(d.get("coins", [])[:15]):
            it = c.get("item", {})
            data = it.get("data", {}) or {}
            chg = None
            try:
                chg = round(data["price_change_percentage_24h"]["usd"], 2)
            except Exception:
                pass
            ents.append({"code": it.get("symbol", ""), "name": it.get("name", ""),
                         "market": "加密货币", "price": fnum(data.get("price")),
                         "change_pct": chg,
                         "heat": {"trending_rank": i + 1, "score": it.get("score"),
                                  "market_cap_rank": it.get("market_cap_rank")},
                         "source": "CoinGecko Trending"})
        pool["加密货币"] = ents
        status_map["cg_trending_pool"] = {"name": "CoinGecko Trending 热度池", "ok": bool(ents),
                                          "count": len(ents), "error": "",
                                          "seconds": round(time.time() - t0, 2)}
    except Exception as e:
        pool["加密货币"] = []
        status_map["cg_trending_pool"] = {"name": "CoinGecko Trending 热度池", "ok": False, "count": 0,
                                          "error": f"{type(e).__name__}: {e}"[:300],
                                          "seconds": round(time.time() - t0, 2)}

    # HK: Eastmoney HK turnover list (main-board only: code < 10000 filters warrants/CBBCs)
    t0 = time.time()
    try:
        # fs=m:116+t:6 turned out to be a derivatives-only universe in
        # testing (warrants/CBBCs); plain m:116 is the full HK stock
        # universe. Code <10000 additionally drops any derivative rows.
        ents, host = [], ""
        for pn in range(1, 4):
            diff, host = em_clist("m:116", "f6", 100, po=1,
                                  fields="f12,f14,f2,f3,f6", pn=pn)
            for d in diff:
                try:
                    if int(d["f12"]) >= 10000:
                        continue
                except (TypeError, ValueError):
                    continue
                ents.append({"code": d.get("f12"), "name": d.get("f14"), "market": "港股",
                             "price": fnum(d.get("f2")), "change_pct": fnum(d.get("f3")),
                             "heat": {"turnover": fnum(d.get("f6"))},
                             "source": f"东方财富港股成交额榜（{host}，成交额口径、非人气榜）"})
                if len(ents) >= 30:
                    break
            if len(ents) >= 30 or len(diff) < 100:
                break
        pool["港股"] = ents
        status_map["em_hk_pool"] = {"name": "东方财富港股成交额榜", "ok": bool(ents),
                                    "count": len(ents), "error": "",
                                    "seconds": round(time.time() - t0, 2)}
    except Exception as e:
        pool["港股"] = []
        status_map["em_hk_pool"] = {"name": "东方财富港股成交额榜", "ok": False, "count": 0,
                                    "error": f"{type(e).__name__}: {e}"[:300],
                                    "seconds": round(time.time() - t0, 2)}
    return pool


# ---------------- main ----------------

def write_payload(name, payload):
    DATA_DIR.mkdir(parents=True, exist_ok=True)
    text = json.dumps(payload, ensure_ascii=False, indent=1)
    (DATA_DIR / name).write_text(text, encoding="utf-8")
    return len(text.encode())


def main():
    started = time.time()
    now_utc = datetime.now(timezone.utc)
    bj = now_utc.astimezone(timezone(timedelta(hours=8)))
    base = {"generated_at": now_utc.isoformat(), "generated_at_beijing": bj.isoformat()}

    q_status = {}
    groups = collect_quotes(q_status)
    flat = [e for g in groups.values() for e in g]
    qp = dict(base, collector_seconds=round(time.time() - started, 2),
              source_status=q_status, groups=groups, quotes=flat)
    n = write_payload("quotes.json", qp)
    ok = sum(1 for e in flat if e["ok"])
    print(f"quotes: {ok}/{len(flat)} ok | bytes {n}")
    for e in flat:
        print(f"  {'OK ' if e['ok'] else 'FAIL'} {e['group']} {e['name']}: "
              f"{e['price']} {e['change_pct']} [{e['source']}] {e.get('error', '')}")

    s_status = {}
    markets = collect_sectors(s_status, groups)
    sp = dict(base, collector_seconds=round(time.time() - started, 2),
              source_status=s_status, markets=markets)
    n = write_payload("sectors.json", sp)
    print(f"sectors: bytes {n}")
    for m, blk in markets.items():
        t1 = blk["top1"] or {}
        print(f"  {m}: {len(blk['sectors'])} sectors | top1 {t1.get('name')} {t1.get('change_pct')}")

    h_status = {}
    pool = collect_hotpool(h_status)
    hp = dict(base, collector_seconds=round(time.time() - started, 2),
              source_status=h_status, markets=pool)
    n = write_payload("hotpool.json", hp)
    print(f"hotpool: bytes {n}")
    for m, ents in pool.items():
        print(f"  {m}: {len(ents)} entries")
    print(f"total {round(time.time() - started, 2)}s")
    return 0


if __name__ == "__main__":
    sys.exit(main())
