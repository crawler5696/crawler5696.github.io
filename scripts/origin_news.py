#!/usr/bin/env python3
"""해외·정부 원천 뉴스 — 공식 보도자료 RSS 를 읽어 한국어 테마에 붙인다.

한국 매체만 보면 놓치는 자리(예: 해외 기업·정부·연구기관이 먼저 낸 재료)를 메운다.
이 모듈이 실패해도 한국 뉴스 수집(collect_news.py)은 절대 죽지 않는다 — 부르는 쪽이 try/except 로 감싼다.

돌려주는 모양은 collect_news.py 의 issue 카드와 같다.
  {"id","title","summary","url","press","time","source":"origin","src":"원천",
   "theme","theme_label","tags","relevance","presses","mc"}
"""
from __future__ import annotations

import html as html_lib
import re
import time
import urllib.request
import xml.etree.ElementTree as ET
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime, timedelta, timezone
from email.utils import parsedate_to_datetime

KST = timezone(timedelta(hours=9))

UA = ("Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 "
      "(KHTML, like Gecko) Chrome/124.0.0.0 Safari/537.36")
HEADERS = {
    "User-Agent": UA,
    "Accept": "application/rss+xml,application/atom+xml,application/xml,text/xml,*/*",
    "Accept-Language": "en-US,en;q=0.9,ko;q=0.8",
}

MAX_AGE_H = 96          # 나흘 안 글만
PER_FEED = 6            # 피드마다 최대
TIMEOUT = 9
WORKERS = 8

# 실제로 200 OK 가 오는 공식 피드만 둔다(2026-12-05 확인).
FEEDS = [
    ("NVIDIA", "https://nvidianews.nvidia.com/releases.xml"),
    ("NVIDIA Blog", "https://blogs.nvidia.com/feed/"),
    ("OpenAI", "https://openai.com/news/rss.xml"),
    ("Google DeepMind", "https://deepmind.google/blog/rss.xml"),
    ("미 에너지부", "https://www.energy.gov/rss/news"),
    ("미 NIST", "https://www.nist.gov/news-events/news/rss.xml"),
    ("MIT News", "https://news.mit.edu/rss/topic/artificial-intelligence2"),
    ("MIT News", "https://news.mit.edu/rss/topic/energy"),
    ("World Nuclear News", "https://www.world-nuclear-news.org/rss"),
    ("Boston Dynamics", "https://bostondynamics.com/feed/"),
    ("삼성 뉴스룸", "https://news.samsung.com/kr/feed"),
    ("SK하이닉스", "https://news.skhynix.co.kr/rss"),
    ("Nature Biotechnology", "https://www.nature.com/nbt.rss"),
]

