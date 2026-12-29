(() => {
const $ = document.getElementById("app"), NS = "http://www.w3.org/2000/svg", DAY = 864e5;
const h = (t, a = {}, ...k) => { const e = document.createElement(t); for (const [n, v] of Object.entries(a)) v == null || v === false || (n === "on" ? e.addEventListener("click", v) : n.startsWith("--") ? e.style.setProperty(n, v) : e.setAttribute(n, v)); e.append(...k.flat(9).filter(x => x != null && x !== false)); return e; };
const s = (t, a = {}, x) => { const e = document.createElementNS(NS, t); for (const [n, v] of Object.entries(a)) e.setAttribute(n, v); if (x != null) e.textContent = x; return e; };
const f = (x, n) => x.toLocaleString("ko-KR", {minimumFractionDigits: n, maximumFractionDigits: n});
const ts = d => Date.UTC(+d.slice(0, 4), +d.slice(4, 6) - 1, +(d.slice(6, 8) || 1));
const md = d => `${+d.slice(4, 6)}. ${+d.slice(6)}.`, ymd = d => `${d.slice(0, 4)}. ${md(d)}`, ym = d => `${d.slice(0, 4)}. ${+d.slice(4, 6)}.`;
const iso = d => d.replace(/-/g, "");
const host = u => { try { return new URL(u).hostname.replace(/^(www|m|mobile)\./, ""); } catch { return "출처"; } };
let A;

/* 등락 */
const diff = (v, p, rate) => { const d = v - p, q = Math.abs(rate ? d : d / p * 100); return +q.toFixed(2) === 0 ? h("span", {}, "보합") : h("span", {class: d > 0 ? "up" : "dn"}, h("span", {class: "ar"}, d > 0 ? "▲" : "▼"), q.toFixed(2) + (rate ? "%p" : "%")); };
/* 그때 또는 그 바로 앞 값 */
const at = (pts, t) => { let r = pts[0]; for (const p of pts) if (ts(p[0]) <= t) r = p; else break; return r; };

/* 선그래프. 계단(step)과 점(dot)을 함께 그린다 */
function chart(lines, o = {}) {
  const small = innerWidth < 760, W = small ? 350 : o.w || 700, H = o.h || (small ? 210 : 260), L = 38, R = o.end ? 78 : 12, T = 10, B = 26, w = W - L - R, hh = H - T - B;
  const all = lines.flatMap(l => l.pts), x0 = o.from ?? Math.min(...all.map(p => ts(p[0]))), x1 = o.to ?? Math.max(...all.map(p => ts(p[0])));
  let lo = o.lo ?? Math.min(...all.map(p => p[1])), hi = o.hi ?? Math.max(...all.map(p => p[1]));
  const raw = (hi - lo || Math.abs(hi) * .1 || 1) / 4, mag = 10 ** Math.floor(Math.log10(raw)), st = o.step || [1, 2, 2.5, 5, 10].map(m => m * mag).find(m => m >= raw);
  lo = Math.floor(lo / st + 1e-9) * st; hi = Math.ceil(hi / st - 1e-9) * st;
  const X = t => L + (t - x0) / (x1 - x0 || 1) * w, Y = v => T + hh - (v - lo) / (hi - lo) * hh, dp = st % 1 ? (st * 10 % 1 ? 2 : 1) : 0;
  const svg = s("svg", {viewBox: `0 0 ${W} ${H}`, role: "img", "aria-label": o.label || ""});
  for (let v = lo; v <= hi + st / 9; v += st) svg.append(s("line", {x1: L, x2: L + w, y1: Y(v), y2: Y(v), stroke: "var(--grid)"}), s("text", {x: L - 7, y: Y(v) + 4, "text-anchor": "end"}, f(v, dp) + (o.u && v + st > hi + st / 9 ? o.u : "")));
  if (o.mark != null) svg.append(s("line", {x1: L, x2: L + w, y1: Y(o.mark), y2: Y(o.mark), stroke: "var(--tick)", "stroke-dasharray": "3 3"}), s("text", {x: L + w, y: Y(o.mark) + 16, "text-anchor": "end"}, o.markText));
  const xs = o.years ? [...new Set(all.map(p => p[0].slice(0, 4)))].filter(y => ts(y + "0101") >= x0 && (!small || y % 2 === 0)).map(y => [ts(y + "0101"), y, "start"]) : [[x0, null, "start"], [x1, null, "end"]];
  const lab = t => { const d = new Date(t).toISOString().slice(0, 10).replace(/-/g, ""); return o.month ? ym(d) : x1 - x0 > 200 * DAY ? ymd(d) : md(d); };
  for (const [t, y, a] of xs) svg.append(s("text", {x: X(t), y: H - 6, "text-anchor": a}, y || lab(t)));
  const ends = lines.map(l => ({l, y: Y(l.pts.at(-1)[1])})).sort((a, b) => a.y - b.y); for (let i = 1; i < ends.length; i++) if (ends[i].y - ends[i - 1].y < 16) ends[i].y = ends[i - 1].y + 16;
  for (const l of lines) {
    let d = ""; l.pts.forEach((p, i) => { const x = X(Math.max(ts(p[0]), x0)).toFixed(1), y = Y(p[1]).toFixed(1); d += i ? o.stairs ? `H${x}V${y}` : `L${x} ${y}` : `M${x} ${y}`; });
    if (o.stairs) d += "H" + X(x1).toFixed(1);
    svg.append(s("path", {d, fill: "none", stroke: l.c, "stroke-width": 2.2, "stroke-linejoin": "round"}));
    for (const p of o.dots ? l.pts : [l.pts.at(-1)]) svg.append(s("circle", {cx: X(o.stairs ? x1 : ts(p[0])), cy: Y(p[1]), r: 4.5, fill: l.c, stroke: "var(--paper)", "stroke-width": 2}));
    if (o.end) svg.append(s("text", {class: "end", x: L + w + 10, y: ends.find(e => e.l === l).y + 4}, l.n + " " + f(l.pts.at(-1)[1], o.dp || 0)));
  }
  const line = s("line", {y1: T, y2: T + hh, stroke: "var(--tick)", visibility: "hidden"}); svg.append(line);
  const tip = h("div", {class: "tip", hidden: ""}), box = h("div", {class: "chart"}, svg, tip);
  const move = e => { const r = svg.getBoundingClientRect(), t = x0 + ((e.clientX - r.left) / r.width * W - L) / w * (x1 - x0), base = lines[0].pts;
    const p = o.stairs ? [new Date(Math.min(Math.max(t, x0), x1)).toISOString().slice(0, 10).replace(/-/g, "")] : base.reduce((a, b) => Math.abs(ts(b[0]) - t) < Math.abs(ts(a[0]) - t) ? b : a), px = X(ts(p[0]));
    line.setAttribute("x1", px); line.setAttribute("x2", px); line.setAttribute("visibility", "visible");
    tip.textContent = (o.month ? ym(p[0]) : ymd(p[0])) + "  " + lines.map(l => (lines.length > 1 ? l.n + " " : "") + f(at(l.pts, ts(p[0]))[1], o.dp || 0) + (o.u || "")).join(" · "); tip.hidden = false;
    tip.style.left = Math.min(Math.max(px / W * r.width, tip.offsetWidth / 2), r.width - tip.offsetWidth / 2) + "px"; };
  svg.addEventListener("pointermove", move); svg.addEventListener("pointerdown", move); svg.addEventListener("pointerleave", () => { tip.hidden = true; line.setAttribute("visibility", "hidden"); });
  return box;
}
const key = L => h("p", {class: "key"}, L.map(l => h("span", {"--k": l.c}, l.long || l.n)));
const reads = (k, t = "함께 읽을 기사") => A.related[k]?.length ? [h("h3", {}, t), h("ul", {class: "reads"}, A.related[k].slice(0, 3).map(r => h("li", {}, h("a", {href: "/metapolitics/#" + r.h}, h("small", {}, `${r.k} · ${md(iso(r.d))}`), r.t))))] : [];
const big = (t, v, n) => h("div", {}, h("dt", {}, t), h("dd", {class: "num"}, v), h("small", {}, n));

/* 지지율. 선거일 전 6일부터 투표 마감까지는 그 기간에 한 조사를 보이지 않는다 */
function poll() {
  const P = A.polls, now = Date.now(), win = P.elections.map(e => ({...e, a: Date.parse(e.date + "T00:00:00+09:00") - 6 * DAY, z: Date.parse(`${e.date}T${e.close}:00+09:00`)})), live = win.find(e => now >= e.a && now < e.z);
  const L = P.polls.filter(p => !(live && Date.parse(p.to + "T23:59:59+09:00") >= live.a)); if (!L.length) return null;
  const z = L.at(-1), y = L.at(-2), when = p => `${md(iso(p.from))}~${+p.to.slice(8)}일`, pts = k => L.map(p => [iso(p.to), p[k]]);
  const two = [{n: "부정", c: "var(--c1)", pts: pts("no")}, {n: "긍정", c: "var(--c0)", pts: pts("yes")}], names = Object.keys(z.party), a = names[0], b = names[1], gap = Math.abs(z.party[a] - z.party[b]);
  const cell = (v, o) => h("td", {}, v == null ? "–" : h("b", {}, v + "%"), o != null && h("small", {class: "wide"}, "직전 " + o + "%"));
  return h("section", {id: "poll"}, h("h2", {}, "대통령 국정운영 평가와 정당 지지도"),
    h("div", {class: "duo"}, h("div", {}, h("dl", {class: "bigs"}, big("잘하고 있다", z.yes + "%", y ? `직전 조사 ${y.yes}%` : ""), big("잘못하고 있다", z.no + "%", y ? `직전 조사 ${y.no}%` : ""), big("모름·무응답", z.dk + "%", y ? `직전 조사 ${y.dk}%` : "")),
      L.length > 1 && chart(two, {lo: 20, hi: 70, step: 10, u: "%", dots: true, end: true, label: "대통령 국정운영 긍정과 부정 평가의 추이"})),
      h("div", {}, h("table", {}, h("thead", {}, h("tr", {}, h("th", {scope: "col"}, "정당"), h("th", {scope: "col"}, md(iso(z.to)) + " 조사"))), h("tbody", {}, names.map(n => h("tr", {}, h("th", {scope: "row"}, n), cell(z.party[n], y?.party[n]))), z.none != null && h("tr", {}, h("th", {scope: "row"}, "지지 정당 없음·모름"), cell(z.none, y?.none)))),
      gap <= z.moe * 2 && h("p", {class: "fine"}, `${a}과 ${b}의 차이 ${gap}%포인트는 오차범위 안이다.`))),
    h("p", {class: "cite"}, `${P.name}. 조사의뢰자: ${P.client}. 조사기관: ${P.agency}. 조사일자: ${ymd(iso(z.from))}~${md(iso(z.to))} 조사방법: ${P.method}. 표본 ${f(z.n, 0)}명, 표본오차 95% 신뢰수준에서 ±${z.moe}%포인트${z.resp ? `, 응답률 ${z.resp}%` : ""}. ${P.notice}.`, live && ` ${live.name} 여론조사 공표 금지 기간(${md(new Date(live.a + 9 * 36e5).toISOString().slice(0, 10).replace(/-/g, ""))}부터) 전에 조사한 결과다.`),
    h("details", {class: "fine"}, h("summary", {}, "지난 조사 모두 보기"), h("div", {class: "scroll"}, h("table", {}, h("thead", {}, h("tr", {}, ["조사일자", "긍정", "부정", "모름", a, b, "표본"].map(x => h("th", {scope: "col"}, x)))), h("tbody", {}, [...L].reverse().map(p => h("tr", {}, h("th", {scope: "row"}, when(p)), [p.yes, p.no, p.dk, p.party[a], p.party[b]].map(v => h("td", {}, v == null ? "–" : v + "%")), h("td", {}, f(p.n, 0)))))) ), h("p", {}, "모두 같은 기관들이 같은 방법으로 한 조사다. 다른 기관의 조사와는 묻는 말과 방법이 달라 한 그래프에 잇지 않는다. 수치를 옮긴 보도: ", z.src.map((u, i) => [i ? ", " : "", h("a", {href: u, rel: "noopener", target: "_blank"}, host(u))]))),
    reads("poll"));
}

/* 의석 */
function seat() {
  const S = A.assembly, T = S.total, on = new Set(S.pick), sum = h("b"), bar = h("div", {class: "bar"}), list = h("ul", {class: "quorum"});
  const Q = [[Math.floor(T / 2) + 1, "대법원장·장관 탄핵소추", "재적 과반", "-50%"], [Math.ceil(T * 3 / 5 - 1e-9), "필리버스터 강제 종결", "재적 5분의 3", "-70%"], [Math.ceil(T * 2 / 3 - 1e-9), "개헌안, 대통령 탄핵소추", "재적 3분의 2", "-30%"]];
  const chips = h("div", {class: "chips", role: "group", "aria-label": "함께 찬성할 정당"}, S.parties.map(p => h("button", {type: "button", "--k": p.c, "data-p": p.name, on: () => { on.has(p.name) ? on.delete(p.name) : on.add(p.name); draw(); }}, `${p.name} ${p.n}`)));
  const draw = () => { const n = S.parties.reduce((a, p) => a + (on.has(p.name) ? p.n : 0), 0); sum.textContent = n + "석";
    for (const b of chips.children) b.setAttribute("aria-pressed", on.has(b.dataset.p));
    bar.replaceChildren(...S.parties.filter(p => on.has(p.name)).map(p => { const e = h("span", {"--k": p.c}); e.style.width = p.n / T * 100 + "%"; return e; }), ...Q.map(([q, , , x]) => { const e = h("i", {"data-n": q, "--x": x}); e.style.left = q / T * 100 + "%"; return e; }));
    list.replaceChildren(...Q.map(([q, t, w]) => h("li", {}, h("span", {}, h("b", {}, q + "석 "), t, h("small", {class: "wide", style: "color:var(--gray)"}, " " + w)), h("span", {class: n >= q ? "yes" : "no"}, n > q ? `충족, ${n - q}석 여유` : n === q ? "꼭 맞음" : `${q - n}석 모자람`)))); };
  draw();
  return h("section", {id: "seat"}, h("h2", {}, "국회 의석과 정족수"), h("div", {class: "duo"}, h("div", {}, chips, h("p", {class: "seatsum", "aria-live": "polite"}, "고른 정당이 모두 찬성하면 ", sum), bar, list), h("div", {}, h("p", {class: "say"}, "정당을 눌러 조합을 바꾸면 어떤 안건까지 통과시킬 수 있는지 보인다. " + S.why), h("p", {class: "say"}, "일반 법안은 재적 과반이 출석하고 출석한 의원의 과반이 찬성하면 통과된다."), reads("seat"))),
    h("p", {class: "fine"}, `재적 ${T}명, ${ymd(iso(S.asof))} 기준. 실제 표결은 당론과 다를 수 있고 무소속 의원의 뜻은 저마다 다르다. 자료: `, S.src.map((u, i) => [i ? ", " : "", h("a", {href: u, rel: "noopener", target: "_blank"}, host(u))])));
}

/* 금리와 물가 */
function rate() {
  const b = A.series.bok, u = A.series.fed, c = A.series.cpi, B = b.pts.at(-1), U = u.pts.at(-1), pb = b.pts.at(-2), y = c.yoy.at(-1), d = U[1] - B[1], end = Date.now(), from = ts("20220101"), cut = p => [[p.filter(x => ts(x[0]) <= from).at(-1) || p[0]].flat(), ...p.filter(x => ts(x[0]) > from)];
  const L = [{n: "미국", long: "미국 연준 정책금리 상단", c: "var(--c1)", pts: cut(u.pts)}, {n: "한국", long: "한국은행 기준금리", c: "var(--c0)", pts: cut(b.pts)}];
  return h("section", {id: "rate"}, h("div", {class: "duo"}, h("div", {}, h("h2", {}, "한국과 미국의 정책금리"), h("dl", {class: "bigs"}, big("한국은행 기준금리", f(B[1], 2) + "%", `${ymd(B[0])} ${f(Math.abs(B[1] - pb[1]), 2)}%p ${B[1] > pb[1] ? "인상" : "인하"}`), big("한미 금리 차", f(Math.abs(d), 2) + "%p", d > 0 ? "미국이 높다(연준 상단 기준)" : d < 0 ? "한국이 높다(연준 상단 기준)" : "같다")), key(L), chart(L, {stairs: true, years: true, from, to: end, lo: 0, hi: 6, step: 2, u: "%", dp: 2, end: true, label: "2022년부터의 한국과 미국 정책금리"}), h("p", {class: "fine"}, "기준금리가 오르면 예금과 대출 금리가 대체로 따라 오르고, 빚을 내 쓰는 돈이 줄어 물가 상승 압력이 낮아진다. 미국 금리가 한국보다 높으면 돈이 미국으로 옮겨 갈 까닭이 생겨 환율에도 영향을 준다. 자료: " + b.src + ", " + u.src + ".", early(b, "한국은행 결정은"), early(u, "연준 결정은"))),
    h("div", {}, h("h2", {}, "소비자물가 상승률"), h("dl", {class: "bigs"}, big(ym(y[0]) + " 지난해 같은 달 대비", f(y[1], 1) + "%", `전달 ${f(c.yoy.at(-2)[1], 1)}%`)), chart([{n: "물가", c: "var(--c0)", pts: c.yoy}], {w: 440, lo: 0, hi: Math.max(4, ...c.yoy.map(p => p[1])), step: 1, u: "%", dp: 1, month: true, mark: 2, markText: "물가안정목표 2%", label: "최근 두 해의 소비자물가 상승률"}), h("p", {class: "fine"}, "한국은행은 물가가 한 해 2% 오르는 상태를 목표로 삼고 금리를 정한다. 자료: " + c.src))), reads("rate"));
}

/* 시장 */
const M = ["kospi", "kosdaq", "krw", "ktb3", "ktb10", "us10", "brent", "wti"];
const SAY = {
  kospi: ["한국거래소 유가증권시장에 상장된 기업들의 주가를 하나로 묶은 지수다. 1980년 1월 4일을 100으로 잡는다.", "오르면 투자자들이 기업의 앞날을 전보다 좋게 본다는 뜻이고, 삼성전자처럼 큰 기업의 움직임에 크게 좌우된다. 국민연금과 가계의 자산, 정부 경제정책에 대한 평가와 이어진다."],
  kosdaq: ["코스닥시장에 상장된 기업들의 주가를 묶은 지수다. 1996년 7월 1일을 1000으로 잡는다.", "기술 기업과 중소·벤처기업이 많아 코스피보다 크게 출렁이는 편이다. 신산업에 돈이 도는지 볼 때 함께 본다."],
  krw: ["1달러를 사는 데 드는 원화다. 여기서는 서울 외환시장의 오후 3시 30분 종가를 쓴다.", "숫자가 오르면 원화의 값이 떨어진 것이다. 수입 물가와 해외에 진 빚의 부담이 커지고, 수출 기업은 같은 달러로 더 많은 원화를 번다. 나라 밖 충격이 한국에 얼마나 닿았는지 먼저 드러나는 숫자다."],
  ktb3: ["정부가 3년 동안 돈을 빌리며 주는 이자의 시장 금리다.", "한국은행이 앞으로 금리를 어떻게 움직일지에 대한 시장의 예상이 담긴다. 기준금리보다 먼저 움직이는 때가 많다."],
  ktb10: ["정부가 10년 동안 돈을 빌리며 주는 이자의 시장 금리다.", "먼 앞날의 성장과 물가, 나랏빚에 대한 시장의 판단이 담긴다. 오르면 정부가 새로 빌릴 때 치를 이자가 는다."],
  us10: ["미국 정부가 10년 동안 돈을 빌리며 주는 이자의 시장 금리다. 세계 여러 금리의 기준이 된다.", "오르면 세계의 돈이 미국으로 몰리기 쉽고, 다른 나라의 환율과 대출 금리에도 부담이 된다. 미국의 재정과 통화정책을 시장이 어떻게 보는지 읽을 수 있다."],
  brent: ["북해에서 나는 원유의 가격으로, 1배럴에 몇 달러인지를 나타낸다. 세계 원유 거래에서 기준값으로 널리 쓴다.", "오르면 한국처럼 원유를 수입하는 나라의 수입 비용과 물가가 함께 오르기 쉽다. 산유국의 감산이나 중동의 충돌이 먼저 드러난다. 뉴스에는 흔히 앞날에 넘겨받기로 하고 미리 정하는 선물 가격이 나온다. 바로 사고파는 현물 가격과는 조금 다를 수 있다."],
  wti: ["미국 텍사스 일대에서 나는 원유의 가격으로, 1배럴에 몇 달러인지를 나타낸다.", "미국 안의 수요와 재고를 더 잘 드러낸다. 뉴스에는 흔히 앞날에 넘겨받기로 하고 미리 정하는 선물 가격이 나온다. 바로 사고파는 현물 가격과는 조금 다를 수 있다."]};
/* 여기 값은 하루 마감값이다. 장중 시세는 밖의 시세 페이지로 잇는다. 원유는 그쪽이 선물 가격이라 이름에 밝힌다 */
const INV = "https://kr.investing.com/", LIVE = {kospi: ["indices/kospi"], kosdaq: ["indices/kosdaq"], krw: ["currencies/usd-krw"], ktb3: ["rates-bonds/", "국채 금리 모아 보기"], ktb10: ["rates-bonds/", "국채 금리 모아 보기"], us10: ["rates-bonds/", "국채 금리 모아 보기"], brent: ["commodities/brent-oil", "지금 선물 시세 보기"], wti: ["commodities/crude-oil", "지금 선물 시세 보기"]};
const live = k => h("a", {class: "live", href: INV + LIVE[k][0], target: "_blank", rel: "noopener"}, LIVE[k][1] || "지금 시세 보기", h("small", {}, "Investing.com"));
/* 맨 위 숫자. 유가는 현물 기록보다 새로운 선물 마감가가 보도됐으면 그것을 쓴다 */
const top_ = m => m.fut ? {z: [m.fut.d, m.fut.v], y: m.fut.p, o: m.fut.o, t: "선물"} : {z: m.pts.at(-1), y: m.pts.at(-2)[1], o: at(m.pts, ts(m.pts.at(-1)[0]) - 30 * DAY)[1], t: m.t};
const links = L => L.map((u, i) => [i ? ", " : "", h("a", {href: u, rel: "noopener", target: "_blank"}, host(u))]);
/* 원자료보다 보도가 빨라 먼저 옮긴 값에는 그렇게 적는다 */
const early = (m, what) => m.press ? [` ${ymd(m.press.d)} ${what} 언론 보도(`, links(m.press.src), ")에서 먼저 옮겼고, 원자료가 나오면 그 값으로 맞춘다."] : [];
function market() {
  return h("section", {id: "market"}, h("h2", {}, "시장"), h("table", {}, h("thead", {}, h("tr", {}, h("th", {scope: "col"}, "지표"), h("th", {scope: "col"}, "최근"), h("th", {scope: "col"}, "전 거래일 대비"), h("th", {scope: "col", class: "wide"}, "한 달 전 대비"))),
    h("tbody", {}, M.filter(k => A.series[k]?.pts.length > 1).map(k => { const m = A.series[k], {z, y, o, t: tag} = top_(m), r = m.u === "%"; return h("tr", {class: "row"}, h("th", {scope: "row"}, h("a", {href: "#" + k}, m.n, h("small", {}, md(z[0]) + (tag && tag !== "마감" ? " " + tag : "")))), h("td", {}, h("b", {}, f(z[1], m.dp) + m.u)), h("td", {}, diff(z[1], y, r)), h("td", {class: "wide"}, o == null ? "–" : diff(z[1], o, r))); }))),
    h("p", {class: "fine"}, "이름을 누르면 추이와 설명, 장중 시세로 가는 길이 나온다. 여기 값은 실시간이 아니라 거래일마다 받는 마감값이다. 쉬는 날이 달라 기준일이 다를 수 있다. 금리는 %포인트로 견준다. 자료: " + [...new Set(M.map(k => A.series[k]?.src).filter(Boolean))].join(", ") + (M.some(k => A.series[k]?.press || A.series[k]?.fut) ? ". 원자료가 늦은 날의 KOSPI·KOSDAQ 종가와 유가 선물 마감가는 언론 보도에서 옮긴다." : "")));
}
function detail(k) {
  const m = A.series[k], P = m.pts, z = P.at(-1), n = top_(m), r = m.u === "%", last = ts(z[0]), span = last - ts(P[0][0]), pane = h("div");
  const opt = [["3개월", 92], ["1년", 366], ["5년", 1827]].filter(([, d], i) => !i || span > d * DAY * .8), tabs = h("div", {class: "spans", role: "group", "aria-label": "기간"}, opt.map(([t, d]) => h("button", {type: "button", "data-d": d, on: () => show(d)}, t)));
  const show = d => { for (const b of tabs.children) b.setAttribute("aria-pressed", +b.dataset.d === d); const v = P.filter(p => ts(p[0]) >= last - d * DAY), hi = v.reduce((a, b) => b[1] > a[1] ? b : a), lo = v.reduce((a, b) => b[1] < a[1] ? b : a);
    pane.replaceChildren(chart([{n: m.n, c: "var(--c0)", pts: v}], {dp: m.dp, u: m.u, label: `${m.n} 추이. 최고 ${f(hi[1], m.dp)}, 최저 ${f(lo[1], m.dp)}, 최근 ${f(z[1], m.dp)}`}), h("dl", {class: "stat num"}, [["최고", hi], ["최저", lo]].map(([t, p]) => h("div", {}, h("dt", {}, t), h("dd", {}, f(p[1], m.dp) + m.u, h("small", {}, ymd(p[0]))))), h("div", {}, h("dt", {}, "기간 변동"), h("dd", {}, diff(z[1], v[0][1], r))))); };
  show(opt.at(Math.min(1, opt.length - 1))[1]);
  return [h("a", {class: "back", href: "#market"}, "← 시장 지표 모두 보기"), h("h1", {style: "padding-top:6px"}, m.n), h("p", {class: "now num"}, h("b", {}, f(n.z[1], m.dp) + m.u), diff(n.z[1], n.y, r), h("span", {class: "fine", style: "margin:0"}, `${ymd(n.z[0])} ${m.fut ? "선물 마감" : m.t}. 전 거래일과 비교`)), live(k), h("div", {class: "duo"}, h("section", {}, tabs, pane, ["kospi", "kosdaq"].includes(k) && h("p", {class: "fine"}, "45일이 지난 값은 주마다 마지막 거래일의 종가로 잇는다."), m.fut && h("p", {class: "fine"}, `그래프는 ${ymd(z[0])}까지의 현물 가격이다. 맨 위의 선물 마감가와는 값이 다를 수 있다.`)), h("div", {}, h("section", {}, h("h2", {}, "어떤 지표인가"), SAY[k].map(t => h("p", {class: "say"}, t)), reads(k)))), h("p", {class: "fine"}, "자료: " + m.src + ".", early(m, "종가는"), m.fut && [` 맨 위 숫자인 ${ymd(m.fut.d)} 선물 마감가는 언론 보도(`, links(m.fut.src), ")에서 옮겼다."])];
}

/* 탭 밑줄. 스크롤한 자리의 항목으로 미끄러진다. 탭을 누르면 독자가 다시 스크롤할 때까지 누른 항목에 둔다 */
const nav = document.querySelector(".tabs"), ink = nav.querySelector(".ink"), tabs = [...nav.querySelectorAll("a[data-t]")];
let pin = "", held = false, due = 0;
function spy() {
  due = 0;
  const S = tabs.map(t => [t, document.getElementById(t.hash.slice(1))]).filter(x => x[1]), line = nav.offsetHeight + (innerHeight - nav.offsetHeight) * .3;
  let on = tabs.find(t => t.hash === "#" + pin);
  if (S.length && !(on && held)) { on = S[0][0]; for (const [t, e] of S) if (e.getBoundingClientRect().top <= line) on = t; if (scrollY > 0 && innerHeight + scrollY >= document.documentElement.scrollHeight - 2) on = S.at(-1)[0]; }
  if (!on) return;
  for (const t of tabs) t === on ? t.setAttribute("aria-current", "true") : t.removeAttribute("aria-current");
  const w = on.offsetWidth, go = ink.style.width !== ""; ink.style.width = w + "px"; ink.style.transform = `translateX(${on.offsetLeft}px)`;
  if (!go) requestAnimationFrame(() => ink.classList.add("go"));
}
const soon = () => { due ||= requestAnimationFrame(spy); }, free = () => { held = false; };
nav.addEventListener("click", e => { const t = e.target.closest("a[data-t]"); if (t) { pin = t.hash.slice(1); held = true; soon(); } });
addEventListener("scroll", soon, {passive: true}); addEventListener("resize", soon); document.fonts?.ready.then(soon);
for (const n of ["wheel", "touchmove", "keydown", "pointerdown"]) addEventListener(n, e => { if (e.type === "wheel" || e.type === "touchmove" || !nav.contains(e.target)) free(); }, {passive: true});

function draw() {
  const k = decodeURIComponent(location.hash.slice(1)), one = M.includes(k) && A.series[k]?.pts.length > 1;
  if (one) { $.replaceChildren(...detail(k)); scrollTo(0, 0); document.title = A.series[k].n + " · MetaPolitics 지표"; }
  else { if (!$.querySelector("#market")) $.replaceChildren(h("h1", {}, "지표"), h("p", {class: "lead"}, "기사에 나오는 숫자가 지금 어디쯤인지, 그 숫자가 무엇을 뜻하는지 함께 본다."), ...[poll(), seat(), rate(), market()].filter(Boolean)); document.title = "지표 · MetaPolitics"; if (k) requestAnimationFrame(() => document.getElementById(k)?.scrollIntoView()); }
  pin = one ? "market" : k; spy();
}
fetch("all.json", {cache: "no-cache"}).then(r => { if (!r.ok) throw 0; return r.json(); }).then(d => { A = d; draw(); addEventListener("hashchange", draw); let w = innerWidth < 760; addEventListener("resize", () => { if (w !== innerWidth < 760) { w = !w; $.replaceChildren(); draw(); } }); }).catch(() => { $.replaceChildren(h("p", {class: "wait"}, "지표를 불러오지 못했습니다. 잠시 뒤 다시 열어 주세요.")); });
})();
