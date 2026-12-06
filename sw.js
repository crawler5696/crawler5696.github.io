const CACHE = 'newsradar-v226';

const SHELL = ['./', './index.html', './manifest.json', './icons/icon-192.png', './data/calendar_shell.json', './data/radar.json'];
const NEWS_KEY = './data/news.json';
const UPPER_KEY = './data/upper_issues.json';

/* 2026-12-06 v226 — 게스트 화면에서 📖 이 탭 보는 법(추천주·테마달력)과 테마달력 범례·동반테마 한 줄, 추천주 기준일(· 12.04 종가)을 걷어냈다 — 그 글은 잠금 안(private_ui.json)에서만 채운다. 📰 뉴스 탭 위 한 줄은 `직장인을 위해 만들었습니다!` 로 바꿨다. 이 아래 v225 — 새 뉴스에 관련주 똭(뉴스 카드 아래 · 잠금 안 숫자), ⚡ 발몽 `📰 오늘 새 뉴스` 칸, 📈 추천주 새 줄 · 새 뉴스가 부른 테마도 자동 선별, 냉각·공조 테마 편입. 이 아래 v224 — 종목 차트에서 위는 일봉(최근 30봉으로 시작), 아래는 주봉을 같이 그렸다. 종목명·도구는 하나, 테마와 최근 뉴스 세 줄은 차트 바로 위에서 보인다. 이 아래 v223 — 🌙/☀️ 밝기 단추가 탭 줄(🔥 진위) 위를 덮어 가리던 자리를 뉴스보기 줄 오른쪽으로 옮겼다(높이 0 상자에 떠 있던 문제). 이 아래 v222 — 📰 뉴스는 국내 보도만(해외·정부 보도자료 카드와 표시를 걷어냄). 이 아래 v220 — 🎯 레이더는 달 요약 중심으로 간결하게 · 탭별 도움말을 이어지는 흐름에 맞게 정리.
   구버전 캐시는 install·activate 두 번에 걸쳐 곧바로 지운다(폰에 옛 화면이 남지 않게). */
async function purge(keep){
  try{
    const keys = await caches.keys();
    await Promise.all(keys.filter(k => k !== keep).map(k => caches.delete(k)));
  }catch(e){}
}

self.addEventListener('install', e => {
  self.skipWaiting();
  e.waitUntil((async () => {
    await purge(CACHE);
    try{ await caches.open(CACHE).then(c => c.addAll(SHELL.map(u => new Request(u, {cache:'reload'})))); }catch(err){}
  })());
});

self.addEventListener('activate', e => {
  e.waitUntil((async () => {
    await purge(CACHE);
    await self.clients.claim();
  })());
});

/* 같은 출처의 자료(json) · 화면(index.html) — 목록을 세지 않고 전부 네트워크 먼저 간다.
   새 자료 파일이 늘어도 sw.js 를 고칠 필요가 없다. */
const isDataJson = url => /\/data\/[^/]+\.json$/.test(url.pathname);
const isDoc = (req, url) => req.mode === 'navigate' || /\/index\.html$/.test(url.pathname) || url.pathname.endsWith('/');
const isNewsJson = url => /\/data\/news\.json$/.test(url.pathname);

const CAL_KEY = './data/calendar.json';
const CALSHELL_KEY = './data/calendar_shell.json';
const RADAR_KEY = './data/radar.json';
const POPUP_KEY = './data/popup.json';
const DAY_KEY = './data/day125.json';
const PRIV_KEY = './data/private_ui.json';
const MAPPUB_KEY = './data/theme_map_public.json';
const NTHEMES_KEY = './data/news_themes.json';
const TAPPLY_KEY = './data/today_apply.json';
const SCHED_KEY = './data/schedule.json';

function dataKey(url){
  const p = url.pathname;
  if(/\/data\/news\.json$/.test(p)) return NEWS_KEY;
  if(/\/data\/upper_issues\.json$/.test(p)) return UPPER_KEY;
  if(/\/data\/calendar\.json$/.test(p)) return CAL_KEY;
  if(/\/data\/calendar_shell\.json$/.test(p)) return CALSHELL_KEY;
  if(/\/data\/radar\.json$/.test(p)) return RADAR_KEY;
  if(/\/data\/popup\.json$/.test(p)) return POPUP_KEY;
  if(/\/data\/day125\.json$/.test(p)) return DAY_KEY;
  if(/\/data\/private_ui\.json$/.test(p)) return PRIV_KEY;
  if(/\/data\/theme_map_public\.json$/.test(p)) return MAPPUB_KEY;
  if(/\/data\/news_themes\.json$/.test(p)) return NTHEMES_KEY;
  if(/\/data\/today_apply\.json$/.test(p)) return TAPPLY_KEY;
  if(/\/data\/schedule\.json$/.test(p)) return SCHED_KEY;
  return '';
}

async function markCached(res){
  try{
    const h = new Headers(res.headers);
    h.set('x-news-cache', '1');
    h.delete('content-length');
    h.delete('content-encoding');
    return new Response(await res.blob(), {status: res.status, statusText: res.statusText, headers: h});
  }catch(e){ return res; }
}

self.addEventListener('fetch', e => {
  const req = e.request;
  if (req.method !== 'GET') return;
  const url = new URL(req.url);
  if (url.origin !== location.origin) return;
  const data = isDataJson(url);
  const doc = isDoc(req, url);
  const news = isNewsJson(url);

  e.respondWith((async () => {
    /* 화면·자료: 네트워크 먼저(cache:'no-store') — 성공하면 캐시에 덮어쓰고 그대로 준다. */
    if (data || doc) {
      try {
        const fresh = await fetch(req, {cache: 'no-store'});
        if (fresh && fresh.ok && (fresh.type === 'basic' || fresh.type === 'default')) {
          const key = doc ? './index.html' : (dataKey(url) || req);
          const copy = fresh.clone();
          caches.open(CACHE).then(c => c.put(key, copy)).catch(() => {});
        }
        return fresh;
      } catch (err) {
        const hit = await caches.match(req, {ignoreSearch: true})
          || (data ? await caches.match(dataKey(url) || req, {ignoreSearch: true}) : null)
          || (doc ? await caches.match('./index.html', {ignoreSearch: true}) : null);
        if (hit) return news ? await markCached(hit) : hit;
        throw err;
      }
    }
    /* 그 밖(아이콘·manifest)은 캐시 먼저. */
    const hit = await caches.match(req, {ignoreSearch: true});
    if (hit) return hit;
    const fresh = await fetch(req);
    if (fresh && fresh.ok) {
      const copy = fresh.clone();
      caches.open(CACHE).then(c => c.put(req, copy)).catch(() => {});
    }
    return fresh;
  })());
});