# 테마 사전 — collect_news.py 의 THEMES id·label 과 같은 이름을 쓴다.
# tags 는 한국어 낱말: 선별(build_track_score)이 테마 이름과 맞출 때 그대로 쓴다.
THEME_RULES = [
    ("nuclear", "원전·SMR", ["초전도", "핵융합", "원전", "SMR"], [
        r"\bnuclear\b", r"\bsmr\b", r"small modular reactor", r"\bfusion\b", r"tokamak",
        r"\bplasma\b", r"superconduct", r"\bcuprate\b", r"\buranium\b", r"\breactor\b",
        r"핵융합", r"초전도",
    ]),
    ("robot", "로봇·자율주행", ["로봇", "휴머노이드", "자율주행"], [
        r"\brobot", r"\bhumanoid", r"autonomous driving", r"self-driving", r"physical ai",
        r"boston dynamics", r"\bwaymo\b", r"\bdrone\b",
    ]),
    ("semiconductor", "반도체·AI", ["반도체", "AI", "데이터센터", "HBM"], [
        r"\bnvidia\b", r"\bgpu\b", r"\bblackwell\b", r"\bhbm\b", r"\bdram\b", r"\bnand\b",
        r"semiconductor", r"\bchip(s|maker)?\b", r"\btsmc\b", r"foundry", r"data cent",
        r"supercomput", r"\bcuda\b", r"large language model", r"\bllm\b", r"inference",
        r"\bai\b", r"\bopenai\b", r"quantum comput",
        r"반도체", r"데이터센터",
    ]),
    ("bio", "바이오·헬스케어", ["바이오", "FDA", "임상", "신약"], [
        r"\bfda\b", r"clinical trial", r"drug approval", r"biotech", r"\bvaccine\b",
        r"gene therapy", r"\bobesity\b", r"\bglp-1\b", r"oncolog", r"\bantibody\b",
        r"\bhealth", r"medical", r"pregnan", r"\bdisease\b", r"\bpatients?\b",
    ]),
    ("battery", "2차전지·에너지", ["배터리", "태양광", "수소", "ESS", "전력망"], [
        r"\bbattery\b", r"lithium", r"solid-state", r"\bsolar\b", r"\bhydrogen\b",
        r"fuel cell", r"energy storage", r"\bess\b", r"power grid", r"\bphotovoltaic\b",
        r"wind power", r"electric vehicle", r"\blng\b", r"natural gas", r"\bcoal\b",
        r"power grid", r"\bgrid\b", r"electricity", r"hydropower", r"geothermal",
    ]),
    ("defense", "방산·우주", ["방산", "우주", "위성"], [
        r"\bdefense\b", r"\bmissile\b", r"hypersonic", r"\bsatellite\b", r"space launch",
        r"launch vehicle", r"\blunar\b", r"\bnasa\b", r"\bspacex\b",
    ]),
    ("aisec", "AI·보안", ["보안", "해킹"], [
        r"cyberattack", r"ransomware", r"data breach", r"cybersecurity",
    ]),
    ("macro", "거시·환율·금리", ["금리", "물가", "관세", "유가"], [
        r"federal reserve", r"\binflation\b", r"interest rate", r"\btariff", r"oil price",
        r"\bopec\b", r"\bgdp\b", r"recession", r"treasury yield",
    ]),
    ("geopolitics", "남북·지정학", ["수출규제", "제재", "중국"], [
        r"export control", r"\bsanction", r"taiwan strait", r"\bchina\b",
    ]),
]

_TAG_RE = re.compile(r"<[^>]+>")
_WS_RE = re.compile(r"\s+")


def _clean(s: str, limit: int = 240) -> str:
    t = html_lib.unescape(_TAG_RE.sub(" ", str(s or "")))
    t = _WS_RE.sub(" ", t).strip()
    return t[:limit].strip()


def _local(tag: str) -> str:
    return tag.rsplit("}", 1)[-1].lower()


def _text(el, *names: str) -> str:
    for ch in el:
        if _local(ch.tag) in names:
            return (ch.text or "").strip()
    return ""


def _parse_time(raw: str):
    s = str(raw or "").strip()
    if not s:
        return None
    try:
        dt = parsedate_to_datetime(s)
        if dt.tzinfo is None:
            dt = dt.replace(tzinfo=timezone.utc)
        return dt.astimezone(KST)
    except Exception:
        pass
    for fmt in ("%Y-%m-%dT%H:%M:%S%z", "%Y-%m-%dT%H:%M:%SZ", "%Y-%m-%d"):
        try:
            dt = datetime.strptime(s[:len(time.strftime(fmt, time.gmtime()))] if "%z" in fmt else s, fmt)
            if dt.tzinfo is None:
                dt = dt.replace(tzinfo=timezone.utc)
            return dt.astimezone(KST)
        except Exception:
            continue
    try:
        return datetime.fromisoformat(s.replace("Z", "+00:00")).astimezone(KST)
    except Exception:
        return None


def _fetch(url: str) -> str:
    req = urllib.request.Request(url, headers=HEADERS)
    with urllib.request.urlopen(req, timeout=TIMEOUT) as r:
        if getattr(r, "status", 200) != 200:
            raise RuntimeError("HTTP %s" % r.status)
        return r.read(2_000_000).decode("utf-8", "replace")


def _link_of(el) -> str:
    """RSS <link>글자 · Atom <link href=...> 둘 다 받는다."""
    txt = _text(el, "link")
    if txt:
        return txt
    for ch in el:
        if _local(ch.tag) == "link" and (ch.get("href") or "").strip():
            return ch.get("href").strip()
    return _text(el, "guid", "id")


