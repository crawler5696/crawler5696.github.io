#!/usr/bin/env python3

from __future__ import annotations

import argparse
import html as html_lib
import json
import os
import random
import re
import sys
import threading
import time
import urllib.error
import urllib.parse
import urllib.request
from concurrent.futures import ThreadPoolExecutor
from datetime import date, datetime, timedelta, timezone
from email.utils import parsedate_to_datetime

KST = timezone(timedelta(hours=9))

UA = ("Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 "
      "(KHTML, like Gecko) Chrome/124.0.0.0 Safari/537.36")
HEADERS = {
    "User-Agent": UA,
    "Accept": "text/html,application/xhtml+xml,application/xml;q=0.9,*/*;q=0.8",
    "Accept-Language": "ko-KR,ko;q=0.9,en;q=0.8",
}

SECTIONS = [
    (258, "증권", 1.00),
    (261, "산업/재계", 0.90),
    (259, "금융", 0.85),
    (262, "글로벌 경제", 0.70),
    (263, "경제 일반", 0.75),
]

CIVIC_SECTIONS = [
    (100, "정치", 0.62),
    (102, "사회", 0.55),
]

MAX_ARTICLES = 50          
ARTICLE_LIMIT = 35         
NEW_MIN = 180              
ARTICLE_FETCH_WORKERS = 3  

SECTION_DELAY = 0.8        
ARTICLE_DELAY = 0.35       
JITTER = 0.12              

FLASH_MAX = 3              
FLASH_PAGE_SIZE = 20       
FLASH_PAGES = 2            
FLASH_FRESH_MIN = 60       
FLASH_GRACE_MIN = 90       
FLASH_MIN_FRESH = 2        

THEMES = [
    ("cooling", "냉각·공조", "#8fd3ff", [
        # 2026-12-06 v225 — 냉각·공조는 '열을 잡는' 기사에서 반도체·AI보다 앞서야 한다.
        #   고유 이름(모덱서스·레녹스·플랙트)·장비 이름(칠러·CDU·액침·HVAC)에 무게를 더 둔다.
        ("냉각", 3), ("공조", 4), ("HVAC", 4), ("모덱서스", 6), ("칠러", 5), ("CDU", 4),
        ("액침", 5), ("냉동기", 3), ("열관리", 2), ("레녹스", 5), ("플랙트", 5),
        ("냉각탑", 4), ("항온수", 4), ("데이터센터 냉각", 5), ("냉각시스템", 4),
    ]),
    ("semiconductor", "반도체·AI", "#5b8cff", [
        ("반도체", 3), ("HBM", 3), ("D램", 3), ("DRAM", 3), ("낸드", 3), ("파운드리", 3),
        ("웨이퍼", 3), ("소부장", 3), ("반도체 장비", 3), ("인공지능", 3), ("AI", 1),
        ("엔비디아", 3), ("GPU", 3), ("데이터센터", 2), ("온디바이스", 3), ("CCL", 3),
        ("기판", 2), ("삼성전자", 2), ("SK하이닉스", 3), ("한미반도체", 3), ("DB하이텍", 3),
        ("리노공업", 3), ("이오테크닉스", 3), ("HPSP", 3), ("주성엔지니어링", 3),
        ("챗GPT", 2), ("LLM", 3), ("클라우드", 1), ("메모리", 2), ("시스템반도체", 3),
    ]),
    ("robot", "로봇·자율주행", "#38d6a8", [
        ("로봇", 3), ("휴머노이드", 3), ("협동로봇", 3), ("자율주행", 3), ("모빌리티", 2),
        ("드론", 3), ("UAM", 3), ("피지컬 AI", 3), ("피지컬AI", 3), ("레인보우로보틱스", 3),
        ("웨어러블", 2), ("스마트팩토리", 2), ("자동화", 2),
    ]),
    ("defense", "방산·우주", "#f0a35e", [
        ("방산", 3), ("국방", 2), ("K방산", 3), ("미사일", 3), ("무기", 2), ("잠수함", 3),
        ("전투기", 3), ("우주", 2), ("위성", 3), ("발사체", 3), ("항공우주", 3),
        ("한화에어로스페이스", 3), ("LIG넥스원", 3), ("한국항공우주", 3), ("누리호", 3),
        ("스페이스X", 3), ("스타링크", 3), ("함정", 2), ("K9", 3), ("천궁", 3),
    ]),
    ("bio", "바이오·헬스케어", "#e564b8", [
        ("바이오", 3), ("제약", 2), ("신약", 3), ("임상", 3), ("FDA", 3), ("품목허가", 3),
        ("백신", 3), ("의료", 2), ("헬스케어", 2), ("비만치료", 3), ("CDMO", 3),
        ("위탁생산", 3), ("항암", 3), ("줄기세포", 3), ("유전자", 2), ("알테오젠", 3),
        ("셀트리온", 3), ("삼성바이오로직스", 3), ("기술수출", 2), ("신약 허가", 3),
    ]),
    ("battery", "2차전지·에너지", "#8bd450", [
        ("2차전지", 3), ("이차전지", 3), ("배터리", 3), ("리튬", 3), ("양극재", 3),
        ("음극재", 3), ("분리막", 3), ("전해질", 3), ("전기차", 3), ("충전", 1),
        ("태양광", 3), ("수소", 3), ("연료전지", 3),
        ("전력", 2), ("송전", 3), ("변압기", 3), ("ESS", 3), ("에너지", 1), ("LNG", 3),
        ("유가", 2), ("정유", 3), ("전력기기", 3), ("HD현대일렉트릭", 3),
        ("LS일렉트릭", 3), ("산일전기", 3),
    ]),
    ("nuclear", "원전·SMR", "#7ce0d3", [
        ("원전", 3), ("원자력", 3), ("SMR", 3), ("핵발전", 3), ("핵융합", 3),
        ("소형모듈", 3), ("사용후핵연료", 3), ("원전 수출", 3), ("원전 건설", 3),
        ("한수원", 3), ("한전기술", 3), ("한전KPS", 2), ("우라늄", 2),
        ("두산에너빌리티", 3), ("비에이치아이", 2), ("우리기술", 2),
    ]),
    ("policy", "정책·건설", "#c9a2ff", [
        ("정부", 1), ("정책", 2), ("국회", 2), ("법안", 3), ("규제", 2), ("건설", 3),
        ("재건축", 3), ("재개발", 3), ("부동산", 2), ("세제", 3), ("감세", 3),
        ("예산", 2), ("공공", 1), ("SOC", 3), ("인프라", 2), ("국토부", 2), ("금융위", 2),
        ("공정위", 2), ("대통령", 1), ("장관", 1), ("특별법", 3), ("지원책", 2), ("육성", 2),
    ]),
    ("geopolitics", "남북·지정학", "#ff8b8b", [
        ("남북", 3), ("북한", 3), ("개성", 3), ("경협", 3), ("금강산", 3), ("대북", 3),
        ("지정학", 3), ("관세", 3), ("무역", 2), ("트럼프", 2), ("미중", 3), ("중국", 1),
        ("일본", 1), ("수출규제", 3), ("제재", 2), ("러시아", 2), ("우크라이나", 2),
        ("중동", 3), ("이스라엘", 3), ("호르무즈", 3),
    ]),
    ("macro", "거시·환율·금리", "#7fd3e8", [
        ("환율", 3), ("원달러", 3), ("금리", 3), ("연준", 3), ("한은", 3),
        ("한국은행", 3), ("물가", 3), ("CPI", 3), ("국채", 3), ("달러", 2), ("코스피", 3),
        ("코스닥", 3), ("증시", 3), ("외국인", 2), ("공매도", 3), ("MSCI", 3), ("지수", 2),
        ("채권", 3), ("기준금리", 3), ("경기", 1), ("GDP", 3), ("무역수지", 3),
        ("나스닥", 2), ("다우", 2), ("FOMC", 3), ("국제유가", 3),
    ]),
    ("earnings", "실적·공시·수급", "#f5d06b", [
        ("실적", 3), ("영업이익", 3), ("매출", 2), ("상한가", 3), ("급등", 3), ("급락", 3),
        ("공시", 3), ("유상증자", 3), ("무상증자", 3), ("M&A", 3), ("인수", 2),
        ("합병", 3), ("IPO", 3), ("상장", 2), ("자사주", 3), ("배당", 3), ("목표주가", 3),
        ("수주", 3), ("공급계약", 3), ("특허", 2), ("지분", 2), ("최대주주", 3),
        ("특징주", 3), ("테마주", 3), ("투자경고", 3), ("거래정지", 3), ("감자", 3),
        ("어닝", 3), ("컨센서스", 3), ("주가", 2), ("주주", 2),
    ]),
    ("aisec", "AI·보안", "#6fd0ff", [
        ("보안", 3), ("해킹", 3), ("악성코드", 3), ("딥페이크", 3), ("랜섬웨어", 3),
        ("부정행위", 3), ("커닝", 3), ("탐지", 2), ("생체인식", 3), ("양자암호", 3),
        ("스마트안경", 3), ("피싱", 3), ("개인정보", 2), ("영상보안", 3), ("인증", 2),
        ("위조", 2), ("CCTV", 2), ("수능", 2), ("재난문자", 2), ("시험", 1),
        ("cheating", 3), ("CSAT", 2), ("exam", 1),
    ]),
    ("disaster", "재난·안전", "#ffb27a", [
        ("지진", 3), ("태풍", 3), ("호우", 3), ("폭설", 3), ("한파", 3), ("산불", 3),
        ("홍수", 3), ("가뭄", 3), ("대피", 3), ("기상청", 3), ("재난안전", 3), ("구조", 2),
    ]),
]
THEME_LABEL = {tid: label for tid, label, _c, _k in THEMES}
THEME_COLOR = {tid: color for tid, _l, color, _k in THEMES}
THEME_KWS = {tid: kws for tid, _l, _c, kws in THEMES}

HOUR = timedelta(hours=1)

BURST_WORDS = ("속보", "긴급", "급등", "급락", "폭등", "폭락", "쇼크", "붕괴", "상한가",
               "특징주", "패닉", "경고", "날벼락", "돌파", "폭발")
STRUCT_WORDS = ("업황", "정책", "규제", "장기", "구조", "사이클", "수출", "투자 확대", "지원",
                "육성", "공급망", "법안", "예산", "시행", "로드맵", "협약", "수주", "계약",
                "연속", "업계", "산업")
GENERIC_KEYWORDS = {"주가", "종목", "시장", "기업", "투자", "공시", "테마주", "특징주",
                    "급등", "급락", "상한가"}
KEYWORD_ALIAS = {"AI": "인공지능", "피지컬AI": "피지컬 AI", "2차전지": "이차전지"}

MIN_RELEVANCE = 6

STOP_RE = re.compile(r"[\u200b\xa0]+")

_rate_lock = threading.Lock()
_rate_last = {"section": 0.0, "article": 0.0}
_rate_delay = {"article": ARTICLE_DELAY}

def _wait_turn(kind: str = "section") -> None:
    delay = _rate_delay.get(kind, SECTION_DELAY)
    with _rate_lock:
        now = time.monotonic()
        if _rate_last[kind]:
            wait = _rate_last[kind] + delay + random.uniform(0, JITTER) - now
            if wait > 0:
                time.sleep(wait)
                now = time.monotonic()
        _rate_last[kind] = now

def fetch(url: str, encoding: str = "utf-8", timeout: int = 12, retries: int = 1,
          kind: str = "section") -> str:
    last = None
    for _ in range(retries + 1):
        try:
            _wait_turn(kind)
            req = urllib.request.Request(url, headers=HEADERS)
            with urllib.request.urlopen(req, timeout=timeout) as r:
                return r.read().decode(encoding, "ignore")
        except Exception as e:  
            last = e
    raise RuntimeError(f"fetch failed: {url} ({last})")

def strip_tags(s: str) -> str:
    s = re.sub(r"<script.*?</script>", " ", s, flags=re.S | re.I)
    s = re.sub(r"<style.*?</style>", " ", s, flags=re.S | re.I)
    s = re.sub(r"<br\s*/?>", " ", s, flags=re.I)
    s = re.sub(r"<[^>]+>", " ", s)
    s = html_lib.unescape(s)
    s = STOP_RE.sub(" ", s)
    return " ".join(s.split()).strip()

def sentences(text: str):
    parts = re.split(r"(?<=[.!?。])\s+", text)
    return [p.strip() for p in parts if p.strip()]

def make_summary(text: str, limit: int = 165) -> str:
    text = " ".join(text.split())
    if not text:
        return ""
    out = ""
    for s in sentences(text):
        if out and len(out) + len(s) + 1 > limit:
            break
        out = (out + " " + s).strip()
        if len(out) >= limit * 0.55:
            break
        if len(out) >= limit:
            break
    if len(out) > limit:
        cut = out[:limit].rstrip()
        if " " in cut:
            cut = cut[: cut.rfind(" ")]
        out = cut.rstrip(" ,·-—") + "…"
    return out

CAPTION_HINT = ("하고 있다", "찍고 있다", "제공", "왼쪽부터", "사진=", "자료사진", "연합뉴스", "뉴시스")

def looks_like_caption(s: str) -> bool:
    if len(s) < 45 and any(h in s for h in CAPTION_HINT):
        return True
    return any(h in s for h in ("왼쪽부터", "사진=", "자료사진"))

def _mk(y: int, m: int, d: int):
    try:
        return datetime(y, m, d, tzinfo=KST)
    except ValueError:
        return None

def parse_kr_time(s: str, now: datetime):
    s = (s or "").strip()
    if not s:
        return None
    m = re.match(r"(\d+)\s*분\s*전", s)
    if m:
        return now - timedelta(minutes=int(m.group(1)))
    m = re.match(r"(\d+)\s*시간\s*전", s)
    if m:
        return now - timedelta(hours=int(m.group(1)))
    m = re.match(r"(\d+)\s*일\s*전", s)
    if m:
        return now - timedelta(days=int(m.group(1)))
    if s.startswith("어제"):
        return now - timedelta(days=1)
    if s.startswith("오늘") or "방금" in s:
        return now
    m = re.search(r"(\d{4})\.(\d{1,2})\.(\d{1,2})", s)
    if m:
        dt = _mk(int(m.group(1)), int(m.group(2)), int(m.group(3)))
        if dt:
            return dt
    m = re.search(r"(\d{1,2})월\s*(\d{1,2})일", s)
    if m:
        dt = _mk(now.year, int(m.group(1)), int(m.group(2)))
        if dt and dt.date() > now.date():
            dt = _mk(now.year - 1, int(m.group(1)), int(m.group(2)))
        return dt
    return None

ITEM_SPLIT = re.compile(r'<li class="sa_item')
URL_RE = re.compile(r'https://n\.news\.naver\.com/mnews/article/(\d+)/(\d+)')
TITLE_RE = re.compile(r'<strong class="sa_text_strong">(.*?)</strong>', re.S)
LEDE_RE = re.compile(r'<div class="sa_text_lede">(.*?)</div>', re.S)
PRESS_RE = re.compile(r'<div class="sa_text_press">(.*?)</div>', re.S)

def parse_section(section_id: int, name: str, weight: float):
    url = f"https://news.naver.com/breakingnews/section/101/{section_id}"
    try:
        page = fetch(url)
    except Exception as e:  
        print(f"[warn] section {name} failed: {e}", file=sys.stderr)
        return []
    out = []
    for chunk in ITEM_SPLIT.split(page)[1:]:
        m_url = URL_RE.search(chunk)
        m_title = TITLE_RE.search(chunk)
        if not (m_url and m_title):
            continue
        title = strip_tags(m_title.group(1))
        if not title or len(title) < 6:
            continue
        m_lede = LEDE_RE.search(chunk)
        m_press = PRESS_RE.search(chunk)
        aid = f"{m_url.group(1)}/{m_url.group(2)}"
        out.append({
            "id": aid,
            "title": title,
            "lede": strip_tags(m_lede.group(1)) if m_lede else "",
            "press": strip_tags(m_press.group(1)) if m_press else "",
            "url": f"https://n.news.naver.com/mnews/article/{aid}",
            "section": name,
            "weight": weight,
        })
    print(f"[info] section {name}: {len(out)} items", file=sys.stderr)
    return out

MAIN_RANKING_URL = "https://news.naver.com/main/ranking/popularDay.naver"
MAIN_SECTION = "네이버 메인"

MAIN_BOX = '<div class="rankingnews_box">'
MAIN_NAME_RE = re.compile(r'<strong class="rankingnews_name">([^<]+)</strong>')
MAIN_PRESS_RE = re.compile(r'media\.naver\.com/press/(\d+)/ranking')
MAIN_LI_RE = re.compile(r'<li>(.*?)</li>', re.S)
MAIN_HREF_RE = re.compile(r'href="(https://n\.news\.naver\.com/article/(\d+)/(\d+))[^"]*"')
MAIN_TITLE_RE = re.compile(r'class="list_title[^"]*"[^>]*>(.*?)</a>', re.S)
MAIN_RANKNUM_RE = re.compile(r'<em class="list_ranking_num">(\d+)')
MAIN_TIME_RE = re.compile(r'<span class="list_time[^"]*">([^<]+)</span>')

