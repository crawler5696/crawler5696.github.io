#!/usr/bin/env python3
from __future__ import annotations

import argparse
import json
import os
import re
import sys
import time
import urllib.parse
import urllib.request
import xml.etree.ElementTree as ET
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime, timedelta, timezone

HERE = os.path.dirname(os.path.abspath(__file__))
SITE = os.path.dirname(HERE)                       
DATA = os.path.join(SITE, "data")
OUT = os.path.join(DATA, "day125.json")
CACHE = os.path.join(os.path.dirname(os.path.dirname(SITE)), "brain", "cache")
MASTER = os.path.join(CACHE, "calendar_plain.json")
RADAR_MASTER = os.path.join(CACHE, "radar_plain.json")
PINK_LISTS = (os.path.join(CACHE, "pink_today_hotbar.json"),
              os.path.join(CACHE, "pink_today_pick.json"),
              os.path.join(CACHE, "pink_today_popup.json"))
MONTHLY_PLAIN = os.path.join(CACHE, "monthly_plain.json")
CWAIT_PLAIN = os.path.join(CACHE, "radar_c_wait.json")
HOTBAR_CODES = os.path.join(CACHE, "hotbar_codes.json")
KST = timezone(timedelta(hours=9))
UA = {"User-Agent": "Mozilla/5.0 (iPhone; CPU iPhone OS 17_0 like Mac OS X) AppleWebKit/605.1.15"}

WEEK_KEEP = 52        
WEEK_FETCH = 300      
MONTH_KEEP = 30       
MONTH_START = "20130101"   

KR_HOLIDAYS = {
    '2026-01-01', '2026-02-16', '2026-02-17', '2026-02-18', '2026-03-02',
    '2026-05-01', '2026-05-05', '2026-05-25', '2026-06-03', '2026-06-06',
    '2026-08-17', '2026-09-24', '2026-09-25', '2026-09-26', '2026-10-05',
    '2026-10-09', '2026-12-25',
    '2027-01-01', '2027-02-08', '2027-02-09', '2027-03-01', '2027-05-03',
    '2027-05-05', '2027-05-13', '2027-06-07', '2027-08-16', '2027-09-14',
    '2027-09-15', '2027-09-16', '2027-10-04', '2027-10-11', '2027-12-27',
}

def expected_bar_date(now=None) -> str:
    now = now or datetime.now(KST)
    d = now.date()
    if now.strftime("%H:%M") < "09:00":
        d -= timedelta(days=1)
    while d.weekday() >= 5 or d.isoformat() in KR_HOLIDAYS:
        d -= timedelta(days=1)
    return d.isoformat()

def is_after_close(now=None) -> bool:
    now = now or datetime.now(KST)
    return now.strftime("%H:%M") >= "15:35"

def jload(name):
    try:
        with open(os.path.join(DATA, name), encoding="utf-8") as f:
            return json.load(f)
    except Exception:
        return {}

def jload_radar():
    d = jload("radar.json")
    if isinstance(d, dict) and not d.get("enc") and d.get("tiers"):
        return d
    try:
        with open(RADAR_MASTER, encoding="utf-8") as f:
            m = json.load(f)
        if isinstance(m, dict) and m.get("tiers"):
            return m
    except Exception:
        pass
    return {}

def jload_calendar():
    d = jload("calendar.json")
    if isinstance(d, dict) and not d.get("enc") and d.get("months"):
        return d
    try:
        with open(MASTER, encoding="utf-8") as f:
            m = json.load(f)
        if isinstance(m, dict) and m.get("months"):
            return m
    except Exception:
        pass
    return {"months": []}

def pink_codes(cal: dict) -> list[tuple[str, str]]:
    out: list[tuple[str, str]] = []
    seen: set[str] = set()

    def add(code, name=""):
        c = str(code or "").strip().upper()
        if len(c) == 6 and all(ch.isdigit() or ch in "ABCDEFGHIJKLMNOPQRSTUVWXYZ" for ch in c) and c not in seen:
            seen.add(c)
            out.append((c, str(name or "").strip()))

    ps = cal.get("pink_stocks")
    if isinstance(ps, list):
        for s in ps:
            if isinstance(s, dict):
                add(s.get("code"), s.get("name"))
            elif isinstance(s, (list, tuple)) and s:
                add(s[0], s[1] if len(s) > 1 else "")
            else:
                add(s)
    for m in cal.get("months") or []:
        for t in m.get("themes") or []:
            for s in t.get("stocks") or []:
                if s.get("pinkArrow"):
                    add(s.get("code"), s.get("name"))

    for path in PINK_LISTS:
        try:
            with open(path, encoding="utf-8") as f:
                doc = json.load(f)
        except Exception:
            continue
        for s in (doc.get("stocks") or []):
            if isinstance(s, dict):
                add(s.get("code"), s.get("name"))
    return out

