const CACHE = 'newsradar-v219';

const SHELL = ['./', './index.html', './manifest.json', './icons/icon-192.png', './data/calendar_shell.json', './data/radar.json'];
const NEWS_KEY = './data/news.json';
const UPPER_KEY = './data/upper_issues.json';

/* 2026-12-05 v219 — 탭 위 한 줄에서 내부 기준 문구를 걷어냈다(잠금 안에서만 그 문구). 이 아래 v218 — ⚡ 발몽 👑 대장은 그 일정 대표 테마 1등으로 고정(수시로 바뀌던 것) · 🐣 졸개는 아직 반응 없는 순 · 탭 위 한 줄 안내만 남기고 긴 설명은 📖 이 탭 보는 법으로 접음. 이 아래 v217 — 📈 추천주: 뉴스 옆 탭. 고른 종목만 담고, 게스트는 종목명 ***** · 진행/마감은 아래로. 이 아래 v216 — 포착 성적을 v214 그대로 되돌린다(거래량·무리 기준은 걷어냄). 이 아래 v214 — 📈 포착 성적(접힌 패널): 게스트는 추천일·진행/마감·누적% 세 칸만, 잠금 안 ⚡ 발몽 탭은 종목명·테마·마감 사유까지. 이 아래 v213 — 📅 테마달력은 깔끔한 카드로(파동 줄·파동 설명서 화면에서 뺐다) · ⚡ 발몽 딱지 통일(👑 대장 1종목 · 자주 상한가 단골 순 · NEW/진 둘뿐 · 낙폭 125봉 고점 기준). 이 아래 v212 — 테마 카드에 🔄 파동(cycle) 요약·이력, 탭마다 접는 설명서(📖 이 탭 보는 법). 이 아래 v211 (#43536·#43578) — 🔥 진위 두 달 무리 반등. 이 아래 v210 (#42891) — 자료·화면은 **항상 네트워크 먼저**, 실패할 때만 캐시.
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