def parse_main_ranking(now: datetime | None = None):
    now = now or datetime.now(KST)
    try:
        page = fetch(MAIN_RANKING_URL, encoding="cp949", timeout=20)
    except Exception as e:  
        print(f"[warn] main ranking failed: {e}", file=sys.stderr)
        return []

    out = []
    for box in page.split(MAIN_BOX)[1:]:
        m_name = MAIN_NAME_RE.search(box)
        if not m_name:
            continue
        press = strip_tags(m_name.group(1))
        m_pid = MAIN_PRESS_RE.search(box)
        pid = m_pid.group(1) if m_pid else ""
        try:
            ul = box.split('<ul class="rankingnews_list">')[1].split("</ul>")[0]
        except IndexError:
            continue
        for li in MAIN_LI_RE.findall(ul):
            m_href = MAIN_HREF_RE.search(li)
            m_title = MAIN_TITLE_RE.search(li)
            if not (m_href and m_title):
                continue
            title = " ".join(strip_tags(m_title.group(1)).split())
            if not title or len(title) < 6:
                continue
            m_rank = MAIN_RANKNUM_RE.search(li)
            m_time = MAIN_TIME_RE.search(li)
            item = {
                "id": f"{m_href.group(2)}/{m_href.group(3)}",
                "title": title,
                "lede": "",
                "press": press,
                "press_id": pid,
                "url": m_href.group(1),
                "section": MAIN_SECTION,
                "weight": 0.95,
                "source": "main",
                "main_rank": int(m_rank.group(1)) if m_rank else 99,
            }
            if m_time:
                dt = parse_kr_time(html_lib.unescape(m_time.group(1)), now)
                if dt:
                    item["time"] = dt.isoformat()
            out.append(item)
    print(f"[info] main ranking: {len(out)} items / "
          f"{len({x['press'] for x in out})} presses", file=sys.stderr)
    return out

YTN_MAIN_URL = "https://www.ytn.co.kr/"
YTN_LIST_URL = "https://www.ytn.co.kr/news/list.php?mcd={mcd}"
YTN_SECTIONS = [
    ("0101", "정치", 0.62),
    ("0102", "경제", 0.82),
    ("0103", "사회", 0.55),
    ("S0038", "산업", 0.84),
    ("0134", "최신", 0.60),
]
YTN_LINK_RE = re.compile(r'href="https://www\.ytn\.co\.kr/_ln/([0-9A-Z]{4})_(\d{14})(\d{4})?"')
YTN_TITLE_OPEN_RE = re.compile(r'<div class="title">(.*?)</div>', re.S)
YTN_TEXT_OPEN_RE = re.compile(r'<div class="(?:text|content)"[^>]*>(.*?)</div>', re.S)

def _ytn_time(code: str, now: datetime):
    try:
        return datetime.strptime(code, "%Y%m%d%H%M%S").replace(tzinfo=KST)
    except ValueError:
        return now - timedelta(hours=6)

_YTN_CAT = {m: (name, w) for m, name, w in YTN_SECTIONS}
YTN_CAT_NAME = {"0101": "정치", "0102": "경제", "0103": "사회", "0104": "국제",
                "0106": "문화", "0107": "스포츠", "0115": "전국", "0134": "최신",
                "S0038": "산업"}

def parse_ytn_page(page: str, now: datetime, cat_hint: str, weight_hint: float, rank_from: int = 0):
    out, seen = [], set()
    for m in YTN_LINK_RE.finditer(page):
        cat, stamp = m.group(1), m.group(2)
        code = f"{cat}_{stamp}"
        if code in seen:
            continue
        seen.add(code)
        tail = page[max(0, m.start() - 220):m.end() + 1200]
        mt = YTN_TITLE_OPEN_RE.search(tail)
        if mt:
            title = " ".join(strip_tags(mt.group(1)).split())
        else:
            after = page[m.end():m.end() + 300]
            title = " ".join(strip_tags(after.split("</a>")[0]).split())
        if len(title) < 6:
            continue
        mtext = YTN_TEXT_OPEN_RE.search(tail)
        lede = strip_tags(mtext.group(1)) if mtext else ""
        name = YTN_CAT_NAME.get(cat) or (cat_hint if cat_hint != "메인" else "기타")
        out.append({
            "id": f"ytn/{code}",
            "title": title,
            "lede": lede[:220],
            "press": "YTN",
            "url": f"https://www.ytn.co.kr/_ln/{code}",
            "section": f"YTN {name}" if cat_hint == "메인" else f"YTN {cat_hint}",
            "weight": weight_hint if cat_hint != "메인" else _YTN_CAT.get(cat, ("", 0.62))[1],
            "source": "press",
            "press_rank": rank_from + len(out) + 1,
            "time": _ytn_time(stamp, now).isoformat(),
        })
    return out

def collect_ytn(now: datetime):
    out = []
    try:
        page = fetch(YTN_MAIN_URL, timeout=20)
        got = parse_ytn_page(page, now, "메인", 0.70)
        out.extend(got)
        print(f"[info] ytn main: {len(got)} items", file=sys.stderr)
    except Exception as e:  
        print(f"[warn] ytn main failed: {e}", file=sys.stderr)
    for mcd, name, w in YTN_SECTIONS:
        try:
            page = fetch(YTN_LIST_URL.format(mcd=mcd), timeout=20)
        except Exception as e:  
            print(f"[warn] ytn {name} failed: {e}", file=sys.stderr)
            continue
        got = parse_ytn_page(page, now, name, w, rank_from=len(out))
        out.extend(got)
        print(f"[info] ytn {name}: {len(got)} items", file=sys.stderr)
    merged, seen = [], set()
    for a in out:
        if a["id"] in seen:
            continue
        seen.add(a["id"])
        merged.append(a)
    return merged

TV_PRESSES = [
    ("215", "한국경제TV", 0.88),
    ("374", "SBS Biz", 0.86),
    ("422", "연합뉴스TV", 0.84),
    ("056", "KBS", 0.80),
    ("055", "SBS", 0.80),
    ("214", "MBC", 0.78),
    ("057", "MBN", 0.78),
]
TV_PRESS_URL = "https://media.naver.com/press/{pid}?sid=101"
TV_LIMIT = 20            
TV_MAX_AGE_H = 30        
TV_ITEM_SPLIT = re.compile(r'<li class="press_edit_news_item')
TV_HREF_RE = re.compile(r'href="(https://n\.news\.naver\.com/article/(\d+)/(\d+))')
TV_TITLE_RE = re.compile(r'press_edit_news_title">(.*?)</span>', re.S)
TV_DT_RE = re.compile(r'data-service-datetime="(\d{14})')

def parse_tv_press(page: str, press: str, weight: float, now: datetime):
    out = []
    for chunk in TV_ITEM_SPLIT.split(page)[1:]:
        m_href = TV_HREF_RE.search(chunk)
        m_title = TV_TITLE_RE.search(chunk)
        if not (m_href and m_title):
            continue
        title = " ".join(strip_tags(m_title.group(1)).split())
        if len(title) < 6:
            continue
        item = {
            "id": f"{m_href.group(2)}/{m_href.group(3)}",
            "title": title,
            "lede": "",
            "press": press,
            "press_id": m_href.group(2),
            "url": f"https://n.news.naver.com/article/{m_href.group(2)}/{m_href.group(3)}",
            "section": f"{press} 경제",
            "weight": weight,
            "source": "tv",
        }
        m_dt = TV_DT_RE.search(chunk)
        if m_dt:
            try:
                dt = datetime.strptime(m_dt.group(1), "%Y%m%d%H%M%S").replace(tzinfo=KST)
            except ValueError:
                dt = None
            if dt:
                if now - dt > timedelta(hours=TV_MAX_AGE_H):
                    continue
                item["time"] = dt.isoformat()
        out.append(item)
        if len(out) >= TV_LIMIT:
            break
    return out

def collect_tv(now: datetime):
    out = []
    for pid, name, weight in TV_PRESSES:
        try:
            page = fetch(TV_PRESS_URL.format(pid=pid), timeout=20)
        except Exception as e:  
            print(f"[warn] tv {name} failed: {e}", file=sys.stderr)
            continue
        got = parse_tv_press(page, name, weight, now)
        out.extend(got)
        print(f"[info] tv {name}: {len(got)} items", file=sys.stderr)
    merged, seen = [], set()
    for a in out:
        if a["id"] in seen:
            continue
        seen.add(a["id"])
        merged.append(a)
    return merged

TIME_RE = re.compile(r'_ARTICLE_DATE_TIME[^>]*data-date-time="([^"]+)"')
SITE_META_RE = re.compile(r'name="napp-site-analysis"[^>]*content="([^"]*)"', re.I)
SITE_SEC_RE = re.compile(r'section=(\d+)')
SITE_SVC_RE = re.compile(r'service=([a-zA-Z]+)')

def extract_body(page: str) -> str:
    i = page.find('id="dic_area"')
    if i < 0:
        return ""
    start = page.find(">", i)
    if start < 0:
        return ""
    end = len(page)
    for marker in ('</article>', 'article_footer', 'media_end_categorize', 'id="comment'):
        j = page.find(marker, start)
        if j > start:
            end = min(end, j)
    return strip_tags(page[start + 1:end])

def enrich(article: dict) -> dict:
    if article.get("source") == "google":
        return article
    try:
        page = fetch(article["url"], kind="article")
    except Exception:  
        return article
    m_time = TIME_RE.search(page)
    if m_time:
        try:
            dt = datetime.strptime(m_time.group(1).strip(), "%Y-%m-%d %H:%M:%S").replace(tzinfo=KST)
            article["time"] = dt.isoformat()
        except ValueError:
            pass
    m_site = SITE_META_RE.search(page)
    if m_site:
        m_sec = SITE_SEC_RE.search(m_site.group(1))
        if m_sec:
            article["naver_section"] = int(m_sec.group(1))
        m_svc = SITE_SVC_RE.search(m_site.group(1))
        if m_svc:
            article["naver_service"] = m_svc.group(1).lower()
    if not article.get("lede") or len(article["lede"]) < 25:
        body = extract_body(page)
        if body:
            sents = [s for s in sentences(body) if not looks_like_caption(s)]
            article["body_lead"] = " ".join(sents[:2])
    return article

def classify(article: dict):
    title = article["title"]
    lede = article.get("lede", "") or ""
    text = title + " " + lede + " " + article.get("body_lead", "")
    if is_exam_admin_story(title, lede):
        return "etc", [], 0
    best_tid, best_score, best_tags = "etc", 0, []
    for tid, _label, _color, kws in THEMES:
        hits = []
        for kw, w in kws:
            if kw not in text:
                continue
            pos = 3 if kw in title else (2 if kw in lede else 1)
            hits.append((w * pos, kw))
        if not hits:
            continue
        hits.sort(reverse=True)
        score = sum(h[0] for h in hits[:3])
        tags = [h[1] for h in hits[:4]]
        if score > best_score:
            best_tid, best_score, best_tags = tid, score, tags
    if best_tid == "etc":
        return "etc", [], 0
    relevance = best_score + int(article.get("weight", 0.7) * 2)
    return best_tid, best_tags[:4], relevance

MARKET_TERMS = ("주가", "증시", "코스피", "코스닥", "종목", "상한가", "급등", "급락", "투자자",
                "외국인", "기관", "공시", "실적", "영업이익", "수주", "공급계약", "목표주가",
                "특징주", "테마주", "상장", "IPO", "인수", "지분", "배당", "공모주", "주주")

STRONG_MARKET = MARKET_TERMS + (
    "주식", "매수", "매도", "거래량", "시가총액", "공매도", "ETF", "선물", "옵션",
    "증권사", "리포트", "컨센서스", "어닝", "분기 실적", "3분기", "4분기", "영업익",
    "최대주주", "유상증자", "무상증자", "자사주", "액면분할", "감자", "관리종목",
    "투자의견", "목표가", "주가순자산", "PER", "PBR", "공모가", "수급", "반등", "약세",
    "강세", "폭락", "폭등", "상승 마감", "하락 마감",
)

COMPANIES = (
    "삼성전자", "SK하이닉스", "삼전닉스", "현대차", "기아", "LG에너지솔루션", "삼성SDI",
    "삼성바이오로직스", "셀트리온", "한화에어로스페이스", "현대로템", "두산에너빌리티",
    "네이버", "카카오", "LG전자", "POSCO", "포스코", "롯데케미칼", "이마트", "CJ",
    "한화", "HD현대", "LS", "GS", "대한항공", "아모레", "하이브", "에코프로", "포스코퓨처엠",
    "엔비디아", "테슬라", "애플", "마이크로소프트", "구글", "메타", "아마존", "TSMC",
    "알테오젠", "유한양행", "한미약품", "HLB", "리가켐", "레인보우로보틱스", "로보티즈",
    "이오테크닉스", "한미반도체", "HPSP", "주성엔지니어링", "DB하이텍", "리노공업",
    "HD현대일렉트릭", "LS일렉트릭", "산일전기", "효성중공업", "한전기술", "두산에너빌",
    "LIG넥스원", "한국항공우주", "케이조선", "HD한국조선해양", "삼성중공업", "한화오션",
)

BUSINESS_ACTS = ("투자", "수주", "계약", "공급", "실적", "매출", "영업이익", "개발", "출시",
                 "증설", "인수", "합병", "상장", "임상", "특허", "감산", "증산", "가격 인상",
                 "MOU", "협약", "납품", "진출", "점유율", "생산", "공장")

NOT_MARKET = ("수상", "나눔", "봉사", "기부", "축제", "점등", "전시", "공연", "시상",
              "행사", "개막", "박람회", "체험", "공모전", "졸업", "입학")

def has_hangul(text: str) -> bool:
    return any("\uac00" <= ch <= "\ud7a3" for ch in (text or ""))

GOSSIP_MARK = (
    "배우", "가수", "아이돌", "걸그룹", "보이그룹", "연예인", "코미디언", "개그맨", "방송인",
    "예능", "드라마", "영화", "시청률", "컴백", "앨범", "신곡", "콘서트", "팬미팅", "화보",
    "열애", "이혼", "스캔들", "근황", "활동 중단", "자숙", "사과문", "소속사", "누리꾼",
    "인스타그램", "OST", "뮤지컬", "시상식", "팬들", "전속계약",
    "음주운전", "마약", "성폭행", "불법촬영", "스토킹", "상간",
)

MARKET_ANCHOR = (
    "주가", "주식", "증시", "코스피", "코스닥", "상한가", "급등", "급락", "실적", "영업이익",
    "영업익", "매출", "수주", "공급계약", "목표주가", "투자의견", "시가총액", "거래량",
    "외국인", "기관", "공모주", "상장", "IPO", "인수", "합병", "지분", "배당", "공시",
    "자사주", "유상증자", "무상증자", "엔터주", "한한령", "수출", "컨센서스", "어닝",
    "특징주", "테마주", "주주", "공장", "증설", "임상", "신약", "FDA", "제약", "바이오",
    "백신", "점유율", "투자 확대", "가이던스",
)

def has_market_anchor(text: str) -> bool:
    return any(a in (text or "") for a in MARKET_ANCHOR)

def is_gossip(text: str) -> bool:
    text = text or ""
    if not text or has_market_anchor(text):
        return False
    return any(g in text for g in GOSSIP_MARK)

def is_market_relevant(a: dict) -> bool:
    title = a["title"]
    lede = a.get("lede", "") or ""
    if not has_hangul(title):
        return False
    if is_gossip(title + " " + lede):
        return False
    if any(t in title for t in STRONG_MARKET):
        return True
    if any(t in title for t in NOT_MARKET):
        return False
    has_company = any(c in title or c in lede for c in COMPANIES)
    if has_company and any(act in title or act in lede for act in BUSINESS_ACTS):
        return True
    if sum(1 for t in STRONG_MARKET if t in lede) >= 2:
        return True
    return False

