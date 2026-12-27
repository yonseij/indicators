// MetaPolitics 독자판에 지표 줄과 기사 끝의 지표 연결을 붙인다.
// 독자판은 이 파일을 부르기만 한다. 자료를 못 받으면 아무것도 넣지 않는다.
(() => {
  const BASE = new URL(".", document.currentScript.src).href;
  const NAME = {rate: "한국은행 기준금리", poll: "대통령·정당 지지율", seat: "국회 의석과 정족수"};
  const css = `
.mpi{display:grid;grid-template-columns:repeat(4,minmax(0,1fr));margin:0 var(--gut);border-bottom:1px solid var(--line);--mpi-up:#b0413a;--mpi-dn:#2a659c;letter-spacing:-.012em}
html[data-theme=dark] .mpi{--mpi-up:#f0897f;--mpi-dn:#7fb6e6}
.mpi a{display:flex;align-items:baseline;gap:7px;height:43px;line-height:43px;color:inherit;text-decoration:none;white-space:nowrap;font-variant-numeric:tabular-nums}
.mpi-n{font-size:13px;color:var(--gray)}.mpi-v{font-size:15px;font-weight:600;color:var(--ink)}.mpi-c{font-size:13px;color:var(--gray)}.mpi-t{font-size:12px;color:var(--gray)}
.mpi-c[data-w=up]{color:var(--mpi-up)}.mpi-c[data-w=dn]{color:var(--mpi-dn)}.mpi [data-s]{display:none}
.mpi a:hover .mpi-n{color:var(--ink)}.mpi a:focus-visible,.mpi-more a:focus-visible{outline:2px solid var(--ink);outline-offset:2px}
.mpi-more{margin:30px 0 0;border-top:1px solid var(--ink)}
.mpi-more b{display:block;padding:13px 0 3px;font-size:1.02rem;font-weight:630;color:var(--ink)}
.mpi-more a{display:flex;justify-content:space-between;align-items:center;gap:12px;min-height:46px;border-bottom:1px solid var(--line);color:var(--ink);text-decoration:none;font-size:1rem;font-weight:550}
.mpi-more a:after{content:"";width:7px;height:7px;border:solid currentColor;border-width:1.6px 1.6px 0 0;transform:rotate(45deg);margin-right:4px;opacity:.6}
@media(max-width:760px){.mpi{gap:4px}.mpi a{display:grid;grid-template-columns:auto 1fr;grid-template-rows:15px 18px;column-gap:4px;row-gap:1px;height:auto;padding:5px 0 6px;line-height:1.2}
.mpi [data-s]{display:inline}.mpi [data-l]{display:none}.mpi-n{order:1;font-size:11px}.mpi-t{order:2;font-size:10.5px}.mpi-v{order:3;font-size:13px}.mpi-c{order:4;font-size:11px}}
@media(max-width:374px){.mpi-v{font-size:12.5px}.mpi-c{font-size:10.5px;letter-spacing:-.02em}}`;
  const el = (t, c, ...k) => { const e = document.createElement(t); if (c) e.className = c; e.append(...k); return e; };
  const two = (c, long, short) => { const e = el("span", c); for (const [a, x] of [["data-l", long], ["data-s", short]]) { const s = el("span", "", x); s.setAttribute(a, ""); e.append(s); } return e; };
  const num = (x, n) => x.toLocaleString("ko-KR", {minimumFractionDigits: n, maximumFractionDigits: n});

  function row(items) {
    const box = el("section", "mpi"); box.setAttribute("aria-label", "주요 지표");
    for (const m of items) {
      const rate = m.u === "%", d = m.v - m.p, q = Math.abs(rate ? d : d / m.p * 100), flat = +q.toFixed(2) === 0, s = d > 0 ? "▲" : "▼";
      const c = flat ? two("mpi-c", "보합", "보합") : two("mpi-c", s + q.toFixed(2) + (rate ? "%p" : "%"), s + q.toFixed(rate ? 2 : 1) + (rate ? "" : "%"));
      if (!flat) c.dataset.w = d > 0 ? "up" : "dn";
      const day = +m.d.slice(6) + "일", a = el("a", "", two("mpi-n", m.n, m.s), two("mpi-v", num(m.v, m.dp) + m.u, num(m.v, m.v >= 1000 ? 0 : m.dp) + m.u), c, two("mpi-t", day + (m.t ? " " + m.t : ""), day));
      a.href = BASE + "#" + m.k; box.append(a);
    }
    return box;
  }
  function more(keys, items) {
    const box = el("div", "mpi-more", el("b", "", "이 기사와 이어진 지표"));
    box.setAttribute("role", "group"); box.setAttribute("aria-label", "이 기사와 이어진 지표");
    for (const k of keys.slice(0, 3)) { const a = el("a", "", el("span", "", NAME[k] || items.find(m => m.k === k)?.n || k)); a.href = BASE + "#" + k; box.append(a); }
    return box;
  }
  async function start() {
    const r = await fetch(BASE + "strip.json", {cache: "no-cache"});
    if (!r.ok) return;
    const {items, of} = await r.json();
    if (!Array.isArray(items) || items.length !== 4) return;
    document.head.append(el("style", "", css));
    let due = 0;
    const paint = () => {
      due = 0;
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
    addEventListener("hashchange", soon); paint();
  }
  start().catch(() => {});
})();