def plain_doc(path: str) -> dict:
    try:
        with open(path, encoding="utf-8") as f:
            d = json.load(f)
        return d if isinstance(d, dict) else {}
    except Exception:
        return {}

def wanted_codes() -> tuple[list[str], dict[str, str], list[str]]:
    codes: list[str] = []
    names: dict[str, str] = {}

    def add(code, name=""):
        c = str(code or "").strip().upper()
        if len(c) != 6 or not all(ch.isdigit() or ch in "ABCDEFGHIJKLMNOPQRSTUVWXYZ" for ch in c):
            return
        if c not in names:
            codes.append(c)
        if name:
            names.setdefault(c, str(name).strip())

    cal = jload_calendar()
    for code, name in pink_codes(cal):
        add(code, name)
    for m in cal.get("months") or []:
        for t in m.get("themes") or []:
            for s in t.get("stocks") or []:
                add(s.get("code"), s.get("name"))

    news = jload("news.json")
    for it in ((news.get("upper_limits") or {}).get("items") or []):
        add(it.get("code"), it.get("name"))

    radar = jload_radar()
    for t in radar.get("tiers") or []:
        for s in t.get("stocks") or []:
            add(s.get("code"), s.get("name"))
    for m in ((radar.get("pre_signals") or {}).get("months") or []):
        for s in (m.get("items") or []):
            if isinstance(s, dict):
                add(s.get("code"), s.get("name"))
    # 화면 목록에 새로 올라온 종목도 125봉이 있어야 줄을 눌러 차트가 열린다.
    for s in (((radar.get("pre_signals") or {}).get("rebound_track") or {}).get("items") or []):
        if isinstance(s, dict):
            add(s.get("code"), s.get("name"))
    for s in ((radar.get("cwait") or {}).get("stocks") or []):
        if isinstance(s, dict):
            add(s.get("code"), s.get("name"))
    cw_plain = plain_doc(CWAIT_PLAIN)
    for s in (cw_plain.get("stocks") or []):
        if isinstance(s, dict):
            add(s.get("code"), s.get("name"))
    for x in radar.get("news_links") or []:
        for s in x.get("stocks") or []:
            add(s.get("code"), s.get("name"))
    nt = jload("news_themes.json")
    for x in nt.get("news_links") or []:
        for s in x.get("stocks") or []:
            add(s.get("code"), s.get("name"))
    mp = plain_doc(MONTHLY_PLAIN)
    for s in (mp.get("stocks") or []):
        if isinstance(s, dict):
            add(s.get("code"), s.get("name"))
    hb = plain_doc(HOTBAR_CODES)
    for s in (hb.get("stocks") or []):
        if isinstance(s, dict):
            add(s.get("code"), s.get("name"))

    by_name = {v: k for k, v in names.items() if v}
    loose: list[str] = []
    for key in ("flash", "issues", "articles"):
        for a in news.get(key) or []:
            for nm in a.get("leaders") or []:
                nm = str(nm).strip()
                if not nm:
                    continue
                c = by_name.get(nm)
                if c:
                    add(c, nm)
                elif nm not in loose:
                    loose.append(nm)
    return codes, names, loose

ALIAS = {"네이버": "NAVER", "포스코": "POSCO홀딩스", "엘지": "LG", "에스케이": "SK"}
CODE_FIX = {"LIG넥스원": ("079550", "LIG디펜스앤에어로스페이스")}

def resolve_names(names: list[str], workers: int = 8) -> dict[str, str]:
    out: dict[str, str] = {}

    def one(nm):
        want = ALIAS.get(nm, nm)
        url = "https://ac.stock.naver.com/ac?q=%s&target=stock" % urllib.parse.quote(want)
        try:
            req = urllib.request.Request(url, headers=UA)
            with urllib.request.urlopen(req, timeout=8) as resp:
                j = json.loads(resp.read().decode("utf-8", errors="replace"))
            for it in (j.get("items") or []):
                code, name = str(it.get("code") or ""), str(it.get("name") or "").strip()
                if name == want and code.isdigit() and len(code) == 6:
                    return nm, code
        except Exception:
            pass
        return nm, ""

    if not names:
        return out
    with ThreadPoolExecutor(max_workers=workers) as ex:
        for nm, code in ex.map(one, names):
            if code:
                out[nm] = code
    return out

