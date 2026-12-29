// MetaPolitics 독자판에 지표 줄과 기사 끝의 지표 연결을 붙인다.
// 독자판은 이 파일을 부르기만 한다. 자료를 못 받으면 아무것도 넣지 않는다.
(() => {
  const BASE = new URL(".", document.currentScript.src).href;
  const NAME = {rate: "한국은행 기준금리", poll: "대통령·정당 지지율", seat: "국회 의석과 정족수"};
  const css = `
.mp-sections .mpi-tab{display:flex;align-items:center;justify-content:center;white-space:nowrap;text-decoration:none;padding:0;min-width:42px;min-height:51px;font-size:1rem;line-height:1.25;font-weight:500;letter-spacing:-.03em;color:var(--mp-sub,var(--gray))}
.mp-sections .mpi-tab:focus-visible{outline:2px solid var(--ink);outline-offset:2px}
@media(hover:hover){.mp-sections .mpi-tab:hover{color:var(--red)}}
.mpi-nav{display:none}
@media(min-width:768px){.mpi-nav{display:flex;align-items:center;white-space:nowrap;text-decoration:none;color:var(--mp-sub,var(--gray))}}
.mpi-nav:focus-visible,.mp-menu .mpi-go:focus-visible{outline:2px solid var(--ink);outline-offset:2px}
@media(hover:hover){.mpi-nav:hover{color:var(--red)}}
.mp-menu .mpi-go{text-decoration:none}
@media(min-width:768px){.mp-menu .mpi-go{display:none!important}}
.mpi{container-type:inline-size;margin:0 var(--gut);--mpi-up:#b0413a;--mpi-dn:#2a659c;letter-spacing:-.012em}
html[data-theme=dark] .mpi{--mpi-up:#f0897f;--mpi-dn:#7fb6e6}
@media(max-width:530px)and (pointer:coarse){.mpi{margin:0 calc(var(--gut) + 2px) 0 calc(var(--gut) - 2px)}}
.mpi-in{display:flex;align-items:center;gap:26px}
/* INDEX 첫 화면으로 가는 입구. 지표가 바뀌어도 늘 같은 자리에 있다 */
.mpi-all{flex:none;display:flex;align-items:center;gap:5px;min-height:43px;color:var(--ink);text-decoration:none;font-size:12.5px;line-height:20px;font-weight:650;letter-spacing:.02em}
.mpi-all:after{content:"";width:5px;height:5px;border:solid currentColor;border-width:1.4px 1.4px 0 0;transform:rotate(45deg);margin-right:2px;opacity:.65}
@media(hover:hover){.mpi-all:hover{color:var(--red)}}
.mpi-g{flex:1;min-width:0;display:grid;grid-template-columns:repeat(4,auto);justify-content:space-between;column-gap:8px}
.mpi-g a{display:grid;grid-template-columns:auto 1fr;column-gap:4px;align-items:baseline;padding:13px 0 0;color:inherit;text-decoration:none;white-space:nowrap;font-variant-numeric:tabular-nums}
.mpi-n{font-size:12px;line-height:16px;color:var(--gray)}.mpi-t{font-size:11px;line-height:15px;color:var(--gray)}.mpi-v{font-size:16px;line-height:22px;font-weight:620;letter-spacing:-.02em;color:var(--ink)}.mpi-c{font-size:12px;line-height:16px;color:var(--gray)}
.mpi-n{order:1}.mpi-t{order:2}.mpi-v{order:3;grid-column:1/-1}.mpi-c{order:4;grid-column:1/-1}
.mpi-c[data-w=up]{color:var(--mpi-up)}.mpi-c[data-w=dn]{color:var(--mpi-dn)}.mpi [data-s]{display:none}.mpi-a{margin-right:.28em;font-style:normal;font-size:.8em;vertical-align:.06em}
.mpi-g a:hover .mpi-n{color:var(--ink)}.mpi-g a:focus-visible,.mpi-more a:focus-visible,.mpi-all:focus-visible{outline:2px solid var(--ink);outline-offset:2px}
/* 휴대폰: 한 번에 하나씩, 아래에서 올라와 위로 나간다 */
@container(max-width:619px){.mpi-in{gap:12px;margin-bottom:-12px}.mpi-g{display:block;position:relative;height:50px;overflow:hidden}.mpi-all{min-height:50px}
.mpi-g a{position:absolute;inset:0;grid-template-columns:78px auto 1fr;column-gap:9px;padding:0;transform:translateY(100%);visibility:hidden}
.mpi-g a[data-at]{transition:transform .6s cubic-bezier(.3,.7,.2,1),visibility 0s;visibility:visible}.mpi-g a[data-at=now]{transform:none}.mpi-g a[data-at=out]{transform:translateY(-100%);visibility:hidden;transition:transform .6s cubic-bezier(.3,.7,.2,1),visibility 0s .6s}
.mpi-g a{grid-template-columns:76px auto auto 1fr;align-items:center}
.mpi :is(.mpi-n,.mpi-v,.mpi-c,.mpi-t){order:0;grid-column:auto;font-size:13px;line-height:20px}.mpi .mpi-v{font-size:15px;font-weight:600;letter-spacing:-.012em}.mpi .mpi-t{font-size:12px;justify-self:end}
.mpi-g a:focus-visible{outline-offset:-2px}}
@container(max-width:335px){.mpi-t [data-l]{display:none}.mpi-t [data-s]{display:inline}}
@container(max-width:305px){.mpi-g a{grid-template-columns:46px auto auto 1fr;column-gap:7px}.mpi-n [data-l]{display:none}.mpi-n [data-s]{display:inline}}
@media(prefers-reduced-motion:reduce){.mpi-g a[data-at]{transition:none!important}}
@container(min-width:620px)and (max-width:899px){.mpi-t[data-same]{display:none}}
@container(min-width:800px){.mpi-in{border-bottom:1px solid var(--line)}.mpi-g{column-gap:20px}.mpi-g a{display:flex;gap:7px;height:43px;padding:0}.mpi :is(.mpi-n,.mpi-v,.mpi-c,.mpi-t){order:0;font-size:13px;line-height:43px}.mpi .mpi-v{font-size:15px;font-weight:600;letter-spacing:inherit}.mpi .mpi-t{font-size:12px}}
@container(min-width:620px)and (max-width:1029px){.mpi-t [data-l]{display:none}.mpi-t [data-s]{display:inline}}
.mpi-more{margin:30px 0 0;border-top:1px solid var(--ink)}
.mpi-more b{display:block;padding:13px 0 3px;font-size:1.02rem;font-weight:630;color:var(--ink)}
.mpi-more a{display:flex;justify-content:space-between;align-items:center;gap:12px;min-height:46px;border-bottom:1px solid var(--line);color:var(--ink);text-decoration:none;font-size:1rem;font-weight:550}
.mpi-more a:after{content:"";width:7px;height:7px;border:solid currentColor;border-width:1.6px 1.6px 0 0;transform:rotate(45deg);margin-right:4px;opacity:.6}`;
  const el = (t, c, ...k) => { const e = document.createElement(t); if (c) e.className = c; e.append(...k); return e; };
  const two = (c, long, short) => { const e = el("span", c); for (const [a, x] of [["data-l", long], ["data-s", short]]) { const s = el("span", "", ...[x].flat()); s.setAttribute(a, ""); e.append(s); } return e; };
  const num = (x, n) => x.toLocaleString("ko-KR", {minimumFractionDigits: n, maximumFractionDigits: n});

  const link = (c, ...k) => { const a = el("a", c, ...k); a.href = BASE; a.setAttribute("aria-label", "INDEX, 지표 전체 보기"); return a; };
  function row(items) {
    const box = el("section", "mpi"), grid = el("div", "mpi-g"); box.setAttribute("aria-label", "주요 지표"); box.append(el("div", "mpi-in", grid, link("mpi-all", "INDEX")));
    const last = items.map(m => m.d).sort().at(-1);   // 좁은 화면에서는 남보다 묵은 값에만 날짜를 붙인다
    for (const m of items) {
      const rate = m.u === "%", d = m.v - m.p, q = Math.abs(rate ? d : d / m.p * 100), flat = +q.toFixed(2) === 0, s = () => el("span", "mpi-a", d > 0 ? "▲" : "▼");   // 화살표와 숫자 사이는 .mpi-a의 여백으로 띄운다
      const c = flat ? two("mpi-c", "보합", "보합") : two("mpi-c", [s(), q.toFixed(2) + (rate ? "%p" : "%")], [s(), q.toFixed(rate ? 2 : 1) + (rate ? "" : "%")]);
      if (!flat) c.dataset.w = d > 0 ? "up" : "dn";
      const day = +m.d.slice(6) + "일", a = el("a", "", two("mpi-n", m.n, m.s), two("mpi-v", num(m.v, m.dp) + m.u, num(m.v, m.v >= 1000 ? 0 : m.dp) + m.u), c, two("mpi-t", day + (m.t ? " " + m.t : ""), day));
      if (m.d === last) a.lastChild.dataset.same = "";
      a.setAttribute("aria-label", `${m.n} ${num(m.v, m.dp)}${m.u}, ${flat ? "보합" : (d > 0 ? "오름 " : "내림 ") + q.toFixed(2) + (rate ? "%포인트" : "%")}, ${day}${m.t ? " " + m.t : ""} 기준`);
      a.href = BASE + "#" + m.k; grid.append(a);
    }
    /* 휴대폰에서 하나씩 번갈아 보인다. 손을 대고 있거나 키보드로 고르는 동안, 화면을 보지 않는 동안에는 멈춘다 */
    const all = [...grid.children]; let at = 0, hold = false, since = Date.now();
    const show = n => { if (n === at) return; for (const a of all) delete a.dataset.at; all[at].dataset.at = "out"; all[at = n].dataset.at = "now"; since = Date.now(); };
    all[0].dataset.at = "now";
    box.addEventListener("pointerdown", () => { hold = true; });
    for (const n of ["pointerup", "pointercancel", "pointerleave"]) box.addEventListener(n, () => { hold = false; since = Date.now(); });
    box.addEventListener("focusin", e => { const n = all.indexOf(e.target.closest("a")); if (n >= 0 && e.target.matches(":focus-visible")) { hold = true; grid.scrollTop = 0; show(n); } });
    box.addEventListener("focusout", () => { hold = false; since = Date.now(); });
    let seen = false; const tick = setInterval(() => {
      if (box.isConnected) seen = true; else if (seen) return clearInterval(tick);
      if (hold || document.hidden) since = Date.now(); else if (Date.now() - since >= 3800) show((at + 1) % all.length);
    }, 200);
    return box;
  }
  function more(keys, items) {
    const box = el("div", "mpi-more", el("b", "", "이 기사와 이어진 지표"));
    box.setAttribute("role", "group"); box.setAttribute("aria-label", "이 기사와 이어진 지표");
    for (const k of keys.slice(0, 3)) { const a = el("a", "", el("span", "", NAME[k] || items.find(m => m.k === k)?.n || k)); a.href = BASE + "#" + k; box.append(a); }
    return box;
  }
  /* 이웃한 메뉴의 글자 크기와 굵기를 화면 폭마다 그대로 따른다 */
  function match() {
    const put = (a, by, ks) => { if (!a || !by) return; const c = getComputedStyle(by); for (const k of ks) a.style[k] = c[k]; };
    const near = document.querySelector("#root .mp-sections button:not([aria-current]):not(.mp-prism-tab)");
    put(document.querySelector("#root .mpi-tab"), near, ["fontSize", "fontWeight", "minHeight", "minWidth", "paddingInline"]);
    put(document.querySelector("#root .mpi-nav"), document.querySelector("#root .mp-menu-row > nav button:not([aria-current])"), ["fontSize", "fontWeight", "letterSpacing", "lineHeight", "minHeight", "paddingInline"]);
  }
  addEventListener("resize", match);
  /* 위쪽 탭의 PRISM 뒤에 인물을 넣는다. 지표는 글이 아니라 자료라서 탭에 두지 않고(2026-12-30), 지표 줄 끝과 메뉴에 INDEX로 둔다.
     넓은 화면은 오른쪽 메뉴의 GLOBE 뒤, 휴대폰은 메뉴 창의 소개 앞이다. 메뉴가 다시 그려져도 그때마다 제자리에 둔다 */
  function menu() {
    const root = document.getElementById("root"), prism = root.querySelector(".mp-sections .mp-prism-tab");
    if (prism && !prism.nextElementSibling?.matches(".mpi-tab")) {
      const w = root.querySelector(".mpi-tab") || el("a", "mpi-tab", el("span", "", "인물"));
      w.href = "/profile/"; prism.after(w); match();
      dispatchEvent(new Event("resize"));   // 고른 메뉴 밑의 줄이 새 자리를 다시 재게 한다
    }
    const globe = [...root.querySelectorAll(".mp-menu-row > nav button")].find(b => b.textContent.trim() === "GLOBE");
    if (globe && !globe.nextElementSibling?.matches(".mpi-nav")) { globe.after(root.querySelector(".mpi-nav") || link("mpi-nav", "INDEX")); match(); }
    const go = root.querySelector(".mp-menu .mp-menu-go");
    if (go && !go.matches(".mpi-go")) { const a = link("mp-menu-go mpi-go", "INDEX"), v = go.querySelector("svg"); if (v) a.append(v.cloneNode(true)); go.before(a); }
  }
  async function start() {
    let items, of, was = "", due = 0;
    const paint = () => {
      due = 0; if (!items) return;
      const paper = document.querySelector("#root .paper"); if (!paper) return;
      const menu = paper.querySelector(":scope > .mp-menu-row"), had = paper.querySelector(":scope > .mpi");
      if (paper.dataset.mode === "today" && menu) { if (!had) menu.after(row(items)); else if (menu.nextElementSibling !== had) menu.after(had); }
      else had?.remove();
      const route = decodeURIComponent(location.hash.slice(1)), keys = of?.[route], copy = paper.querySelector("article.story > .copy"), old = paper.querySelector(".mpi-more");
      if (old && (old.dataset.for !== route || !copy)) old.remove();
      if (keys?.length && copy && !paper.querySelector(".mpi-more")) { const b = more(keys, items); b.dataset.for = route; copy.after(b); }
    };
    const soon = () => { due ||= requestAnimationFrame(paint); };
    new MutationObserver(soon).observe(document.getElementById("root"), {childList: true, subtree: true, attributes: true, attributeFilter: ["data-mode"]});
    addEventListener("hashchange", soon);
    /* 처음 열 때, 그리고 독자가 당기거나 제호를 눌러 새로고침할 때(mp-pull) 값을 받는다. 달라졌을 때만 다시 그린다 */
    const load = async () => {
      const r = await fetch(BASE + "strip.json", {cache: "no-cache"}); if (!r.ok) return;
      const t = await r.text(); if (t === was) return;
      const j = JSON.parse(t); if (!Array.isArray(j.items) || j.items.length !== 4) return;
      was = t; ({items, of} = j);
      for (const e of document.querySelectorAll("#root .mpi, #root .mpi-more")) e.remove();
      paint();
    };
    addEventListener("mp-pull", () => { load().catch(() => {}); });
    await load();
  }
  document.head.append(el("style", "", css));
  new MutationObserver(menu).observe(document.getElementById("root"), {childList: true, subtree: true}); menu();
  start().catch(() => {});
})();