MAIN_STRONG = (
    "주가", "주식", "증시", "코스피", "코스닥", "지수", "상한가", "급등", "급락", "폭락",
    "폭등", "매수", "매도", "거래량", "외국인", "공매도", "시가총액", "ETF", "공모주", "IPO",
    "상장", "공시", "유상증자", "무상증자", "자사주", "배당", "목표가", "투자의견", "실적",
    "영업이익", "영업익", "매출", "컨센서스", "어닝", "특징주", "테마주", "증권사", "리포트",
    "환율", "원달러", "금리", "연준", "한은", "한국은행", "FOMC", "금통위", "물가", "CPI",
    "국채", "채권", "GDP", "성장률", "무역수지", "경상수지", "고용", "실업", "최저임금",
    "인플레이션", "디플레이션", "기준금리", "경기침체",
    "반도체", "메모리", "HBM", "D램", "파운드리", "엔비디아", "삼성전자", "SK하이닉스",
    "삼전닉스", "삼전", "하닉", "TSMC", "데이터센터", "AI", "인공지능", "디스플레이",
    "배터리", "이차전지", "2차전지", "전기차", "원전", "원자력", "LNG", "알래스카",
    "국제유가", "정유", "조선", "방산", "철강", "화학", "자동차", "바이오", "제약", "임상",
    "CDMO", "수출", "수입", "무역", "관세", "수주", "공급계약", "납품", "공장", "증설",
    "감산", "증산", "점유율", "투자", "수익", "손실", "자산",
    "법안", "규제", "세제", "예산", "금융위", "공정위", "국토부", "특별법", "시행령",
    "금융", "증권", "은행", "보험", "연금", "부동산", "집값", "아파트", "재건축", "재개발",
    "분양", "전세", "경매", "리모델링",
    "지진", "기상청", "태풍", "호우", "폭설", "한파", "산불", "홍수", "대피", "재난",
    "수능", "부정행위", "커닝", "재난문자", "세무사",
)

MAIN_WEAK = (
    "노조", "파업", "임단협", "정년", "일자리", "창업", "벤처", "스타트업", "소비", "유통",
    "물류", "해운", "항공", "농산물", "곡물", "원자재", "OPEC", "에너지", "전력", "충전",
    "수소", "태양광", "스마트폰", "갤럭시", "아이폰", "클라우드", "플랫폼", "게임",
    "통상", "산업부", "기재부", "공정거래", "보험료", "가상자산", "비트코인", "대출",
    "가계부채", "예금", "적금", "공모", "인수", "합병", "M&A", "지분", "최대주주",
    "구조조정", "감원", "보안", "해킹", "딥페이크",
)

MAIN_COMPANIES = (
    "삼성", "SK", "현대차", "기아", "LG", "롯데", "한화", "두산", "포스코", "POSCO", "GS",
    "네이버", "카카오", "쿠팡", "셀트리온", "한미약품", "유한양행", "알테오젠", "에코프로",
    "HD현대", "LS", "효성", "코오롱", "CJ", "이마트", "아모레", "하이브", "테슬라", "애플",
    "마이크로소프트", "구글", "메타", "아마존", "오픈AI", "앤트로픽", "인텔",
)

MAIN_DROP = (
    "연예", "아이돌", "배우", "걸그룹", "보이그룹", "결혼", "이혼", "열애", "임신", "불륜",
    "스캔들", "근황", "인스타", "화보", "드라마", "영화", "예능", "뮤지컬", "콘서트",
    "팬미팅", "데뷔", "컴백", "열애설", "결별", "아나운서", "방송인", "코미디언", "가수",
    "OST", "스태프", "보너스", "여친", "모델", "패션", "스키복",
    "건강", "다이어트", "감량", "혈당", "콜레스테롤", "면역", "비타민", "음식", "레시피",
    "영양", "숙면", "수면", "보습", "피부", "탈모", "갱년기", "병원", "의사", "치매",
    "근육", "식품", "과일", "채소", "상추", "귤", "바나나", "달걀", "콩팥", "신장", "변비",
    "알레르기", "전자담배", "담배", "음주", "숙취", "비만", "체중", "식단", "간식", "커피",
    "라면", "뷔페", "보습크림",
    "여행", "산행", "등산", "캠핑", "맛집", "축제", "전시", "공연", "스키", "낚시", "골프",
    "호캉스", "관광", "해녀", "트레킹", "날씨", "기온", "우산", "미세먼지",
    "참변", "숨져", "사망", "살해", "피살", "성폭행", "성비위", "불법촬영", "마약", "검거",
    "체포", "구속", "입건", "실종", "납치", "음주운전", "교통사고", "추락", "익사", "실탄",
    "권총", "테러", "횡령", "구타", "폭행", "시신", "변사", "영안실", "스토킹", "협박",
    "징역", "선고", "무죄", "유죄", "기소", "구형",
    "프로야구", "축구", "올림픽", "월드컵", "복권", "로또", "당첨", "반려견", "반려묘",
    "고양이", "유기견", "웨딩", "신혼", "육아", "출산", "유치원", "문해력", "표창",
    "봉사", "기부", "나눔", "박람회", "공모전", "졸업", "입학", "재승인", "강사", "일타",
    "징계", "탈당", "제명", "공천", "국정조사", "특검", "후보 추천", "입국 거부", "당내",
)

CASE_WORDS = (
    "리트", "만점자", "수석", "수험생", "헌재", "헌법소원", "효력정지", "경찰", "검찰",
    "조사", "입건", "고소", "소송", "의혹", "예고글", "밈", "스토킹", "폭로", "자백",
    "사과", "재판", "구속", "합격", "강사", "일타",
)
POLICY_INDUSTRY = (
    "정부", "교육부", "대책", "규제", "법안", "국회", "장관", "총리", "대통령", "시행",
    "탐지", "보안", "기술", "산업", "통신", "전수검사", "앱", "개발", "제도", "당국",
    "처벌", "감면", "포상", "차단", "점검",
)

HARD_DROP = (
    "연예", "아이돌", "배우", "가수", "걸그룹", "보이그룹", "예능", "드라마", "영화", "화보",
    "콘서트", "팬미팅", "열애", "불륜", "이혼", "결혼", "임신", "스캔들", "근황",
    "프로야구", "축구", "올림픽", "월드컵", "복권", "로또",
    "살해", "피살", "성폭행", "불법촬영", "마약", "교통사고", "참변", "숨져", "사망", "자살",
    "입건", "구속", "체포", "검거", "실탄", "권총",
    "일타", "강사", "교사", "학원", "학부모", "여고", "수험생", "감독관", "고3", "초등학생",
    "추락", "실종", "날씨", "기온", "추워", "눈 가능성", "재승인", "점수 조작", "가짜뉴스",
    "체납", "수당", "매매 상위 종목", "상위 종목",
)

MATCH_FIX = (
    ("견주가", "견주"), ("유가족", "유족"), ("은행나무", "나무"), ("TV조선", "TV방송"),
    ("조선일보", "일간지"), ("조선비즈", "경제지"), ("주간조선", "주간지"), ("조선뉴스", "뉴스"),
    ("정유라", "정씨"),   
)

def matchable(title: str) -> str:
    for a, b in MATCH_FIX:
        title = title.replace(a, b)
    return title

def case_only(title: str) -> bool:
    return any(w in title for w in CASE_WORDS) and not any(w in title for w in POLICY_INDUSTRY)

def is_main_relevant(a: dict) -> bool:
    title = matchable(a["title"])
    if not has_hangul(title):
        return False
    if any(w in title for w in HARD_DROP):
        return False
    if is_gossip(title + " " + (a.get("lede", "") or "") + " " + (a.get("summary", "") or "")):
        return False
    if case_only(title) and not any(w in title for w in ("코스피", "증시", "주가", "환율", "금리")):
        return False
    if any(w in title for w in MAIN_STRONG):
        return True
    if any(w in title for w in MAIN_DROP):
        return False
    if any(c in title for c in MAIN_COMPANIES) and any(x in title for x in BUSINESS_ACTS):
        return True
    if sum(1 for w in MAIN_WEAK if w in title) >= 2:
        return True
    return False

POLICY_STRONG = (
    "정부", "대통령", "국회", "법안", "법개정", "개정안", "규제", "세제", "감세", "예산",
    "대책", "장관", "위원회", "공정위", "금융위", "국토부", "산업부", "교육부", "과기부",
    "복지부", "고용부", "시행령", "특별법", "조례", "국무회의", "당정", "청와대",
    "수능", "시험", "부정행위", "커닝", "자격", "입시", "채점", "감독", "수험생",
    "외교", "정상회담", "회담", "협상", "타결", "서명", "관세", "통상", "FTA", "제재",
    "북한", "김정은", "대북", "이란", "이스라엘", "우크라이나", "러시아", "트럼프", "백악관",
    "국방", "방위", "한미", "미중",
    "지진", "태풍", "호우", "폭설", "한파", "산불", "홍수", "재난", "대피", "기상청",
    "감염병", "백신", "질병", "방역",
)

POLICY_WEAK = (
    "지원", "육성", "투자", "수출", "공급망", "물류", "해운", "항공", "부동산", "집값",
    "전세", "재건축", "최저임금", "노동", "연금", "의료", "전기요금", "통신", "AI",
    "인공지능", "데이터센터", "양자", "반도체", "조선", "방산", "원전", "전력", "에너지",
    "배터리", "이차전지", "자동차", "철강", "화학", "바이오", "제약", "임상", "수주",
    "공장", "증설", "교육", "학생", "대학", "고용", "창업", "벤처", "세제", "물가",
)
POLICY_SIGNAL = POLICY_STRONG + POLICY_WEAK
CIVIC_DROP = ("이탈주민", "친생자", "병원비", "호소", "회고록", "근황", "투병", "별세", "부고",
              "유족", "빈소", "간병", "모금", "사연", "미담", "일화")
PARTY_ONLY = ("징계", "탈당", "제명", "공천", "국정조사", "특검", "당내", "계파", "지지율",
              "당대표", "원내대표", "윤리심판원", "의총", "비대위")

def is_issue_relevant(a: dict) -> bool:
    title = matchable(a["title"])
    lede = a.get("lede", "") or ""
    text = title + " " + lede
    if not has_hangul(title):
        return False
    if any(w in title for w in HARD_DROP):
        return False
    if is_gossip(text):
        return False
    if any(w in title for w in CIVIC_DROP):
        return False
    if sum(1 for w in PARTY_ONLY if w in title) >= 2 and not any(w in title for w in POLICY_STRONG[:40]):
        return False
    if any(w in title for w in POLICY_STRONG):
        return True
    weak = sum(1 for w in POLICY_WEAK if w in title)
    if weak >= 2:
        return True
    if weak >= 1 and sum(1 for w in POLICY_STRONG if w in lede) >= 1:
        return True
    hits = theme_link(title + " " + lede)
    return bool(hits) and hits[0][0] >= 2.5

TV_MARKET_TERMS = ("증안펀드", "시세조종", "잠재성장률", "채권", "국채", "금리", "환율",
                   "유가", "관세", "주주총회", "목표주가", "공모가", "배당금")

def is_tv_relevant(a: dict) -> bool:
    if is_market_relevant(a) or is_issue_relevant(a):
        return True
    title = a["title"]
    if is_gossip(title) or any(w in title for w in HARD_DROP) or case_only(title):
        return False
    return any(t in title for t in TV_MARKET_TERMS)

THEME_VOCAB: list = []
_THEME_VOCAB_READY = False
TIDY_RE = re.compile(r"\([^)]*\)|\[[^\]]*\]")
VOCAB_SPLIT_RE = re.compile(r"[·•,\/\u00b7]")
VOCAB_STOP = {"테마", "관련", "기대", "정책", "수혜", "부각", "대표주", "대표종목", "종목", "급등",
              "상한가", "최근", "신규", "국내", "글로벌", "시장", "공급", "수요", "실적", "수주",
              "협력", "확대", "개편", "재부각", "진입", "돌파", "기대감", "이슈", "모멘텀"}

def theme_tokens(name: str):
    main, paren = [], []
    for chunk in VOCAB_SPLIT_RE.split(TIDY_RE.sub(" ", name or "")):
        for w in re.findall(r"[가-힣A-Za-z][가-힣A-Za-z0-9\-]{1,}", chunk):
            w = w.strip("-")
            if len(w) < 2 or w in VOCAB_STOP or re.fullmatch(r"\d{4}", w):
                continue
            main.append(w)
    for p in re.findall(r"\(([^)]*)\)", name or ""):
        for w in re.findall(r"[가-힣A-Za-z][가-힣A-Za-z0-9\-]{1,}", p):
            w = w.strip("-")
            if len(w) < 2 or w in VOCAB_STOP or re.fullmatch(r"\d{4}", w) or w in main or w in paren:
                continue
            paren.append(w)
    return main, paren

def _vocab_from_rows(rows):
    df = {}
    for _n, toks, paren, _s in rows:
        for t in set(toks) | set(paren):
            df[t] = df.get(t, 0) + 1
    vocab = []
    for name, toks, paren, stocks in rows:
        kws = []
        for t in dict.fromkeys(toks):
            kws.append((t, 2.2 if df.get(t, 1) <= 2 else (1.2 if df.get(t, 1) <= 5 else 0.6)))
        for t in dict.fromkeys(paren):      
            base = 2.0 if df.get(t, 1) <= 2 else 0.8
            kws.append((t, base if len(t) >= 4 else base * 0.55))
        for s in dict.fromkeys(stocks):
            kws.append((s, 2.5 if len(s) >= 3 else 1.5))
        vocab.append((name, kws))
    return vocab

def load_theme_vocab():
    global THEME_VOCAB, _THEME_VOCAB_READY
    if _THEME_VOCAB_READY:
        return THEME_VOCAB
    _THEME_VOCAB_READY = True
    here = os.path.dirname(os.path.abspath(__file__))
    rows = []
    try:
        v = json.load(open(os.path.join(here, "..", "data", "news_vocab.json"), encoding="utf-8"))
        for name in v.get("themes") or []:
            name = str(name or "").strip()
            if not name:
                continue
            toks, paren = theme_tokens(name)
            rows.append((name, toks, paren, []))
    except Exception:  
        rows = []
    if not rows:
        try:
            cal = json.load(open(os.path.join(here, "..", "data", "calendar.json"), encoding="utf-8"))
        except Exception:  
            return THEME_VOCAB
        if cal.get("enc"):          
            return THEME_VOCAB
        for mo in cal.get("months") or []:
            for th in mo.get("themes") or []:
                name = th.get("name") or ""
                if not name:
                    continue
                toks, paren = theme_tokens(name)
                stocks = [s.get("name") for s in (th.get("stocks") or []) if len(s.get("name") or "") >= 2]
                rows.append((name, toks, paren, stocks))
    THEME_VOCAB = _vocab_from_rows(rows)
    print(f"[info] theme vocab: {len(THEME_VOCAB)}테마 / {sum(len(k) for _n, k in THEME_VOCAB)}말", file=sys.stderr)
    return THEME_VOCAB

VOCAB_ALIAS = {
    "수능": ("시험", "부정행위"),
    "커닝": ("부정행위",),
    "논술": ("시험",),
    "자격증": ("자격",),
    "반도체클러스터": ("반도체",),
    "한류": ("한한령",),
    "지선": ("지방선거",),
    "전기료": ("전기요금",),
}

def theme_link(text: str, limit: int = 4) -> list:
    text = text or ""
    if not text.strip():
        return []
    probe = text
    for k, alts in VOCAB_ALIAS.items():
        if k in text:
            probe += " " + " ".join(alts)
    scored = []
    for name, kws in load_theme_vocab():
        hits, score = [], 0.0
        for kw, w in kws:
            if kw in probe:
                score += w * (1.0 if len(kw) >= 4 else 0.75)
                hits.append(kw)
        if score >= 1.8:
            scored.append((round(score, 2), name, hits[:3]))
    scored.sort(key=lambda x: -x[0])
    return scored[:limit]

TONE_ACTS = (
    "착공", "첫삽", "기공", "수주", "공급계약", "계약 체결", "협약", "MOU", "조달", "투자 유치",
    "지원", "승인", "허가", "인가", "완판", "출시", "발사", "행정지도", "법안", "통과", "시행령",
    "특별법", "선정", "수출", "증설", "공장 건설", "인수", "합병", "매각", "유치", "진출",
    "공급 확대", "공급", "납품", "임상", "품목허가", "기술수출", "수주잔고", "발주",
)
TONE_MONEY_RE = re.compile(
    r"\d[\d,\.]*\s?(조원|조 달러|억원|억 달러|억달러|억|조|GW|MW|메가와트|만\s?장|만\s?명|만명)")
TONE_OFF = ("결렬", "차질", "취소", "철회", "중단", "난항", "무산", "불발", "우려", "부진",
            "적자", "악재", "논란", "파업", "소송", "조사 착수", "규탄")
TONE_LIFE = ("보유세", "아파트", "집값", "전세", "월세", "분양", "청약", "주택시장", "재산세",
             "건강", "수칙", "날씨", "미세먼지", "맛집", "여행지", "다이어트")
TONE_QUIZ = ("전망", "결산", "회고", "리뷰", "어떻게", "왜 ", "어디로", "까?", "나?", "을까",
             "힘 못 쓰는", "있을까", "가능할까", "정리", "체크", "톡]")

_THEME_PHASE = None