def _items(xml_text: str):
    try:
        root = ET.fromstring(xml_text)
    except ET.ParseError:
        cut = xml_text.rfind("</item>")          # 잘려 온 피드는 마지막 item 까지만 읽는다
        if cut < 0:
            raise
        root = ET.fromstring(xml_text[:cut + len("</item>")] + "</channel></rss>")
    out = []
    for el in root.iter():
        if _local(el.tag) not in ("item", "entry"):
            continue
        title = _clean(_text(el, "title"), 180)
        link = _link_of(el)
        desc = _clean(_text(el, "description", "summary", "encoded", "content"), 300)
        when = _text(el, "pubdate", "date", "published", "updated")
        if not title or not link:
            continue
        out.append({"title": title, "url": link.strip(), "desc": desc, "when": when})
    return out


def _match(text: str):
    low = text.lower()
    best = None
    for tid, label, tags, pats in THEME_RULES:
        hits = 0
        for p in pats:
            if re.search(p, low):
                hits += 1
        if hits and (best is None or hits > best[0]):
            best = (hits, tid, label, tags)
    return best


def _collect_feed(args):
    press, url = args
    try:
        raw = _fetch(url)
        items = _items(raw)
    except Exception as e:
        return press, [], "%s: %s" % (type(e).__name__, e)
    return press, items, ""


def collect_origin(now: datetime | None = None, limit: int = 6) -> list:
    """공식 피드 → 최근 나흘 · 테마에 걸린 글만 → 최신 순 limit 장."""
    now = now or datetime.now(KST)
    try:
        with ThreadPoolExecutor(max_workers=WORKERS) as ex:
            got = list(ex.map(_collect_feed, FEEDS))
    except Exception:
        return []

    cards, seen, feeds_ok = [], set(), 0
    for press, items, err in got:
        if err:
            continue
        feeds_ok += 1
        kept = 0
        for it in items:
            dt = _parse_time(it["when"])
            if dt is None or (now - dt) > timedelta(hours=MAX_AGE_H):
                continue
            if dt > now + timedelta(hours=6):
                continue
            m = _match(it["title"] + " " + it["desc"])
            if not m:
                continue
            if re.match(r"^(author correction|correction|erratum|retraction|editorial|correspondence|erratum)\b",
                        it["title"], re.I):
                continue
            _, tid, label, tags = m
            key = re.sub(r"[^0-9a-z가-힣]", "", it["title"].lower())[:80]
            if not key or key in seen:
                continue
            seen.add(key)
            url = it["url"]
            cards.append({
                "id": "origin:" + re.sub(r"[^0-9a-zA-Z]", "", url.split("//")[-1])[-40:],
                "title": it["title"],
                "summary": it["desc"] or it["title"],
                "url": url,
                "press": press,
                "time": dt.isoformat(timespec="seconds"),
                "source": "origin",
                "src": "원천",
                "theme": tid,
                "theme_label": label,
                "tags": tags[:3],
                "relevance": 3,
                "presses": 1,
                "mc": "",
            })
            kept += 1
            if kept >= PER_FEED:
                break

    def _score(c):
        t = c["title"].lower()
        s = 0
        if re.search(r"announc|launch|unveil|introduc|releas|partner|agree|approv|"
                     r"breakthrough|reveal|deploy|invest|expand|first|record|new ", t):
            s += 2
        if re.search(r"case study|customer|how .* uses|completes .* with|webinar|podcast|"
                     r"award|honor|correction|opinion|interview", t):
            s -= 2
        return s

    cards.sort(key=lambda c: c["time"], reverse=True)   # 최신 먼저
    cards.sort(key=lambda c: -_score(c))                # 그 안에서 '발표' 글이 앞으로(안정 정렬)
    out, per_theme, per_press = [], {}, {}
    for c in cards:                      # 한 곳·한 테마가 화면을 다 차지하지 않게 고루 담는다
        if per_press.get(c["press"], 0) >= 2 or per_theme.get(c["theme"], 0) >= 3:
            continue
        out.append(c)
        per_press[c["press"]] = per_press.get(c["press"], 0) + 1
        per_theme[c["theme"]] = per_theme.get(c["theme"], 0) + 1
        if len(out) >= max(0, limit):
            break
    if out:
        try:
            print("[origin] %d feeds OK · %d cards (limit %d)" % (feeds_ok, len(out), limit))
        except Exception:
            pass
    return out


if __name__ == "__main__":
    for c in collect_origin(limit=30):
        print(c["time"], "|", c["press"], "|", c["theme_label"], "|", c["title"])