def ma_series(closes: list[float], n: int) -> list:
    out: list = []
    run = 0.0
    for i, v in enumerate(closes):
        run += float(v or 0)
        if i >= n:
            run -= float(closes[i - n] or 0)
        out.append(int(round(run / n)) if i >= n - 1 else None)
    return out

def _norm_date(d: str) -> str:
    return "%s-%s-%s" % (d[:4], d[4:6], d[6:8])

def fetch_bars(code: str, timeframe: str = "day", count: int = 130):
    url = ("https://fchart.stock.naver.com/sise.nhn?symbol=%s&timeframe=%s&count=%d&requestType=0"
           % (code, timeframe, count))
    for attempt in range(3):
        try:
            req = urllib.request.Request(url, headers=UA)
            with urllib.request.urlopen(req, timeout=10) as resp:
                raw = resp.read().decode("euc-kr", errors="replace")
            root = ET.fromstring(raw)
            rows = []
            for item in root.findall(".//item"):
                p = item.attrib.get("data", "").split("|")
                if len(p) < 6 or "null" in p[1:5]:
                    continue
                d = p[0]
                try:
                    rows.append([_norm_date(d),
                                 float(p[1]), float(p[2]), float(p[3]), float(p[4]), float(p[5])])
                except ValueError:
                    continue
            rows = [r for r in rows if min(r[1:5]) > 0]
            if rows:
                return rows
        except Exception:
            time.sleep(0.3 * (attempt + 1))
    return []

_MONTH_RX = re.compile(r'\["(\d{8})"\s*,\s*([\d.]+)\s*,\s*([\d.]+)\s*,\s*([\d.]+)\s*,\s*([\d.]+)\s*,\s*([\d.]+)')

def fetch_month_long(code: str, start: str = MONTH_START):
    end = datetime.now(KST).strftime("%Y%m%d")
    url = ("https://api.finance.naver.com/siseJson.naver?symbol=%s&requestType=1"
           "&startTime=%s&endTime=%s&timeframe=month" % (code, start, end))
    for attempt in range(3):
        try:
            req = urllib.request.Request(url, headers=UA)
            with urllib.request.urlopen(req, timeout=10) as resp:
                raw = resp.read().decode("euc-kr", errors="replace")
            rows = [[_norm_date(d), float(o), float(h), float(l), float(c), float(v)]
                    for d, o, h, l, c, v in _MONTH_RX.findall(raw)]
            rows = [r for r in rows if min(r[1:5]) > 0]
            if rows:
                return rows
        except Exception:
            time.sleep(0.3 * (attempt + 1))
    return []

def tf_pack(rows: list[list], keep: int):
    rows = sorted([r for r in rows if r], key=lambda r: r[0])
    if len(rows) < 2:
        return None
    cut = rows[-keep:]
    return {
        "d": [int(r[0][2:4] + r[0][5:7] + r[0][8:10]) for r in cut],
        "b": [[int(round(r[1])), int(round(r[2])), int(round(r[3])),
               int(round(r[4])), int(round(r[5]))] for r in cut],
    }

def fetch_one(code: str, day_count: int, with_tf: bool = True):
    day = fetch_bars(code, "day", day_count)
    if not with_tf:
        return code, day, [], []
    week = fetch_bars(code, "week", WEEK_FETCH)
    month = fetch_month_long(code) or fetch_bars(code, "month", 160)
    return code, day, week, month

def encode(stock_rows: dict[str, list[list]], names: dict[str, str], days: int,
           week_rows: dict[str, list[list]] | None = None,
           month_rows: dict[str, list[list]] | None = None) -> dict:
    week_rows = week_rows or {}
    month_rows = month_rows or {}
    cut: dict[str, list[list]] = {}
    for c, rows in stock_rows.items():
        rows = sorted(rows, key=lambda r: r[0])[-days:]
        if len(rows) >= 20:
            cut[c] = rows
    axis = sorted({r[0] for rows in cut.values() for r in rows})
    at = {d: i for i, d in enumerate(axis)}
    stocks = {}
    for c, rows in cut.items():
        bars = [[int(round(r[1])), int(round(r[2])), int(round(r[3])),
                 int(round(r[4])), int(round(r[5]))] for r in rows]
        idx = [at[r[0]] for r in rows]
        rec = {"n": names.get(c, c), "b": bars}
        if idx == list(range(idx[0], idx[0] + len(idx))):
            rec["o0"] = idx[0]                      
        else:
            rec["x"] = idx
        w = tf_pack(week_rows.get(c) or [], WEEK_KEEP)
        if w:
            rec["w"] = w
        m = tf_pack(month_rows.get(c) or [], MONTH_KEEP)
        if m:
            rec["m"] = m
        stocks[c] = rec
    return {"dates": [int(d[2:4] + d[5:7] + d[8:10]) for d in axis], "stocks": stocks, "days": days}