def theme_phase_map() -> dict:
    global _THEME_PHASE
    if _THEME_PHASE is not None:
        return _THEME_PHASE
    here = os.path.dirname(os.path.abspath(__file__))
    out = {}
    try:
        m = json.load(open(os.path.join(here, "..", "data", "theme_map_public.json"), encoding="utf-8"))
        for t in m.get("themes") or []:
            name = str(t.get("theme") or "").strip()
            phase = str(t.get("phase") or "").strip()
            if name and phase:
                out[name] = phase
    except Exception:  
        out = {}
    _THEME_PHASE = out
    return out

def _theme_phase(name: str) -> str:
    table = theme_phase_map()
    if name in table:
        return table[name]
    key = str(name or "").split(" (")[0].strip()      
    for k, v in table.items():
        if k.split(" (")[0].strip() == key:
            return v
    return ""

def _zone(themes) -> str:
    phases = [_theme_phase(t) for t in (themes or [])]
    if "진행" in phases:
        return "run"
    if any(p in ("새로움", "잠잠", "소멸") for p in phases):
        return "quiet"
    return ""

def _loose_themes(text: str) -> list:
    out = []
    for name, kws in load_theme_vocab():
        for kw, w in kws:
            if len(kw) >= 3 and kw in text and w >= 1.2:
                out.append(name)
                break
    return out[:4]

def _act_score(text: str) -> int:
    n = sum(1 for w in TONE_ACTS if w in text)
    if TONE_MONEY_RE.search(text):
        n += 1
    if any(w in text for w in TONE_OFF):
        n -= 1
    return max(0, n)

def card_level(card: dict, link: dict | None = None) -> int:
    title = card.get("title") or ""
    summ = card.get("summary") or ""
    text = " ".join([title, " ".join(card.get("tags") or []), summ])
    if card.get("theme") in ("macro", "etc", "earnings", "disaster"):
        return 0
    if is_gossip(title + " " + summ):
        return 0
    if any(w in title for w in TONE_QUIZ) or title.rstrip().endswith(("?", "？")):
        return 0
    if any(w in text for w in TONE_LIFE):
        return 0
    act = _act_score(text)
    themes = list((link or {}).get("themes") or [])
    zone = _zone(themes)
    if not zone:
        zone = _zone(_loose_themes(text))
    if act >= 2 and zone != "run":
        return 2
    if act >= 1 or zone == "run":
        return 1
    return 0

HEAVY_MACRO = ("전망", "금리", "환율", "연준", "FOMC", "물가", "CPI", "국채", "나스닥", "다우",
               "뉴욕증시", "S&P", "달러", "인플레이션", "경기침체", "성장률", "통화정책")

def is_heavy_macro(title: str, theme: str, link: float) -> bool:
    if theme != "macro" or link >= 1.2:
        return False
    return sum(1 for w in HEAVY_MACRO if w in title) >= 1

def is_breaking(title: str) -> bool:
    return "속보" in title or "긴급" in title

def norm_title(t: str) -> str:
    return re.sub(r"[^0-9A-Za-z가-힣]", "", t)

STOPWORDS = {"그리고", "하지만", "이번", "오늘", "지금", "결국", "대한", "위한", "관련", "이같",
             "있다", "있다는", "한다", "했다", "된다", "다는", "라는", "보다", "에서", "으로",
             "까지", "부터", "따라", "대해", "모두", "우리", "이날", "지난", "올해", "내년"}

def title_tokens(t: str) -> set:
    words = re.findall(r"[가-힣A-Za-z]{2,}", t)
    return {w for w in words if w not in STOPWORDS}

def is_near_duplicate(t: str, seen: list, seen_tokens: list) -> bool:
    n = norm_title(t)
    if not n:
        return True
    toks = title_tokens(t)
    for s, st in zip(seen, seen_tokens):
        if n == s:
            return True
        k = min(len(n), len(s), 22)
        if k >= 12 and n[:k] == s[:k]:
            return True
        if len(n) > 10 and (n in s or s in n):
            return True
        if toks and st:
            inter = len(toks & st)
            if inter / max(1, len(toks | st)) >= 0.55:
                return True
    return False

FLASH_GENERIC = {
    "정부", "금융당국", "당국", "증시", "주식", "코스피", "코스닥", "시장", "투자", "투자자",
    "우려", "전망", "발표", "착수", "준비", "가동", "대응", "강화", "확대", "논의", "검토",
    "관련", "오늘", "내일", "국내", "급락", "급등", "폭락", "폭등", "하락", "상승", "속보",
    "단독", "종합", "매체", "기자", "사태", "논란", "비상", "경고", "대책", "방침",
}

def _is_abbrev(a: str, b: str) -> bool:
    if len(a) < 3 or len(b) <= len(a) + 1 or a[0] != b[0]:
        return False
    it = iter(b)
    return all(ch in it for ch in a)

def _fold_into(toks: set, universe: set) -> set:
    out = set()
    for t in toks:
        for o in sorted(universe, key=len, reverse=True):
            if o != t and _is_abbrev(t, o):
                t = o
                break
        out.add(t)
    return out

def _is_company(tok: str) -> bool:
    return any(n in tok or tok in n for n in LISTED if len(n) >= 3)

def _core_tokens(title: str) -> set:
    return {t for t in title_tokens(title) if t not in FLASH_GENERIC and not _is_company(t)}

def _shared_concepts(ta: set, tb: set) -> set:
    out = set()
    for a in ta:
        for b in tb:
            if a == b:
                out.add(a)
            elif min(len(a), len(b)) >= 3 and (a in b or b in a):
                out.add(a if len(a) >= len(b) else b)
    return out

def _bigram_jac(a: str, b: str) -> float:
    if len(a) < 2 or len(b) < 2:
        return 0.0
    ba = {a[i:i + 2] for i in range(len(a) - 1)}
    bb = {b[i:i + 2] for i in range(len(b) - 1)}
    return len(ba & bb) / max(1, len(ba | bb))

def same_flash_issue(a_title: str, b_title: str) -> bool:
    na, nb = norm_title(a_title), norm_title(b_title)
    if not na or not nb:
        return False
    if na == nb or (len(na) > 10 and (na in nb or nb in na)):
        return True
    ta, tb = _core_tokens(a_title), _core_tokens(b_title)
    universe = ta | tb
    shared = (_fold_into(ta, universe) & _fold_into(tb, universe)) | _shared_concepts(ta, tb)
    jac = _bigram_jac(na, nb)
    if any(len(t) >= 4 for t in shared) and jac >= 0.10:
        return True
    if len(shared) >= 2 and jac >= 0.06:
        return True
    return jac >= 0.45

def collect_google_news():
    queries = ["코스피 증시", "주식 상한가 특징주", "반도체 HBM 수주", "국내 증시 외국인 수급"]
    out = []
    for q in queries:
        url = ("https://news.google.com/rss/search?q=" + urllib.parse.quote(q) +
               "&hl=ko&gl=KR&ceid=KR:ko")
        try:
            xml = fetch(url)
        except Exception as e:  
            print(f"[warn] google rss failed ({q}): {e}", file=sys.stderr)
            continue
        for m in re.finditer(r"<item>(.*?)</item>", xml, re.S):
            block = m.group(1)
            t = re.search(r"<title>(?:<!\[CDATA\[)?(.*?)(?:\]\]>)?</title>", block, re.S)
            l = re.search(r"<link>(.*?)</link>", block, re.S)
            p = re.search(r"<pubDate>(.*?)</pubDate>", block, re.S)
            s = re.search(r"<source[^>]*>(.*?)</source>", block, re.S)
            if not (t and l):
                continue
            title = html_lib.unescape(re.sub(r"<[^>]+>", "", t.group(1))).strip()
            link = html_lib.unescape(l.group(1)).strip()
            press = html_lib.unescape(s.group(1)).strip() if s else ""
            if " - " in title:
                title, _, maybe_press = title.rpartition(" - ")
                press = press or maybe_press
            item = {
                "id": "g:" + link[-40:],
                "title": title,
                "lede": "",
                "press": press,
                "url": link,
                "section": "google",
                "weight": 0.6,
                "source": "google",
            }
            if p:
                try:
                    dt = parsedate_to_datetime(p.group(1).strip()).astimezone(KST)
                    item["time"] = dt.isoformat()
                except Exception:  
                    pass
            out.append(item)
    print(f"[info] google fallback: {len(out)} items", file=sys.stderr)
    return out

def to_dt(iso: str):
    if not iso:
        return None
    try:
        return datetime.fromisoformat(iso)
    except (TypeError, ValueError):
        return None

def theme_keywords(theme_id: str, arts: list, limit: int = 4):
    score = {}
    for kw, _w in THEME_KWS.get(theme_id, []):
        if kw in GENERIC_KEYWORDS:
            continue
        s = 0
        for a in arts:
            title = a.get("title", "")
            summ = a.get("summary") or ""
            tags = a.get("tags") or []
            if kw in title:
                s += 3
            elif kw in tags:
                s += 2
            elif kw in summ:
                s += 1
        if s:
            score[kw] = s
    picked, picked_canon = [], set()
    for kw, _s in sorted(score.items(), key=lambda kv: (-kv[1], len(kv[0]), kv[0])):
        canon = KEYWORD_ALIAS.get(kw, kw)
        if canon in picked_canon or any(kw in p or p in kw for p in picked):
            continue
        picked.append(kw)
        picked_canon.add(canon)
        if len(picked) >= limit:
            break
    return picked

def flow_pool_from_articles(arts: list):
    pool = []
    for a in arts:
        t = to_dt(a.get("time"))
        if not t:
            continue
        title = a.get("title", "")
        full = title + " " + (a.get("summary") or "")
        pool.append((t, a.get("press", ""),
                     1 if (a.get("relevance") or 0) >= 14 else 0,
                     1 if any(w in full for w in STRUCT_WORDS) else 0,
                     1 if any(w in title for w in BURST_WORDS) else 0))
    return pool

def flow_hint(pool: list, now: datetime, count: int = 0):
    n = len(pool)
    if not n:
        return {"type": "short", "label": "단기 흐름", "reason": "보도 시각 정보가 없어 흐름을 가르지 못했습니다."}

    times = [p[0] for p in pool]
    t3 = now - 3 * HOUR
    t6 = now - 6 * HOUR
    n3 = sum(1 for t in times if t >= t3)
    n6 = sum(1 for t in times if t >= t6)
    span = (max(times) - min(times)).total_seconds() / 3600.0
    hours = len({t.strftime("%Y-%m-%d %H") for t in times})
    presses = {p[1] for p in pool if p[1]}
    hot = sum(p[2] for p in pool)
    struct = sum(p[3] for p in pool)
    burst = sum(p[4] for p in pool)

    short = 0
    short += 3 if n3 / n >= 0.6 else (2 if n3 / n >= 0.35 else (1 if n3 / n >= 0.2 else 0))
    short += 2 if span <= 3 else (1 if span <= 6 else 0)
    short += 1 if burst >= 2 else 0
    short += 1 if hot >= 3 else 0

    long_ = 0
    long_ += 2 if span >= 18 else (1 if span >= 12 else 0)
    long_ += 1 if hours >= 8 and span >= 8 else 0
    long_ += 1 if len(presses) >= 8 and span >= 8 else 0
    long_ += 1 if struct >= 3 and span >= 8 else 0
    long_ += 1 if n >= 12 and span >= 8 else 0

    ratio6 = round(n6 / n * 100)
    if short > long_:
        reason = f"최근 3시간 {n3}건 · 최근 6시간 {n6}건({ratio6}%) · 보도 폭 {span:.1f}시간 · 매체 {len(presses)}곳"
        if burst:
            reason += f" · 속보성 표현 {burst}건"
        return {"type": "short", "label": "단기 흐름", "reason": reason}
    reason = f"보도 폭 {span:.1f}시간 · {hours}개 시간대 · 매체 {len(presses)}곳 · 24시간 {n}건 · 최근 6시간 {n6}건({ratio6}%)"
    if struct:
        reason += f" · 업황·정책 표현 {struct}건"
    return {"type": "medium", "label": "중기 흐름", "reason": reason}

HISTORY_HOURS = 26
HISTORY_MAX_ROWS = 1600

FLOW_KEEP_DAYS = 90         
FLOW_GAP_DAYS = 7           

def load_flow(path: str) -> dict:
    try:
        with open(path, encoding="utf-8") as f:
            prev = json.load(f)
        flow = prev.get("flow")
        return flow if isinstance(flow, dict) else {}
    except Exception:  
        return {}

def seed_flow(flow: dict, history: dict, now: datetime) -> dict:
    out = {tid: dict(v) for tid, v in (flow or {}).items() if isinstance(v, dict)}
    for tid, rows in (history or {}).items():
        if not tid or tid == "etc" or not isinstance(rows, list):
            continue
        per_day: dict = {}
        for r in rows:
            if not isinstance(r, list) or len(r) < 3:
                continue
            day, press = (r[1] or "")[:10], r[2]
            if len(day) != 10 or not press:
                continue
            per_day.setdefault(day, set()).add(press)
        if not per_day:
            continue
        cur = out.setdefault(tid, {})
        for day, names in per_day.items():
            cur[day] = max(int(cur.get(day) or 0), len(names))
    return out

def update_flow(flow: dict, kept: list, now: datetime) -> dict:
    today = now.date()
    out = {tid: dict(v) for tid, v in (flow or {}).items() if isinstance(v, dict)}
    day_names: dict = {}
    for c in kept:
        tid = c.get("theme") or "etc"
        if tid == "etc":
            continue                       
        names = day_names.setdefault(tid, set())
        for a in (c.get("_members") or [c]):
            p = a.get("press")
            if p:
                names.add(p)
    key = today.isoformat()
    for tid, names in day_names.items():
        cur = out.setdefault(tid, {})
        cur[key] = max(int(cur.get(key) or 0), len(names))   
    cutoff = (today - timedelta(days=FLOW_KEEP_DAYS)).isoformat()
    for tid in list(out):
        out[tid] = {d: int(v) for d, v in out[tid].items()
                    if isinstance(v, (int, float)) and d >= cutoff}
        if not out[tid]:
            del out[tid]
    return out

def flow_mark(flow: dict, tid: str, now: datetime) -> str:
    days = (flow or {}).get(tid)
    if not days:
        return ""
    try:
        dates = sorted(d for d in days if days[d])
    except TypeError:  
        return ""
    if not dates:
        return ""
    run = [dates[-1]]
    for d in reversed(dates[:-1]):
        try:
            gap = (date.fromisoformat(run[-1]) - date.fromisoformat(d)).days
        except ValueError:
            break
        if gap > FLOW_GAP_DAYS:
            break
        run.append(d)
    total = sum(days[d] for d in run)
    span = (now.date() - date.fromisoformat(run[-1])).days + 1
    return f"{total}-{max(1, span)}"

def load_prev_doc(path: str) -> dict:
    """직전 회차 자료(같은 경로에 남아 있던 news.json) — NEW 딱지를 붙일 때만 쓴다."""
    try:
        with open(path, encoding="utf-8") as f:
            d = json.load(f)
        return d if isinstance(d, dict) else {}
    except Exception:
        return {}

def load_history(path: str):
    try:
        with open(path, encoding="utf-8") as f:
            prev = json.load(f)
        hist = prev.get("history")
        return hist if isinstance(hist, dict) else {}
    except Exception:  
        return {}

def update_history(old: dict, kept: list, now: datetime):
    cutoff = (now - timedelta(hours=HISTORY_HOURS)).strftime("%Y-%m-%dT%H")
    out = {}
    for tid, rows in (old or {}).items():
        if not isinstance(rows, list):
            continue
        clean = [r for r in rows if isinstance(r, list) and len(r) >= 6 and isinstance(r[1], str) and r[1] >= cutoff]
        if clean:
            out[tid] = clean

    for a in kept:
        tid = a.get("theme")
        if not tid or tid == "etc":
            continue
        t = to_dt(a.get("time")) or now
        hour = t.strftime("%Y-%m-%dT%H")
        if hour < cutoff:
            continue
        rows = out.setdefault(tid, [])
        rid = a.get("id") or a.get("url")
        if any(r[0] == rid for r in rows):
            continue
        full = a.get("title", "") + " " + (a.get("summary") or "")
        rows.append([rid, hour, (a.get("press") or "")[:20],
                     1 if (a.get("relevance") or 0) >= 14 else 0,
                     1 if any(w in full for w in STRUCT_WORDS) else 0,
                     1 if any(w in a.get("title", "") for w in BURST_WORDS) else 0])

    total = sum(len(v) for v in out.values())
    if total > HISTORY_MAX_ROWS:
        flat = [(r[1], tid, r) for tid, rows in out.items() for r in rows]
        flat.sort(key=lambda x: x[0])
        drop = set(id(r) for _h, _t, r in flat[: total - HISTORY_MAX_ROWS])
        for tid in list(out):
            out[tid] = [r for r in out[tid] if id(r) not in drop]
            if not out[tid]:
                del out[tid]
    return out

def build_themes_rank(kept: list, now: datetime, history: dict | None = None):
    history = history or {}
    by_theme = {}
    for a in kept:
        if a.get("theme") == "etc":
            continue
        by_theme.setdefault(a["theme"], []).append(a)

    rows = []
    for tid, arts in by_theme.items():
        arts = sorted(arts, key=lambda a: a.get("time") or "", reverse=True)
        times = [t for t in (to_dt(a.get("time")) for a in arts) if t]
        span = round((max(times) - min(times)).total_seconds() / 3600.0, 1) if len(times) > 1 else 0.0
        n6, hot = 0, 0

        hist = history.get(tid) or []
        pool = []
        for r in hist:
            t = datetime.strptime(r[1], "%Y-%m-%dT%H").replace(tzinfo=KST)
            pool.append((t, r[2], r[3], r[4], r[5]))
        hint_pool = pool if len(pool) >= len(arts) else flow_pool_from_articles(arts)
        day_n = len(hint_pool)
        day_presses = len({p[1] for p in hint_pool if p[1]})
        pool_times = [p[0] for p in hint_pool]
        n6 = sum(1 for t in pool_times if t >= now - 6 * HOUR)
        hot = sum(p[2] for p in hint_pool)

        rows.append({
            "id": tid,
            "label": THEME_LABEL.get(tid, "기타"),
            "color": THEME_COLOR.get(tid, "#9aa4b2"),
            "count": len(arts),
            "recent_6h": n6,
            "recent_6h_ratio": round(n6 / day_n * 100) if day_n else 0,
            "day_count": day_n,
            "hot": hot,
            "presses": day_presses or len({a.get("press") for a in arts if a.get("press")}),
            "span_hours": span,
            "keywords": theme_keywords(tid, arts),
            "headlines": [{"title": a["title"], "url": a["url"], "press": a.get("press", ""),
                           "time": a.get("time", "")} for a in arts[:2]],
            "leaders": theme_leaders(tid, [{"title": a["title"]} for a in arts[:2]]),
            "hint": flow_hint(hint_pool, now, count=len(arts)),
        })
    rows.sort(key=lambda r: (-r["count"], -r["hot"], -r["recent_6h"]))
    for i, r in enumerate(rows):
        r["rank"] = i + 1
    return rows

ENTITY_MASK = (
    ("한국전력공사", "한전"), ("한국전력", "한전"), ("전력거래소", "전력당국"),
    ("한전KPS", "한전"), ("한전KDN", "한전"), ("한전기술", "한전"),
    ("SK텔레콤", "SKT"), ("SK브로드밴드", "SKT"), ("LG유플러스", "LGU+"),
    ("롯데카드", "롯데"), ("롯데마트", "롯데"), ("롯데이노베이트", "롯데"),
)

SECURITY_CONTEXT = ("개인정보", "유출", "털렸", "털려", "해킹", "보안", "사이버", "랜섬웨어",
                    "악성코드", "피싱", "침해", "정보보호", "딥페이크", "명의도용", "랜섬")

def mask_entities(text: str) -> str:
    for a, b in ENTITY_MASK:
        text = text.replace(a, b)
    return text

def is_security_context(text: str) -> bool:
    return any(w in text for w in SECURITY_CONTEXT)

def _rule(name, themes, strong, kws, stocks):
    return {"name": name, "themes": set(themes), "strong": tuple(strong),
            "kws": tuple(kws), "stocks": list(stocks)}

LEADER_RULES = (
    _rule("cooling", ("cooling", "semiconductor", "earnings", "battery"),
          ("냉각", "공조", "HVAC", "모덱서스", "칠러", "CDU", "액침", "냉동기", "레녹스", "플랙트"),
          ("냉각", "공조", "HVAC", "모덱서스", "칠러", "CDU", "액침", "냉동기", "열관리",
           "레녹스", "플랙트", "냉각탑", "항온수", "공조기"),
          ["워트", "씨케이솔루션", "오텍", "삼성공조", "한중엔시에스", "신성이엔지"]),
    _rule("ai_security", ("aisec", "semiconductor"),
          ("부정행위", "커닝", "스마트안경", "AI 보안", "보안", "해킹", "딥페이크", "피싱",
           "랜섬웨어", "개인정보", "유출", "침해", "정보보호", "악성코드"),
          ("부정행위", "커닝", "스마트안경", "AI 보안", "보안", "해킹", "딥페이크", "위조", "탐지",
           "전수검사", "안경", "개인정보", "유출", "털렸", "털려", "침해", "정보보호", "피싱",
           "사이버", "랜섬웨어", "악성코드", "명의도용"),
          ["지슨", "라온시큐어", "샌즈랩", "한싹", "아톤", "엑스게이트"]),
    _rule("lng", ("battery", "geopolitics", "policy", "earnings"),
          ("알래스카", "가스관", "가스전", "LNG"),
          ("알래스카", "가스관", "가스전", "액화천연가스", "LNG 사업", "LNG 프로젝트"),
          ["동양철관", "하이스틸", "화성밸브", "세아제강"]),
    _rule("north", ("geopolitics", "policy", "earnings"),
          ("남북", "북미", "북한", "개성", "경협", "금강산", "대북"),
          ("남북", "북미", "북한", "김정은", "개성", "경협", "금강산", "대북"),
          ["인디에프", "좋은사람들", "코데즈컴바인", "아난티"]),
    _rule("medical_ai", ("bio", "semiconductor"),
          ("의료 AI", "의료AI", "AI 진단", "진단 AI", "의료기기"),
          ("의료 AI", "의료AI", "AI 진단", "진단 AI", "의료기기"),
          ["루닛", "노을", "뷰노"]),
    _rule("disaster", ("disaster", "policy"),
          ("지진", "재난", "태풍", "호우", "폭설", "한파", "산불", "대피"),
          ("지진", "재난", "태풍", "호우", "폭설", "한파", "산불", "대피", "안전", "소방"),
          ["삼영엠텍", "파라텍", "포메탈"]),
    _rule("nuclear", ("nuclear", "battery", "policy", "defense"),
          ("원전", "원자력", "SMR", "핵발전"),
          ("원전", "원자력", "SMR", "체코 원전", "핵발전", "한수원", "두산에너빌리티"),
          ["두산에너빌리티", "우리기술", "한신기계", "보성파워텍"]),
    _rule("defense", ("defense", "geopolitics"),
          ("방산", "국방", "미사일", "전투기", "K9", "천궁", "전쟁"),
          ("방산", "국방", "미사일", "전투기", "K9", "천궁", "지정학", "전쟁", "이스라엘",
           "우크라이나", "중동"),
          ["LIG넥스원", "빅텍", "스페코", "한일단조"]),
    _rule("robot", ("robot", "semiconductor"),
          ("로봇", "휴머노이드", "자율주행", "피지컬 AI"),
          ("로봇", "휴머노이드", "자율주행", "피지컬 AI"),
          ["레인보우로보틱스", "클로봇", "유일로보틱스", "계양전기"]),
    _rule("battery", ("battery", "earnings"),
          ("2차전지", "이차전지", "배터리", "리튬", "양극재", "음극재"),
          ("2차전지", "이차전지", "배터리", "리튬", "양극재", "음극재"),
          ["에코프로비엠", "리튬포어스", "하이드로리튬"]),
    _rule("semiconductor", ("semiconductor", "earnings"),
          ("반도체", "HBM", "D램", "메모리", "파운드리", "엔비디아"),
          ("반도체", "HBM", "D램", "메모리", "파운드리", "엔비디아", "데이터센터", "AI 인프라",
           "삼전닉스", "삼성전자", "SK하이닉스", "소부장", "웨이퍼"),
          ["한미반도체", "이수페타시스", "가온칩스", "티엘비", "제주반도체"]),
    _rule("power", ("battery", "earnings"),
          ("변압기", "송전", "전력망", "전력기기", "전력설비"),
          ("전력", "변압기", "송전", "전력망", "전력기기"),
          ["HD현대일렉트릭", "LS일렉트릭", "산일전기", "제룡전기"]),
    _rule("finance", ("earnings", "policy", "etc"),
          ("증권", "보험", "상법", "주주환원", "밸류업", "상속세", "증여세", "금융지주", "지주회사"),
          ("증권", "보험", "상법", "주주환원", "밸류업", "상속세", "증여세", "금융지주", "지주회사",
           "코리아 프리미엄", "저평가", "배당 확대"),
          ["SK증권", "미래에셋생명", "롯데손해보험", "한화투자증권", "현대차증권",
           "상상인증권", "코리아에셋투자증권", "한화생명", "흥국화재"]),
    _rule("shipbuilding", ("battery", "earnings", "geopolitics"),
          ("조선", "선박", "LNG선"),
          ("조선", "선박", "LNG선"),
          ["HD한국조선해양", "한화오션", "세진중공업"]),
    _rule("auto", ("battery", "earnings", "geopolitics"),
          ("자동차", "전기차", "완성차"),
          ("자동차", "전기차", "완성차", "부품주"),
          ["현대차", "기아"]),
    _rule("bio", ("bio", "earnings"),
          ("바이오", "제약", "임상", "신약", "CDMO", "기술수출"),
          ("바이오", "제약", "임상", "신약", "CDMO", "기술수출"),
          ["알테오젠", "HLB", "삼성바이오로직스"]),
    _rule("llm", ("semiconductor", "earnings"),
          ("LLM", "챗GPT", "AI 반도체", "AI 팩토리", "AI 데이터센터"),
          ("LLM", "챗GPT", "AI 반도체", "AI 팩토리", "AI 데이터센터"),
          ["네이버", "카카오", "코난테크놀로지", "솔트룩스"]),
    _rule("construction", ("policy", "earnings"),
          ("건설", "재건축", "재개발", "SOC", "인프라"),
          ("건설", "재건축", "재개발", "SOC", "인프라"),
          ["현대건설", "대우건설", "DL이앤씨"]),
    _rule("steel", ("battery", "earnings", "geopolitics"),
          ("철강", "원자재", "철광석", "구리", "니켈"),
          ("철강", "원자재", "철광석", "구리", "니켈"),
          ["POSCO홀딩스", "현대제철"]),
    _rule("space", ("defense", "earnings"),
          ("우주", "위성", "발사체", "누리호"),
          ("우주", "위성", "발사체", "누리호"),
          ["쎄트렉아이", "한국항공우주"]),
    _rule("entertainment", ("policy", "earnings", "etc"),
          ("엔터", "K팝", "음원", "드라마 제작"),
          ("엔터", "K팝", "음원", "드라마 제작"),
          ["하이브", "에스엠", "JYP Ent."]),
)

def _order_stocks(rule: dict, text: str) -> list:
    stocks = list(rule["stocks"])
    if rule["name"] == "ai_security":
        exam = any(k in text for k in ("부정행위", "커닝", "시험", "수능", "스마트안경", "감독"))
        if exam:
            stocks = ["지슨"] + [s for s in stocks if s != "지슨"]
        else:
            stocks = [s for s in stocks if s != "지슨"] + ["지슨"]
    return stocks

def _rule_matches(rule: dict, src: str, title_like: str, theme_id: str | None,
                  security: bool) -> bool:
    strong = any(k in title_like for k in rule["strong"])
    if security and rule["name"] != "ai_security" and not strong:
        return False
    if theme_id in rule["themes"] or theme_id in (None, "etc"):
        return any(k in src for k in rule["kws"])
    return strong and any(k in src for k in rule["kws"])

THEME_LEADERS = {
    "semiconductor": ["한미반도체", "이수페타시스", "가온칩스"],
    "robot": ["레인보우로보틱스", "클로봇", "유일로보틱스"],
    "defense": ["LIG넥스원", "빅텍", "스페코"],
    "bio": ["알테오젠", "HLB", "삼성바이오로직스"],
    "battery": ["에코프로비엠", "리튬포어스", "하이드로리튬"],
    "nuclear": ["두산에너빌리티", "한전기술", "비에이치아이"],
    "policy": ["현대건설", "대우건설"],
    "geopolitics": ["인디에프", "좋은사람들", "코데즈컴바인"],
    "aisec": ["지슨", "라온시큐어", "샌즈랩"],
    "disaster": ["삼영엠텍", "파라텍", "포메탈"],
}

LISTED = (
    "삼성전자", "SK하이닉스", "한미반도체", "이수페타시스", "가온칩스", "티엘비", "제주반도체",
    "이오테크닉스", "HPSP", "네이버", "카카오", "코난테크놀로지", "솔트룩스", "알테오젠",
    "삼성바이오로직스", "셀트리온", "한미약품", "유한양행", "HLB", "루닛", "노을", "뷰노",
    "현대차", "기아", "LG에너지솔루션", "삼성SDI", "에코프로비엠", "포스코퓨처엠", "POSCO홀딩스",
    "현대제철", "HD현대일렉트릭", "LS일렉트릭", "산일전기", "제룡전기", "효성중공업",
    "두산에너빌리티", "한전기술", "우리기술", "한신기계", "보성파워텍", "HD한국조선해양",
    "한화오션", "삼성중공업", "한화에어로스페이스", "LIG넥스원", "현대로템", "한국항공우주",
    "레인보우로보틱스", "두산로보틱스", "클로봇", "유일로보틱스", "계양전기", "빅텍", "스페코",
    "한일단조", "동양철관", "하이스틸", "화성밸브", "세아제강", "한국가스공사", "삼영엠텍",
    "파라텍", "포메탈", "리튬포어스", "하이드로리튬", "지슨", "라온시큐어", "샌즈랩",
    "인디에프", "좋은사람들", "코데즈컴바인", "아난티", "세진중공업", "현대건설", "대우건설",
    "DL이앤씨", "쎄트렉아이", "하이브", "에스엠", "이마트", "아모레퍼시픽", "LG전자",
)

EXAM_ADMIN_MARK = ("고교", "고등학교", "중학교", "초등학교", "기말고사", "중간고사", "논술고사",
                   "논술", "고사장", "수험생", "입시", "교실", "금속탐지기", "감독관", "내신",
                   "채점", "교육청", "시험지", "학생", "수능", "세무사", "자격시험",
                   "부정행위", "커닝")
SEC_INCIDENT_MARK = ("개인정보", "유출", "해킹", "랜섬웨어", "악성코드", "피싱", "침해",
                     "정보보호", "디도스", "서버", "계정", "해커", "과징금", "제재")

def is_exam_admin_story(title: str, lede: str = "") -> bool:
    title = title or ""
    text = title + " " + (lede or "")
    if not any(k in text for k in EXAM_ADMIN_MARK):
        return False
    if any(k in text for k in SEC_INCIDENT_MARK):
        return False
    if any(t in title for t in STRONG_MARKET):
        return False
    if any(c in text for c in LISTED) or any(c in text for c in COMPANIES):
        return False
    return True

def leaders_for(text: str, theme_id: str | None = None, limit: int = 4, named_text: str | None = None):
    for a, b in (("삼전닉스", "삼성전자"), ("LS, 일렉트릭", "LS일렉트릭"), ("LS 일렉트릭", "LS일렉트릭"),
                 ("LS일렉", "LS일렉트릭"), ("한화에어로", "한화에어로스페이스"),
                 ("하닉", "SK하이닉스"), ("삼전", "삼성전자")):
        text = text.replace(a, b)
        if named_text is not None:
            named_text = named_text.replace(a, b)
    text = text.replace("재난문자", "안내문자")
    named_text = None if named_text is None else named_text.replace("재난문자", "안내문자")

    out = []
    title_like = mask_entities(named_text if named_text is not None else text)
    named_src = mask_entities(named_text if named_text is not None else text)
    for name in sorted(LISTED, key=len, reverse=True):
        if name not in named_src:
            continue
        if any(name in o for o in out):
            continue
        out.append(name)
        if len(out) >= limit:
            return out
    if is_exam_admin_story(named_text if named_text is not None else text, text):
        return out
    security = is_security_context(mask_entities(text))
    for source in ((named_text or text), text):
        src = mask_entities(source)
        for rule in LEADER_RULES:
            if not _rule_matches(rule, src, title_like, theme_id, security):
                continue
            for s in _order_stocks(rule, src):
                if s not in out:
                    out.append(s)
                if len(out) >= limit:
                    return out
            return out[:limit]  
    return out

def rel_stocks(text: str, theme_id: str | None = None, named_text: str | None = None, limit: int = 4):
    """관련주 — 기사에 실제로 붙는 테마 규칙(LEADER_RULES)의 종목만, 제목에 이름이 보이면 앞에.

    leaders_for 와 다르게 LISTED(대형주 이름)는 넣지 않는다. 뉴스 카드 아래 '관련주' 줄은
    그 테마에서 실제로 상한가가 난 종목을 보여 주는 자리라, 인수자·고객사 이름만으로는 세우지 않는다.
    """
    src = mask_entities(text or "")
    named = mask_entities(named_text if named_text is not None else (text or ""))
    security = is_security_context(src)
    for rule in LEADER_RULES:
        if not _rule_matches(rule, src, named, theme_id, security):
            continue
        stocks = _order_stocks(rule, src)
        hit = [s for s in stocks if s in named]
        rest = [s for s in stocks if s not in hit]
        return (hit + rest)[:limit]
    return []