def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--days", type=int, default=260)
    ap.add_argument("--workers", type=int, default=16)
    ap.add_argument("--count", type=int, default=0, help="받아올 일봉 수(기본 days+240, 최소 420)")
    ap.add_argument("--min-age-min", type=int, default=0)
    ap.add_argument("--max-codes", type=int, default=0)
    ap.add_argument("--out", default="", help="다른 파일로 저장(시험용) — 기본은 data/day125.json")
    ap.add_argument("--tf-age-min", type=int, default=360,
                    help="이 분 안에 만든 자료면 주봉·월봉은 다시 받지 않고 지난 봉을 그대로 쓴다(기본 360)")
    args = ap.parse_args()
    count = args.count or max(args.days + 240, 420)
    out_path = args.out or OUT

    old = {}
    try:
        with open(out_path, encoding="utf-8") as f:
            old = json.load(f)
    except Exception:
        old = {}
    codes, names, loose = wanted_codes()
    alias: dict[str, str] = {}
    if loose and not args.max_codes:
        got = resolve_names(loose)
        for nm, c in got.items():
            if c not in names:
                names[c] = nm
                codes.append(c)
            alias[nm] = c
        for nm, (c, official) in CODE_FIX.items():      
            if nm in loose:
                if c not in names:
                    codes.append(c)
                names.setdefault(c, official)
                alias[nm] = c
    if args.max_codes:
        codes = codes[:args.max_codes]
    if not codes:
        print("공개 화면에 종목이 없습니다 — data/*.json 을 확인하세요", file=sys.stderr)
        return

    only: list[str] = []
    now = datetime.now(KST)
    want = expected_bar_date(now)
    as_of_old = str(old.get("as_of") or "")
    full_at = str(old.get("full_at") or old.get("generated_at") or "")
    if args.min_age_min and old.get("generated_at"):
        try:
            age = (now - datetime.fromisoformat(full_at)).total_seconds() / 60
            have = old.get("stocks") or {}
            missing_today = as_of_old < want
            need_final = (want == now.date().isoformat() and is_after_close(now)
                          and str(old.get("final_of") or "") != want)
            session_running = (want == now.date().isoformat() and not is_after_close(now))
            window = args.min_age_min
            if session_running:
                window = min(window, 60)
            stale = missing_today or need_final or age >= window or int(old.get("days") or 0) != args.days
            if stale:
                why = ("오늘 봉 없음" if missing_today else
                       ("장마감 뒤 최종 봉 없음" if need_final else "%d분 지남" % int(age)))
                print("· 일봉 125봉 전체 갱신 — %s (자료 %s · 목표 %s)" % (why, as_of_old or "없음", want),
                      flush=True)
                only = []
            else:
                only = [c for c in codes if c not in have]
                if not only:
                    nm_old = old.get("names") or {}
                    fresh_alias = {nm: c for nm, c in alias.items()
                                   if c in have and nm not in nm_old}
                    if fresh_alias:
                        old["names"] = dict(nm_old, **fresh_alias)
                        tmp0 = out_path + ".tmp"
                        with open(tmp0, "w", encoding="utf-8") as f:
                            json.dump(old, f, ensure_ascii=False, separators=(",", ":"))
                        os.replace(tmp0, out_path)
                        print("옛 상호 이름표 %d개만 더했습니다 — %s" % (len(fresh_alias), " ".join(fresh_alias)), flush=True)
                    print("일봉 125봉 자료가 %d분 전 자료라 건너뜁니다 (%s)" % (int(age), full_at))
                    return
                print("일봉 125봉 자료가 %d분 전이지만, 화면에 새로 뜬 종목 %d개만 이어받습니다 — %s"
                      % (int(age), len(only), " ".join(only[:8])), flush=True)
        except Exception:
            pass

    t0 = time.time()
    tf_age = 10 ** 9
    if old.get("generated_at"):
        try:
            tf_age = (datetime.now(KST) - datetime.fromisoformat(old["generated_at"])).total_seconds() / 60
        except Exception:
            pass
    old_stocks0 = old.get("stocks") or {}

    final_round = as_of_old < want or (want == now.date().isoformat() and is_after_close(now)
                                       and str(old.get("final_of") or "") != want)

    def need_tf(c: str) -> bool:
        o = old_stocks0.get(c) or {}
        return final_round or tf_age >= args.tf_age_min or not (o.get("w") and o.get("m"))

    got: dict[str, list[list]] = {}
    got_w: dict[str, list[list]] = {}
    got_m: dict[str, list[list]] = {}
    miss: list[str] = []
    tf_n = 0

    def run(batch: list[str], workers: int):
        nonlocal tf_n
        with ThreadPoolExecutor(max_workers=workers) as ex:
            for c, day, week, month in ex.map(lambda x: fetch_one(x, count, need_tf(x)), batch):
                if day:
                    got[c] = day
                else:
                    miss.append(c)
                if week:
                    got_w[c] = week
                    tf_n += 1
                if month:
                    got_m[c] = month

    run(only or codes, args.workers)
    if miss:
        again = list(miss)
        miss = []
        run(again, max(4, min(8, args.workers // 2)))

    old_dates = old.get("dates") or []
    old_stocks = old.get("stocks") or {}
    merged: dict[str, list[list]] = {}
    for c in codes:
        rows = list(got.get(c) or [])
        o = old_stocks.get(c)
        if o and o.get("b"):
            seen = {r[0] for r in rows}
            idx = o.get("x") or (list(range(o.get("o0", 0), o.get("o0", 0) + len(o["b"]))))
            for k, b in enumerate(o["b"]):
                if k >= len(idx) or idx[k] >= len(old_dates):
                    continue
                n = old_dates[idx[k]]
                day = "20%02d-%02d-%02d" % (n // 10000, (n // 100) % 100, n % 100)
                if day in seen:
                    continue
                rows.append([day, b[0], b[1], b[2], b[3], b[4], b[5] if len(b) > 5 else 0])
        if rows:
            merged[c] = rows

    enc = encode(merged, names, args.days,
                 week_rows={c: (got_w.get(c) or []) for c in codes},
                 month_rows={c: (got_m.get(c) or []) for c in codes})
    if not enc["stocks"]:
        print("받은 종목이 없습니다 — 네트워크를 확인하세요", file=sys.stderr)
        sys.exit(1)

    for c, rec in enc["stocks"].items():
        o = old_stocks.get(c) or {}
        for k in ("w", "m"):
            if k not in rec and o.get(k):
                rec[k] = o[k]

    as_of = ""
    for c, rows in merged.items():
        if c in enc["stocks"]:
            as_of = max(as_of, max(r[0] for r in rows))
    doc = {
        "generated_at": datetime.now(KST).isoformat(timespec="seconds"),
        "full_at": (now.isoformat(timespec="seconds") if not only
                    else str(old.get("full_at") or old.get("generated_at") or now.isoformat(timespec="seconds"))),
        "final_of": (as_of if (as_of == expected_bar_date() and is_after_close()) else str(old.get("final_of") or "")),
        "as_of": as_of,
        "days": args.days,
        "dates": enc["dates"],
        "stocks": enc["stocks"],
        "names": {v: c for c, v in names.items() if c in enc["stocks"] and v},
    }
    for nm, c in (alias or {}).items():
        if c in enc["stocks"]:
            doc["names"][nm] = c
    tmp = out_path + ".tmp"
    with open(tmp, "w", encoding="utf-8") as f:
        json.dump(doc, f, ensure_ascii=False, separators=(",", ":"))
    os.replace(tmp, out_path)
    bars_n = sum(len(v["b"]) for v in doc["stocks"].values())
    w_n = sum(1 for v in doc["stocks"].values() if v.get("w"))
    m_n = sum(1 for v in doc["stocks"].values() if v.get("m"))
    lack = [c for c in codes if c not in doc["stocks"]]
    print("일봉 %d봉 차트 %d종목 · 봉 %d · %s · %.0f초 · %.0fKB%s"
          % (args.days, len(doc["stocks"]), bars_n, as_of, time.time() - t0,
             os.path.getsize(out_path) / 1024,
             (" · 못 받은 종목 %d(이전 봉 유지)" % len(miss)) if miss else ""), flush=True)
    print("  주봉 %d종목 · 월봉 %d종목 · 이번에 주·월봉 새로 받은 %d종목"
          % (w_n, m_n, tf_n), flush=True)
    if lack:
        print("   ⚠ 차트가 아직 안 열리는 종목 %d — %s" % (len(lack), " ".join(lack[:12])), flush=True)

if __name__ == "__main__":
    main()