def theme_leaders(theme_id: str, headlines: list, limit: int = 4):
    base = list(THEME_LEADERS.get(theme_id, []))
    if base:
        return base[:limit]
    out = []
    for h in headlines or []:
        for name in leaders_for(h.get("title", ""), limit=limit):
            if name not in out:
                out.append(name)
    return out[:limit]

FLASH_LEGACY_URL = ("https://finance.naver.com/news/news_list.naver"
                    "?mode=LSS2D&section_id=101&section_id2=258")
FLASH_API = "https://stock.naver.com/api/domestic/news/list"
FLASH_REFERER = "https://stock.naver.com/news/flashnews"

def fetch_json(url: str, referer: str = FLASH_REFERER, timeout: int = 15, retries: int = 1):
    last = None
    for _ in range(retries + 1):
        try:
            _wait_turn("section")
            req = urllib.request.Request(url, headers={
                "User-Agent": UA,
                "Accept": "application/json, text/plain, */*",
                "Accept-Language": "ko-KR,ko;q=0.9",
                "Referer": referer,
            })
            with urllib.request.urlopen(req, timeout=timeout) as r:
                return json.loads(r.read().decode("utf-8", "ignore"))
        except Exception as e:  
            last = e
    raise RuntimeError(f"json fetch failed: {url} ({last})")

FLASH_LEGACY_ITEM = re.compile(r'class="articleSubject"(.*?)(?=class="articleSubject"|</ul>)', re.S)
FLASH_LEGACY_HREF = re.compile(r'href="[^"]*news_read\.naver\?([^"]+)"')
FLASH_LEGACY_DATE = re.compile(r'class="articleDate"[^>]*>([^<]+)<')
FLASH_LEGACY_PRESS = re.compile(r'class="press"[^>]*>([^<]+)<')
FLASH_LEGACY_TITLE = re.compile(r'>([^<>]{6,})</a>')

def parse_flash_legacy():
    try:
        page = fetch(FLASH_LEGACY_URL, encoding="utf-8", timeout=20)
    except Exception as e:  
        print(f"[warn] flash legacy page failed: {e}", file=sys.stderr)
        return []
    out = []
    for chunk in FLASH_LEGACY_ITEM.findall(page)[:80]:
        m_href = FLASH_LEGACY_HREF.search(chunk)
        m_title = FLASH_LEGACY_TITLE.search(chunk)
        if not (m_href and m_title):
            continue
        qs = urllib.parse.parse_qs(m_href.group(1))
        aid = (qs.get("article_id") or [""])[0]
        oid = (qs.get("office_id") or [""])[0]
        title = " ".join(strip_tags(m_title.group(1)).split())
        if not (aid and oid and title):
            continue
        m_press = FLASH_LEGACY_PRESS.search(chunk)
        out.append({
            "id": f"{oid}/{aid}",
            "title": title,
            "press": strip_tags(m_press.group(1)) if m_press else "",
            "summary": "",
            "url": f"https://n.news.naver.com/article/{oid}/{aid}",
            "raw_time": (FLASH_LEGACY_DATE.search(chunk).group(1).strip()
                         if FLASH_LEGACY_DATE.search(chunk) else ""),
        })
    print(f"[info] flash legacy: {len(out)} items", file=sys.stderr)
    return out

def parse_flash_api():
    out = []
    for page in range(1, FLASH_PAGES + 1):
        url = f"{FLASH_API}?category=FLASHNEWS&page={page}&pageSize={FLASH_PAGE_SIZE}"
        try:
            data = fetch_json(url)
        except Exception as e:  
            print(f"[warn] flash api page {page} failed: {e}", file=sys.stderr)
            break
        arts = data.get("articles") or []
        for a in arts:
            aid, oid = str(a.get("articleId") or ""), str(a.get("officeId") or "")
            title = " ".join((a.get("title") or "").split())
            if not (aid and oid and title):
                continue
            out.append({
                "id": f"{oid}/{aid}",
                "title": html_lib.unescape(title),
                "press": (a.get("officeHname") or "").strip(),
                "summary": make_summary(html_lib.unescape(a.get("subcontent") or ""), 150),
                "url": f"https://n.news.naver.com/article/{oid}/{aid}",
                "raw_time": (a.get("datetime") or "").strip(),
            })
        if len(arts) < FLASH_PAGE_SIZE:
            break
    print(f"[info] flash api: {len(out)} items", file=sys.stderr)
    return out

def flash_time(raw: str, now: datetime):
    raw = (raw or "").strip()
    for fmt in ("%Y-%m-%d %H:%M:%S", "%Y-%m-%d %H:%M"):
        try:
            return datetime.strptime(raw, fmt).replace(tzinfo=KST)
        except ValueError:
            continue
    return now

def collect_flash_news(now: datetime, extra: list | None = None, popular: list | None = None) -> list:
    raw = parse_flash_api()
    if not raw:
        raw = parse_flash_legacy()
    if not raw:  
        raw = list(extra or [])
        for a in raw:
            a.setdefault("raw_time", "")

    seen_titles, seen_tokens, rows = [], [], []
    seen_ids = set()
    for a in raw:
        if a["id"] in seen_ids:
            continue
        seen_ids.add(a["id"])
        title = a["title"]
        if len(title) < 8:
            continue
        if not is_main_relevant({"title": title, "lede": a.get("summary", "")}):
            continue
        if is_near_duplicate(title, seen_titles, seen_tokens):
            continue
        t = flash_time(a.get("raw_time", ""), now)
        age = (now - t).total_seconds() / 60.0
        seen_titles.append(norm_title(title))
        seen_tokens.append(title_tokens(title))
        tid, _tags, _rel = classify({"title": title, "lede": a.get("summary", ""), "weight": 0.9})
        rows.append({
            "id": a["id"],
            "title": title,
            "press": a.get("press", ""),
            "time": t.isoformat(),
            "url": a["url"],
            "summary": a.get("summary", ""),
            "theme": tid,
            "theme_label": THEME_LABEL.get(tid, "기타"),
            "theme_color": THEME_COLOR.get(tid, "#9aa4b2"),
            "age_min": int(max(0, age)),
            "leaders": leaders_for(title + " " + a.get("summary", ""), tid, limit=2,
                                   named_text=title),
            "rel": rel_stocks(title + " " + a.get("summary", ""), tid, named_text=title, limit=3),
        })

    rows.sort(key=lambda r: r["time"], reverse=True)
    fresh = [r for r in rows if r["age_min"] <= FLASH_FRESH_MIN]
    grace = [r for r in rows if FLASH_FRESH_MIN < r["age_min"] <= FLASH_GRACE_MIN]
    older = [r for r in rows if r["age_min"] > FLASH_GRACE_MIN]

    pop_ids = {a.get("id"): (a.get("main_rank") or 9) for a in (popular or [])}
    pop_tokens = [title_tokens(a.get("title", "")) for a in (popular or [])]
    pool = fresh + grace + older
    for r in pool:
        toks = title_tokens(r["title"])
        score = 0.0
        if r["id"] in pop_ids:
            score += 12 - min(8, pop_ids[r["id"]])
        for pt in pop_tokens:
            if toks and pt and len(toks & pt) / max(1, len(toks | pt)) >= 0.34:
                score += 3.5
                break
        same = sum(1 for o in pool if o is not r and toks and
                   len(toks & title_tokens(o["title"])) / max(1, len(toks | title_tokens(o["title"]))) >= 0.34)
        score += min(6, same)
        if r["age_min"] <= 30:
            score += 2.0
        elif r["age_min"] <= FLASH_FRESH_MIN:
            score += 1.0
        r["hot"] = round(score, 2)

    groups: list[list] = []
    for r in sorted(fresh + grace + older, key=lambda r: (-r["hot"], r["time"])):
        for g in groups:
            if any(same_flash_issue(m["title"], r["title"]) for m in g):
                g.append(r)
                break
        else:
            groups.append([r])

    def rep_of(g: list) -> dict:
        window = [r for r in g if r["age_min"] <= FLASH_GRACE_MIN] or g
        top = max(r["hot"] for r in window)
        near_top = [r for r in window if r["hot"] >= top - 1.5]
        return max(near_top, key=lambda r: r["time"])

    for g in groups:  
        g.sort(key=lambda r: (-r["hot"], r["time"]))
        g[0]["_issue_hot"] = g[0]["hot"] + min(3.0, 0.7 * (len(g) - 1))
    groups.sort(key=lambda g: (-g[0]["_issue_hot"], -len(g), g[0]["time"]))
    window_groups = [g for g in groups if min(r["age_min"] for r in g) <= FLASH_GRACE_MIN]

    picked = [rep_of(g) for g in window_groups[:FLASH_MAX]]
    need = min(FLASH_MIN_FRESH, FLASH_MAX) - len(picked)
    if need > 0:  
        for g in groups:
            if len(picked) >= min(FLASH_MIN_FRESH, FLASH_MAX):
                break
            if g in window_groups:
                continue
            picked.append(rep_of(g))

    for r in picked:
        r["fresh"] = r["age_min"] <= FLASH_FRESH_MIN
        r["breaking"] = r["fresh"] and is_breaking(r["title"])
        r.pop("age_min", None)
        r.pop("_issue_hot", None)

    picked.sort(key=lambda r: r["time"], reverse=True)
    fresh_n = sum(1 for r in picked if r.get("fresh"))
    print(f"[info] flash: {len(picked)} cards (최근 {FLASH_FRESH_MIN}분 {fresh_n}건 / "
          f"기사 후보 {len(rows)}건)", file=sys.stderr)
    return picked

ISSUE_STOP = {
    "있다", "한다", "했다", "이번", "오늘", "지난", "위해", "관련", "대한", "그리고", "하지만",
    "이날", "올해", "내년", "모두", "우리", "결국", "단독", "종합", "속보", "이대로", "무슨",
    "이런", "그런", "어떻게", "아직", "다시", "이게", "저게", "그게", "보다", "에서", "으로",
    "까지", "부터", "따라", "대해", "논란", "의혹", "확산", "나온다", "나왔다", "무죄",
}

MAX_ISSUES = 30          
MAX_PER_THEME = 3        
MAX_RELATED = 3          
BREAKING_HOURS = 3       
GOSSIP_SECTIONS = (106, 107)   

CLUSTER_STOP = {"AI", "인공지능"}

def issue_tokens(title: str) -> set:
    t = re.sub(r"\[[^\]]*\]|\([^)]*\)|[“”\"‘’]", " ", title)
    t = re.sub(r"(\d+)\s*천", lambda m: str(int(m.group(1)) * 1000), t)
    t = re.sub(r"(\d+)\s*만", lambda m: str(int(m.group(1)) * 10000), t)
    words = re.findall(r"[가-힣A-Za-z0-9]{2,}", t)
    return {w for w in words if w not in ISSUE_STOP}

def _jac(a: set, b: set) -> float:
    if not a or not b:
        return 0.0
    return len(a & b) / len(a | b)

def cluster_news(items: list, max_df: int = 30):
    freq = {}
    for it in items:
        for t in it["tok"]:
            freq[t] = freq.get(t, 0) + 1
    sigs = [{t for t in it["tok"] if 2 <= freq[t] <= max_df and t not in CLUSTER_STOP} for it in items]

    parent = list(range(len(items)))

    def find(a):
        while parent[a] != a:
            parent[a] = parent[parent[a]]
            a = parent[a]
        return a

    def union(a, b):
        ra, rb = find(a), find(b)
        if ra != rb:
            parent[rb] = ra

    for i in range(len(items)):
        for j in range(i + 1, len(items)):
            shared = sigs[i] & sigs[j]
            jj = _jac(items[i]["tok"], items[j]["tok"])
            if (len(shared) >= 2 and jj >= 0.15) or len(shared) >= 3 or jj >= 0.45:
                union(i, j)

    groups = {}
    for i in range(len(items)):
        groups.setdefault(find(i), []).append(i)
    keys = list(groups)
    if len(keys) > 1:
        reps = {k: set().union(*(sigs[i] for i in groups[k])) for k in keys}
        distinctive = {t for t in freq if freq[t] <= 15}
        for a in range(len(keys)):
            for b in range(a + 1, len(keys)):
                ka, kb = keys[a], keys[b]
                if find(groups[ka][0]) == find(groups[kb][0]):
                    continue
                if len((reps[ka] & reps[kb]) & distinctive) >= 3:
                    union(groups[ka][0], groups[kb][0])

    out = {}
    for i in range(len(items)):
        out.setdefault(find(i), []).append(items[i])
    return list(out.values())

def _fresh(a: dict, now: datetime, hours: int = BREAKING_HOURS) -> bool:
    t = to_dt(a.get("time"))
    return bool(t) and (now - t).total_seconds() <= hours * 3600

def _age_penalty(age_h: float) -> int:
    if age_h <= BREAKING_HOURS:
        return 0
    if age_h <= 6:
        return 1
    if age_h <= 9:
        return 2
    if age_h <= 12:
        return 3
    return 5

def _card_breaking(card: dict, now: datetime) -> bool:
    members = card.get("_members") or [card]
    if is_breaking(card.get("title") or "") and _fresh(card, now):
        return True
    for a in members:
        if a.get("id") == card.get("id"):
            continue      
        if is_breaking(a.get("title") or "") and _fresh(a, now):
            return True
    return False

def is_gossip_card(card: dict) -> bool:
    text = ((card.get("title") or "") + " " +
            (card.get("summary") or card.get("_lede") or ""))
    if is_gossip(text):
        return True
    if has_market_anchor(text):
        return False
    if card.get("_naver_section") in GOSSIP_SECTIONS:
        return True
    return card.get("_naver_service") == "entertain"

def build_issues(cands: list, now: datetime):
    for a in cands:
        a["tok"] = issue_tokens(a["title"])
    groups = cluster_news(cands)

    cards = []
    for g in groups:
        g.sort(key=lambda a: (a.get("main_rank") or 99, -(a.get("relevance") or 0)))
        rep = g[0]
        presses, plist = [], []
        for a in g:
            p = a.get("press")
            if p and p not in presses:
                presses.append(p)
                plist.append(p)
        best_rank = min((a.get("main_rank") or 99) for a in g)

        related = []
        used = {rep.get("press")}
        for a in g[1:]:
            if a.get("press") in used:
                continue
            used.add(a.get("press"))
            related.append({"title": a["title"], "press": a.get("press", ""),
                            "url": a["url"], "time": a.get("time", "")})
            if len(related) >= MAX_RELATED:
                break

        lede = rep.get("lede") or ""
        if not lede:
            for a in g:
                if a.get("lede"):
                    lede = a["lede"]
                    break

        cards.append({
            "id": rep["id"],
            "title": rep["title"],
            "url": rep["url"],
            "press": rep.get("press", ""),
            "time": rep.get("time", ""),
            "section": rep.get("section", ""),
            "source": rep.get("source", "section"),
            "main_rank": None if best_rank == 99 else best_rank,
            "theme": rep.get("theme", "etc"),
            "theme_label": rep.get("theme_label", "기타"),
            "tags": rep.get("tags", []),
            "presses": len(presses),
            "press_list": plist[:6],
            "related": related,
            "article_count": len(g),
            "breaking": any(is_breaking(a["title"]) and _fresh(a, now) for a in g),
            "relevance": (rep.get("relevance") or 0) + min(24, max(0, len(presses) - 1) * 3),
            "civic": any(a.get("source") in ("civic", "press") for a in g),
            "_members": g,
            "_lede": lede,
        })

    def attach_link(c: dict):
        text = " ".join([c.get("title") or "", c.get("_lede") or c.get("summary") or ""])
        hits = theme_link(text)
        c["_link"] = {"score": hits[0][0] if hits else 0.0,
                      "theme": hits[0][1] if hits else "",
                      "kw": hits[0][2] if hits else [],
                      "themes": [h[1] for h in hits[:3]]}

    for c in cards:
        attach_link(c)

    macro_cards = [c for c in cards
                   if is_heavy_macro(c.get("title", ""), c.get("theme", ""),
                                     (c.get("_link") or {}).get("score") or 0.0)]
    macro_cards.sort(key=lambda c: -c.get("presses", 0))
    for c in macro_cards:
        c["_macro_lead"] = False
    for c in macro_cards[:2]:            
        c["_macro_lead"] = True

    def ts(c):
        t = to_dt(c.get("time"))
        return t.timestamp() if t else 0

    def order(c):
        t = to_dt(c.get("time"))
        age_h = ((now - t).total_seconds() / 3600.0) if t else 24.0
        link = (c.get("_link") or {}).get("score") or 0.0
        presses = c.get("presses", 0)
        bonus = 0.0
        if link >= 1.2:                                   
            bonus += min(4.5, 1.1 * link) * (1.0 if presses >= 2 else 0.5)
        if c.get("civic") and presses >= 2:               
            bonus += min(3.0, 0.7 * presses)
        if (link < 1.2 and presses >= 3
                and not is_heavy_macro(c.get("title", ""), c.get("theme", ""), link)):
            bonus += min(4.0, 1.0 * presses)
        if is_heavy_macro(c.get("title", ""), c.get("theme", ""), link):
            bonus -= 0.5 if c.get("_macro_lead") else 5.0
        return (0 if c.get("breaking") else 1,
                -(c.get("presses", 0) - _age_penalty(age_h)) - bonus, -ts(c))

    cards.sort(key=order)

    limit = min(MAX_ISSUES, MAX_ARTICLES)
    enriched_ids: set[str] = set()

    def pick_limited(items: list) -> list:
        per_theme, out = {}, []
        for c in items:
            n = per_theme.get(c["theme"], 0)
            if n >= MAX_PER_THEME:
                continue
            per_theme[c["theme"]] = n + 1
            out.append(c)
            if len(out) >= limit:
                break
        return out

    def enrich_selected(items: list) -> None:
        budget = ARTICLE_LIMIT - len(enriched_ids)
        todo = [c for c in items if c["id"] not in enriched_ids][:max(0, budget)]
        if not todo:
            return
        targets = []
        for c in todo:
            enriched_ids.add(c["id"])
            t = {"id": c["id"], "url": c["url"], "lede": c.get("_lede") or "", "time": c.get("time", "")}
            if c.get("source") == "main":
                t["source"] = "main"
            targets.append((c, t))
        with ThreadPoolExecutor(max_workers=ARTICLE_FETCH_WORKERS) as pool:
            list(pool.map(lambda p: enrich(p[1]), targets))
        for c, t in targets:
            if t.get("time"):
                c["time"] = t["time"]
            c["summary"] = make_summary(t.get("lede") or t.get("body_lead") or c.get("_lede") or "")
            c["leaders"] = leaders_for(c["title"] + " " + c["summary"], c["theme"],
                                       named_text=c["title"] + " " + " ".join(c["tags"]))
            c["_naver_section"] = t.get("naver_section")
            c["_naver_service"] = t.get("naver_service")

    enrich_selected(pick_limited(cards))

    kept_cards, gossip_dropped = [], []
    for c in cards:
        if is_gossip_card(c):
            gossip_dropped.append(c["title"])
            continue
        if not c.get("summary"):
            c["summary"] = make_summary(c.get("_lede") or "")
            c["leaders"] = leaders_for(c["title"] + " " + c["summary"], c["theme"],
                                       named_text=c["title"] + " " + " ".join(c["tags"]))
        c["breaking"] = _card_breaking(c, now)
        kept_cards.append(c)
    cards = kept_cards
    if gossip_dropped:
        print(f"[info] gossip dropped: {len(gossip_dropped)} → {gossip_dropped[:2]}", file=sys.stderr)

    for c in cards:                 
        attach_link(c)
    cards.sort(key=order)
    cards = pick_limited(cards)

    need = [c for c in cards if not c.get("summary")]
    if need:
        enrich_selected(need)
        for c in need:
            c["breaking"] = _card_breaking(c, now)
        cards.sort(key=order)

    for i, c in enumerate(cards):
        c["issue_rank"] = i + 1
        # 2026-12-06 v225 — 요약이 붙기 전에 분류된 기사가 냉각·공조 기사면 그 테마로 바로잡는다
        #   (제목만 보고 '반도체·AI'로 가 있던 모덱서스 인수 기사가 대표 사례).
        if c.get("theme") != "cooling" and c.get("summary"):
            tid2, _tags2, _rel2 = classify({"title": c.get("title", ""),
                                            "lede": c.get("summary", ""), "weight": 0.9})
            if tid2 == "cooling":
                c["theme"] = "cooling"
                c["theme_label"] = THEME_LABEL.get("cooling", "냉각·공조")
        c["rel"] = rel_stocks(c.get("title", "") + " " + (c.get("summary") or ""), c.get("theme"),
                              named_text=c.get("title", "") + " " + " ".join(c.get("tags") or []), limit=4)
        c["db_themes"] = (c.get("_link") or {}).get("themes") or []
        c["lv"] = card_level(c, c.get("_link"))      
        c.pop("_members", None)
        c.pop("_lede", None)
        c.pop("_link", None)
    print(f"[info] issues: {len(cards)} cards (max {limit})", file=sys.stderr)
    return cards

UPPER_RANK_API = ("https://stock.naver.com/api/domestic/market/stock/default"
                  "?tradeType=KRX&marketType={market}&orderType=up&startIdx=0&pageSize=100")
UPPER_MARKETS = (("KOSPI", "코스피"), ("KOSDAQ", "코스닥"))
UPPER_STATUS_API = "https://stock.naver.com/api/stockSecurity/exchanges/market-status?exchanges=krx"
UPPER_REFERER = "https://stock.naver.com/market/stock/kr/stocklist/upper"
STOCK_NEWS_API = "https://m.stock.naver.com/api/news/stock/{code}?pageSize=30&page=1"
STOCK_NEWS_REFERER = "https://m.stock.naver.com/"
GOOGLE_RSS_API = "https://news.google.com/rss/search?q={q}&hl=ko&gl=KR&ceid=KR:ko"
UPPER_WORKERS = 6           
UPPER_MIN_RATE = 15.0       

UPPER_THEME_HINTS = (
    ("엔터·K콘텐츠", ("한한령", "엔터", "K팝", "케이팝", "드라마", "콘텐츠", "방송", "연예", "아이돌")),
    ("로봇·휴머노이드", ("휴머노이드", "로봇", "로보틱스", "피지컬 AI", "자율주행")),
    ("바이오·임상", ("임상", "치매", "신약", "항암", "바이오", "FDA", "품목허가", "기술수출")),
    ("스마트팜·농업", ("스마트팜", "농업", "온실", "농식품", "원예")),
    ("게임", ("게임", "신작", "퍼블리싱")),
    ("반도체·장비", ("반도체", "HBM", "D램", "파운드리", "웨이퍼", "노광", "장비")),
    ("2차전지·배터리", ("2차전지", "배터리", "양극재", "음극재", "전고체")),
    ("원전·전력", ("원전", "SMR", "전력", "송전", "태양광", "풍력")),
    ("방산·조선", ("방산", "국방", "함정", "조선")),
    ("화장품·뷰티", ("화장품", "뷰티")),
    ("여행·유통", ("여행", "호텔", "면세", "카지노", "유통")),
    ("AI·데이터센터", ("데이터센터", "클라우드", "GPU", "인공지능", "AI")),
    ("상장 유지·관리종목", ("상장폐지", "상폐", "관리종목", "시총 미달", "퇴출", "유예")),
    ("유상증자·공모", ("유상증자", "공모", "청약", "전환사채", "CB")),
    ("정책·규제", ("정책", "규제", "법안", "국회", "정부 지원")),
)

def _won(n) -> str:
    try:
        n = int(n)
    except (TypeError, ValueError):
        return ""
    if n <= 0:
        return ""
    if n >= 1_000_000_000_000:
        v = n / 1_000_000_000_000
        return (f"{v:.1f}".rstrip("0").rstrip(".")) + "조"
    if n >= 100_000_000:
        return f"{round(n / 100_000_000):,}억"
    if n >= 10_000:
        return f"{round(n / 10_000):,}만"
    return f"{n:,}"

def _prev_weekday(d):
    d = d - timedelta(days=1)
    while d.weekday() >= 5:
        d -= timedelta(days=1)
    return d

def upper_market_status(now: datetime) -> dict:
    info = {"base_date": now.date().isoformat(), "session": "", "is_today": True,
            "trading_day": True, "from_api": False}
    try:
        data = fetch_json(UPPER_STATUS_API, referer=UPPER_REFERER, timeout=12)
        for ex in (data or {}).get("exchanges", []):
            if str(ex.get("exchange", "")).lower() != "krx":
                continue
            for st in ex.get("statuses", []):
                if st.get("marketType") not in ("KOSPI", "KOSDAQ"):
                    continue
                latest = st.get("latest") or {}
                today = st.get("today") or {}
                base = str(latest.get("tradeBaseAt") or today.get("date") or "")
                if base:
                    info["base_date"] = base
                info["session"] = str((latest.get("session") or {}).get("displayLabel") or "")
                info["trading_day"] = bool(today.get("isTradingDay", True))
                info["is_today"] = (info["base_date"] == now.date().isoformat())
                info["from_api"] = True
                break
            if info["from_api"]:
                break
    except Exception as e:  
        print(f"[warn] upper market status: {e}", file=sys.stderr)
    if not info["from_api"]:
        if now.hour < 9:
            info["base_date"] = _prev_weekday(now.date()).isoformat()
        info["is_today"] = (info["base_date"] == now.date().isoformat())
    return info

PREF_RX = re.compile(r"(?:\d)?우[BC]?$")      

def is_preferred(name: str) -> bool:
    nm = str(name or "").strip()
    if not nm:
        return False
    if nm.endswith(("우", "우B", "우C")):
        return True
    return bool(PREF_RX.search(nm))

def fetch_upper_stocks() -> list:
    rows, seen = [], set()
    for market, label in UPPER_MARKETS:
        try:
            data = fetch_json(UPPER_RANK_API.format(market=market), referer=UPPER_REFERER, timeout=15)
        except Exception as e:  
            print(f"[warn] upper rank {market}: {e}", file=sys.stderr)
            continue
        if not isinstance(data, list):
            continue
        for x in data:
            if str(x.get("type") or "ST") == "DR":
                continue
            code = str(x.get("itemcode") or "")
            try:
                price = int(str(x.get("nowPrice") or "0").replace(",", ""))
                limit = int(str(x.get("upperLimitPrice") or "0").replace(",", ""))
                rate = float(str(x.get("prevChangeRate") or "0").replace(",", ""))
            except ValueError:
                continue
            if not price or not limit or price != limit or rate < UPPER_MIN_RATE:
                continue
            if code in seen:
                continue
            seen.add(code)
            try:
                value = int(float(str(x.get("tradeAmount") or "0").replace(",", "")))
                volume = int(float(str(x.get("tradeVolume") or "0").replace(",", "")))
            except ValueError:
                value, volume = 0, 0
            _nm = str(x.get("itemname") or "").strip()
            if is_preferred(_nm):
                continue
            rows.append({
                "name": _nm,
                "code": code,
                "market": "코넥스" if code.startswith("900") else label,
                "price": price,
                "change_rate": round(rate, 2),
                "trading_value": value,
                "volume": volume,
                "session": str(x.get("tradingSessionType") or ""),
            })
    rows.sort(key=lambda r: -r["trading_value"])
    return [r for r in rows if r["name"]]

def naver_stock_news(code: str) -> list:
    out = []
    try:
        blocks = fetch_json(STOCK_NEWS_API.format(code=code), referer=STOCK_NEWS_REFERER, timeout=12)
    except Exception as e:  
        print(f"[warn] stock news {code}: {e}", file=sys.stderr)
        return out
    for b in blocks or []:
        for it in (b or {}).get("items") or []:
            try:
                dt = datetime.strptime(str(it.get("datetime") or ""), "%Y%m%d%H%M").replace(tzinfo=KST)
            except ValueError:
                continue
            out.append({
                "source": "naver",
                "title": html_lib.unescape(str(it.get("titleFull") or it.get("title") or "")).strip(),
                "body": html_lib.unescape(str(it.get("body") or "")).strip(),
                "press": str(it.get("officeName") or "").strip(),
                "dt": dt,
                "url": str(it.get("mobileNewsUrl") or ""),
            })
    return out

def google_news_rss(query: str, when: str = "3d") -> list:
    url = GOOGLE_RSS_API.format(q=urllib.parse.quote(f"{query} when:{when}"))
    try:
        xml = fetch(url, timeout=15)
    except Exception as e:  
        print(f"[warn] google rss '{query}': {e}", file=sys.stderr)
        return []
    out = []
    for raw in re.findall(r"<item>(.*?)</item>", xml, re.S):
        t = re.search(r"<title>(.*?)</title>", raw, re.S)
        link = re.search(r"<link>(.*?)</link>", raw, re.S)
        pub = re.search(r"<pubDate>(.*?)</pubDate>", raw, re.S)
        src = re.search(r'<source url="[^"]*">([^<]*)</source>', raw, re.S)
        desc = re.search(r'<description>(.*?)</description>', raw, re.S)
        press_font = re.search(r'color="#6f6f6f">([^<]*)</font>', html_lib.unescape(desc.group(1)) if desc else "")
        if not (t and link and pub):
            continue
        try:
            dt = parsedate_to_datetime(pub.group(1)).astimezone(KST)
        except (TypeError, ValueError):
            continue
        title = html_lib.unescape(t.group(1)).strip()
        press = html_lib.unescape(src.group(1)).strip() if src else ""
        if not press and press_font:
            press = press_font.group(1).strip()
        if re.match(r"^https?://", press):   
            press = ""
        if " - " in title:   
            head, tail = title.rsplit(" - ", 1)
            if not press or tail.strip() == press:
                title = head.strip()
        out.append({"source": "google", "title": title, "body": "", "press": press,
                    "dt": dt, "url": html_lib.unescape(link.group(1)).strip()})
    return out

def _norm_name(s: str) -> str:
    return re.sub(r"\s+", "", s or "")

def _pick_upper_issue(cands: list, name: str, base_dt: datetime):
    nn = _norm_name(name)
    if not nn:
        return None
    scored = []
    for c in cands:
        if not c.get("dt") or c["dt"] < base_dt:
            continue
        title = c.get("title") or ""
        body = c.get("body") or ""
        in_title = nn in _norm_name(title)
        in_body = nn in _norm_name(body)
        if not (in_title or in_body):   
            continue
        score = 0
        if in_title:
            score += 6
        if in_body:
            score += 1
        if "상한가" in title:
            score += 8   
        if any(k in title for k in ("급등", "폭등", "가격제한폭", "上")):
            score += 2
        if "특징주" in title:
            score += 1
        if re.match(r"^\s*\[[^\]]{1,12}\]\s*" + re.escape(name) + r"\s*[,，]", title):
            score += 3   
        if body:
            score += 5   
        scored.append((score, c))
    if not scored:
        return None
    scored.sort(key=lambda t: (-t[0], -t[1]["dt"].timestamp()))
    best = scored[0][1]
    best = dict(best)
    best["score"] = scored[0][0]
    return best

def _headline_summary(title: str, name: str) -> str:
    s = re.sub(r"^\s*\[[^\]]{1,24}\]\s*", "", title or "")      
    s = re.sub(r"^(?:속보|단독|종합)\s*", "", s)
    s = s.strip(" \"'‘’“”-—·,…")
    if len(s) > 110:
        s = s[:110].rstrip(" ,·-—") + "…"
    return s

def upper_theme(text: str):
    low = (text or "").lower()
    if not low:
        return "", []
    hits = []
    for idx, (label, keywords) in enumerate(UPPER_THEME_HINTS):
        got = [k for k in keywords if k.lower() in low]
        if got:
            hits.append((len(got), idx, label, got))
    if not hits:
        return "", []
    hits.sort(key=lambda t: (-t[0], t[1]))
    return hits[0][2], hits[0][3][:3]

def _pool_candidates(pool: list) -> list:
    out = []
    for c in pool or []:
        for r in [c] + list(c.get("related") or []):
            iso = r.get("time") or ""
            try:
                dt = datetime.fromisoformat(str(iso))
            except ValueError:
                dt = None
            if dt is None:
                continue
            if dt.tzinfo is None:
                dt = dt.replace(tzinfo=KST)
            out.append({"source": "pool", "title": str(r.get("title") or ""),
                        "body": str(r.get("summary") or ""), "press": str(r.get("press") or ""),
                        "dt": dt, "url": str(r.get("url") or "")})
    return out

def build_upper_limits(now: datetime, pool: list | None = None) -> dict:
    status = upper_market_status(now)
    stocks = fetch_upper_stocks()
    try:
        base_dt = datetime.strptime(status["base_date"], "%Y-%m-%d").replace(tzinfo=KST)
    except (KeyError, ValueError):
        base_dt = now.replace(hour=0, minute=0, second=0, microsecond=0)

    pool_c = _pool_candidates(pool or [])

    def work(stock):
        cands = naver_stock_news(stock["code"]) + google_news_rss(f'"{stock["name"]}" 상한가', "3d")
        best = _pick_upper_issue(cands, stock["name"], base_dt)
        if best is None:
            cands += google_news_rss(f'"{stock["name"]}"', "2d")
            best = _pick_upper_issue(cands, stock["name"], base_dt)
        if best is None and pool_c:
            best = _pick_upper_issue(pool_c, stock["name"], base_dt)
        return best

    issues = []
    if stocks:
        with ThreadPoolExecutor(max_workers=UPPER_WORKERS) as ex:
            issues = list(ex.map(work, stocks))

    items = []
    for stock, best in zip(stocks, issues):
        summary, from_where = "", ""
        title = url = press = atime = ""
        if best:
            title = best.get("title") or ""
            url = best.get("url") or ""
            press = best.get("press") or ""
            atime = best["dt"].isoformat() if best.get("dt") else ""
            if best.get("body"):
                summary = make_summary(best["body"], 130)
                from_where = "본문"
            if not summary:
                summary = _headline_summary(title, stock["name"])
                from_where = "제목" if summary else ""
        theme, kws = upper_theme(" ".join([title, summary]))
        items.append({
            **stock,
            "price_text": f"{stock['price']:,}",
            "trading_value_text": _won(stock["trading_value"]),
            "theme": theme,
            "theme_keywords": kws,
            "issue_summary": summary,
            "summary_from": from_where,
            "article_title": title,
            "article_url": url,
            "article_press": press,
            "article_time": atime,
        })

    base = status["base_date"]
    try:
        bdt = datetime.strptime(base, "%Y-%m-%d")
        base_text = f"{bdt.month}/{bdt.day}"
    except ValueError:
        base_text = base

    if status["is_today"]:
        label = f"오늘 {base_text}"
        note = "" if items else "아직 당일 상한가가 집계되지 않았습니다. 장중에 다시 확인해 주세요."
        if items:
            note = "장중에는 현재 상한가 가격에 있는 종목만 표시됩니다."
    else:
        label = f"직전 거래일 {base_text}"
        why = "휴장일" if not status.get("trading_day") else "장 시작 전"
        note = f"{why}이라 직전 거래일 기준입니다."
        if not items:
            note += " 직전 거래일 상한가 종목은 없었습니다."

    print(f"[info] upper limits: {base} {len(items)} stocks", file=sys.stderr)
    return {
        "base_date": base,
        "base_date_text": base_text,
        "label": label,
        "is_today": bool(status["is_today"]),
        "session_label": status.get("session") or "",
        "count": len(items),
        "note": note,
        "items": items,
    }

KR_INDICES = (("KOSPI", "kospi", "코스피", "https://m.stock.naver.com/api/index/KOSPI/basic"),
              ("KOSDAQ", "kosdaq", "코스닥", "https://m.stock.naver.com/api/index/KOSDAQ/basic"))
US_INDICES = ((".IXIC", "nasdaq", "나스닥", "https://api.stock.naver.com/index/.IXIC/basic"),
              (".INX", "sp500", "S&P500", "https://api.stock.naver.com/index/.INX/basic"),
              (".DJI", "dow", "다우", "https://api.stock.naver.com/index/.DJI/basic"))
FUT_KR = (("FUT", "kospi200", "코스피200 선물", "https://m.stock.naver.com/api/index/FUT/basic"),)
FUT_US = (("NQcv1", "nasdaq100", "나스닥100 선물", "https://api.stock.naver.com/futures/NQcv1/basic"),
          ("EScv1", "sp500", "S&P500 선물", "https://api.stock.naver.com/futures/EScv1/basic"),
          ("YMcv1", "dow", "다우 선물", "https://api.stock.naver.com/futures/YMcv1/basic"))
INDEX_REFERER = "https://m.stock.naver.com/"

def _num(s):
    try:
        return float(str(s).replace(",", "").strip())
    except (TypeError, ValueError):
        return None

def _kst_hm(iso) -> str:
    try:
        dt = datetime.fromisoformat(str(iso))
    except (TypeError, ValueError):
        return ""
    if dt.tzinfo is None:
        dt = dt.replace(tzinfo=KST)
    return dt.astimezone(KST).strftime("%m-%d %H:%M")

def fetch_index(code: str, field: str, name: str, url: str):
    try:
        d = fetch_json(url, referer=INDEX_REFERER, timeout=10, retries=2)
    except Exception as e:  
        print(f"[warn] index {code}: {e}", file=sys.stderr)
        return None
    chg = _num(d.get("fluctuationsRatio"))
    if chg is None:
        print(f"[warn] index {code}: no fluctuationsRatio", file=sys.stderr)
        return None
    return {"code": code, "field": field, "name": name, "value": _num(d.get("closePrice")),
            "chg": round(chg, 2), "status": (d.get("marketStatus") or "").upper() or None,
            "as_of": d.get("localTradedAt"), "as_of_kst": _kst_hm(d.get("localTradedAt"))}

def _rows_text(rows) -> str:
    return " · ".join(f"{r['name']} {r['chg']:+.2f}%" for r in rows)

def fetch_future(code: str, field: str, name: str, url: str):
    try:
        d = fetch_json(url, referer=INDEX_REFERER, timeout=10, retries=2)
    except Exception as e:  
        print(f"[warn] futures {code}: {e}", file=sys.stderr)
        return None
    chg = _num(d.get("fluctuationsRatio"))
    if chg is None:
        print(f"[warn] futures {code}: no fluctuationsRatio", file=sys.stderr)
        return None
    return {"code": code, "field": field, "name": (d.get("stockName") or name),
            "value": _num(d.get("closePrice")), "chg": round(chg, 2),
            "status": (d.get("marketStatus") or "").upper() or None,
            "as_of": d.get("localTradedAt"), "as_of_kst": _kst_hm(d.get("localTradedAt"))}

def build_futures(specs) -> dict | None:
    rows = [r for r in (fetch_future(*s) for s in specs) if r]
    if not rows:
        return None
    newest = max(rows, key=lambda r: str(r.get("as_of") or ""))
    out = {"as_of_kst": newest.get("as_of_kst") or ""}
    for r in rows:
        out[r["field"]] = {"name": r["name"], "value": r.get("value"), "chg": r["chg"],
                           "status": r.get("status"), "as_of": r.get("as_of")}
    return out

def _mood_out(rows, key: str, label: str, why: str, avg: float, live: bool) -> dict:
    newest = max(rows, key=lambda r: str(r.get("as_of") or ""))
    out = {"key": key, "label": label, "why": why, "avg": round(avg, 2), "live": live,
           "as_of_kst": newest.get("as_of_kst") or ""}
    for r in rows:
        out[r["field"]] = {"name": r["name"], "value": r.get("value"), "chg": r["chg"],
                           "status": r.get("status"), "as_of": r.get("as_of")}
    return out

def judge_kr_mood(rows) -> dict | None:
    if not rows:
        return None
    chgs = [r["chg"] for r in rows]
    avg = sum(chgs) / len(chgs)
    if all(c < 0 for c in chgs):
        key, label = "bad", "악재"
    elif all(c > 0 for c in chgs):
        key, label = "good", "호재"
    elif avg <= -0.6:
        key, label = "bad", "악재"
    elif avg >= 0.6:
        key, label = "good", "호재"
    else:
        key, label = "mid", "혼조"
    live = any(abs(c) >= 0.005 for c in chgs)  
    return _mood_out(rows, key, label, f"{_rows_text(rows)} (평균 {avg:+.2f}%)", avg, live)

def judge_us_mood(rows) -> dict | None:
    if not rows:
        return None
    chgs = [r["chg"] for r in rows]
    avg = sum(chgs) / len(chgs)
    mixed = any(c > 0 for c in chgs) and any(c < 0 for c in chgs)
    if mixed:
        key, label = "mid", "혼조"
    elif avg >= 0.5:
        key, label = "good", "호재"
    elif avg <= -0.5:
        key, label = "bad", "악재"
    else:
        key, label = "mid", "혼조"
    live = any(abs(c) >= 0.005 for c in chgs)
    return _mood_out(rows, key, label, f"{_rows_text(rows)} (평균 {avg:+.2f}%)", avg, live)

def build_market_mood(now: datetime) -> dict:
    kr_rows = [r for r in (fetch_index(*x) for x in KR_INDICES) if r]
    us_rows = [r for r in (fetch_index(*x) for x in US_INDICES) if r]
    kr_fut = build_futures(FUT_KR)
    us_fut = build_futures(FUT_US)
    kr = judge_kr_mood(kr_rows)
    us = judge_us_mood(us_rows)
    if kr:
        print(f"[info] market mood KR={kr['label']} ({kr['why']})", file=sys.stderr)
    else:
        print("[warn] market mood KR: 지수 조회 실패 — 화면은 뉴스 분위기로 대체", file=sys.stderr)
    if us:
        print(f"[info] market mood US={us['label']} ({us['why']}, {us['as_of_kst']} 기준)", file=sys.stderr)
    for tag, blk in (("KR", kr_fut), ("US", us_fut)):
        if blk:
            parts = [f"{v['name']} {v['chg']:+.2f}%" for k, v in blk.items() if k != "as_of_kst"]
            print(f"[info] futures {tag}: " + " · ".join(parts) + f" ({blk.get('as_of_kst')} 기준)", file=sys.stderr)
        else:
            print(f"[warn] futures {tag}: 조회 실패 — 화면은 선물 구역을 비워 둔다", file=sys.stderr)
    if kr:
        kr["futures"] = kr_fut
    if us:
        us["futures"] = us_fut
    return {"generated_at": now.isoformat(), "kr": kr, "us": us,
            "futures": {"kr": kr_fut, "us": us_fut}}

def build(out_path: str):
    now = datetime.now(KST)
    print(f"[info] settings: ARTICLE_LIMIT={ARTICLE_LIMIT} ARTICLE_FETCH_WORKERS={ARTICLE_FETCH_WORKERS} "
          f"MAX_ARTICLES={MAX_ARTICLES} SECTION_DELAY={SECTION_DELAY}s ARTICLE_DELAY={ARTICLE_DELAY}s",
          file=sys.stderr)
    raw = []
    for sid, name, weight in SECTIONS:
        raw.extend(parse_section(sid, name, weight))
    section_count = len(raw)
    for sid, name, weight in CIVIC_SECTIONS:
        got = parse_section(sid, name, weight)
        for a in got:
            a["source"] = "civic"
        raw.extend(got)
    civic_count = sum(1 for a in raw if a.get("source") == "civic")
    ytn_items = collect_ytn(now)
    raw.extend(ytn_items)
    tv_items = collect_tv(now)
    raw.extend(tv_items)
    main_items = parse_main_ranking(now)
    raw.extend(main_items)

    merged = {}
    for a in raw:
        cur = merged.get(a["id"])
        if cur is None:
            merged[a["id"]] = a
            continue
        if a["weight"] > cur["weight"]:
            cur["weight"] = a["weight"]
            cur["section"] = a["section"]
        if a.get("source") == "main":
            cur["source"] = "main"
            cur["main_rank"] = a.get("main_rank")
            cur["press_id"] = a.get("press_id", "")
        if len(a.get("lede", "")) > len(cur.get("lede", "")):
            cur["lede"] = a["lede"]
        if not cur.get("press"):
            cur["press"] = a.get("press", "")

    candidates, main_dropped = [], 0
    for a in merged.values():
        if any(w in a["title"] for w in ("매매 상위 종목", "상위 종목", "주요 공시")):
            continue
        if a.get("source") == "main":
            if not is_main_relevant(a):
                main_dropped += 1
                continue
        elif a.get("source") in ("civic", "press"):
            if not is_issue_relevant(a):
                continue
        elif a.get("source") == "tv":
            if not is_tv_relevant(a):
                continue
        elif not is_market_relevant(a):
            continue
        tid, tags, rel = classify(a)
        head = a["title"] + " " + a.get("lede", "")
        if (tid == "etc" and rel < MIN_RELEVANCE and not any(t in head for t in MARKET_TERMS)
                and a.get("source") not in ("civic", "press")):
            continue
        a["theme"] = tid
        a["theme_label"] = THEME_LABEL.get(tid, "기타")
        a["tags"] = [t for t in (tags or []) if t != a["title"]][:3]
        a["relevance"] = rel
        candidates.append(a)

    if len(candidates) < 12:
        print("[warn] not enough naver items, using google fallback", file=sys.stderr)
        for g in collect_google_news():
            tid, tags, rel = classify(g)
            g.update(theme=tid, theme_label=THEME_LABEL.get(tid, "기타"), tags=tags[:3],
                     relevance=rel)
            candidates.append(g)

    issues = build_issues(candidates, now)
    kept = issues[:MAX_ARTICLES]
    flash = collect_flash_news(now, extra=candidates, popular=main_items)

    # 2026-12-06 — NEW 딱지: 기사가 **처음 들어온 때**를 자료에 남겨 3시간 동안 NEW 로 보인다.
    #   · 사이트는 20분마다 다시 만들므로, 이 파일 하나가 '직전 회차'와 '처음 본 때'를 그대로 기억한다.
    #   · 첫 회차(이전 파일 없음)에는 아무것도 NEW 로 찍지 않는다 — 전부 새것으로 보이면 딱지가 못이 된다.
    prev = load_prev_doc(out_path)
    prev_seen = {str(k): str(v) for k, v in (prev.get("seen") or {}).items() if k and v}
    seen = dict(prev_seen)
    stamp = now.isoformat(timespec="seconds")
    for a in list(kept) + list(flash):
        aid = str(a.get("id") or "")
        if aid and aid not in seen:
            # 처음 본 기사 — 기사 시각을 처음 본 때로 적는다(예전 기사를 다시 주워 와도 NEW 가 되지 않게).
            seen[aid] = str(a.get("time") or stamp)[:25]
    new_cap = (now - timedelta(minutes=NEW_MIN)).isoformat()
    for a in list(kept) + list(flash):
        first = seen.get(str(a.get("id") or "")) or ""
        a["new"] = bool(first) and first >= new_cap
    cut_seen = (now - timedelta(days=3)).isoformat()
    seen = {k: v for k, v in seen.items() if v >= cut_seen}

    history = update_history(load_history(out_path), kept, now)
    flow = update_flow(seed_flow(load_flow(out_path), history, now), kept, now)
    for c in kept:
        tid = c.get("theme") or "etc"
        if tid == "etc":                       
            c["mc"] = f"{c.get('presses') or 1}-1"
        else:
            c["mc"] = flow_mark(flow, tid, now) or f"{c.get('presses') or 1}-1"
    counts = {}
    for a in kept:
        counts[a["theme"]] = counts.get(a["theme"], 0) + 1
    order = [t[0] for t in THEMES]
    themes = [{"id": tid, "label": THEME_LABEL[tid], "color": THEME_COLOR[tid], "count": counts.get(tid, 0)}
              for tid in order if counts.get(tid)]
    themes.sort(key=lambda t: -t["count"])
    etc = counts.get("etc")
    if etc:
        themes.append({"id": "etc", "label": "기타", "color": "#9aa4b2", "count": etc})

    upper_limits = build_upper_limits(now, kept)

    market_mood = build_market_mood(now)

    payload = {
        "generated_at": now.isoformat(),
        "generated_at_kst": now.strftime("%Y.%m.%d %H:%M"),
        "flash_count": len(flash),
        "flash_fresh_min": FLASH_FRESH_MIN,
        "flash_fresh_count": sum(1 for f in flash if f.get("fresh")),
        "flash_updated": flash[0]["time"] if flash else None,
        "count": len(kept),
        "article_count": sum(c.get("article_count", 1) for c in kept),
        "main_source": {
            "presses": len({a.get("press") for a in main_items if a.get("press")}),
            "collected": len(main_items),
            "dropped": main_dropped,
            "cards": sum(1 for c in kept if c.get("source") == "main"),
            "sections": section_count,
            "civic": civic_count,
            "ytn": len(ytn_items),
            "tv": len(tv_items),
            "tv_cards": sum(1 for c in kept if c.get("source") == "tv"),
            "civic_cards": sum(1 for c in kept if c.get("source") == "civic"),
        },
        "themes": themes,
        "themes_rank": build_themes_rank(kept, now, history),
        "upper_limits": upper_limits,
        "market_mood": market_mood,
        "history": history,
        "flow": flow,
        "seen": seen,
        "flash": flash,
        "issues": [{k: v for k, v in c.items() if not k.startswith("_")} for c in kept],
        "articles": [{k: c.get(k) for k in ("id", "title", "summary", "press", "time", "url",
                                            "theme", "theme_label", "tags", "section", "relevance",
                                            "source", "leaders", "rel", "new", "issue_rank")
                      if c.get(k) is not None} for c in kept],
    }

    os.makedirs(os.path.dirname(out_path), exist_ok=True)
    with open(out_path, "w", encoding="utf-8") as f:
        json.dump(payload, f, ensure_ascii=False, indent=1)
        f.write("\n")
    print(f"[done] flash {len(flash)} / {len(kept)} issues / {payload['article_count']} articles -> {out_path}",
          file=sys.stderr)
    return payload

if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("--out", default="data/news.json")
    args = ap.parse_args()
    build(args.out)
