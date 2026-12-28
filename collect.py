#!/usr/bin/env python3
"""MetaPolitics 지표 수집과 조립. 표준 라이브러리만 쓰고 모델은 쓰지 않는다.

  python3 collect.py          새 값을 받고 out/ 을 만든다
  python3 collect.py build    받지 않고 out/ 만 만든다
  python3 collect.py fresh    거래소 지수의 새 종가가 올라왔으면 1, 아니면 0을 찍는다
  python3 collect.py seats 299 더불어민주당=161 국민의힘=109 …    국회 명부에서 읽은 의석을 검산해 적는다

지키는 것: 못 받으면 옛 값과 옛 날짜를 그대로 둔다. 터무니없이 튄 값은 싣지 않는다.
지지율(data/polls.json), 의석(data/assembly.json), 선거일은 예약 작업이 적고, 여기서는 검사만 한다.
"""
import csv, datetime as D, hashlib, io, json, os, re, shutil, sys, time, urllib.error, urllib.parse, urllib.request
from pathlib import Path

ROOT = Path(__file__).resolve().parent
HIST, OUT = ROOT / "data/hist", ROOT / "out"
KST = D.timezone(D.timedelta(hours=9))
NOW = D.datetime.now(KST)
EIA = (os.environ.get("EIA_KEY") or "").strip()
KEY = (os.environ.get("ECOS_KEY") or "").strip() or "sample"   # sample은 한 번에 열 줄까지만 준다
WARN = []

# 이름, 짧은 이름, 소수 자리, 단위, 기준, 출처, 하루에 이만큼 넘게 바뀌면 의심(비율이나 %p)
SERIES = {
    "kospi": dict(n="KOSPI", s="KOSPI", dp=2, u="", t="마감", src="한국은행 경제통계시스템", ecos="802Y001/0001000", jump=.16),
    "kosdaq": dict(n="KOSDAQ", s="KOSDAQ", dp=2, u="", t="마감", src="한국은행 경제통계시스템", ecos="802Y001/0089000", jump=.16),
    "krw": dict(n="원·달러", s="원·달러", dp=1, u="", t="15:30", src="한국은행 경제통계시스템", ecos="731Y003/0000003", jump=.08),
    "ktb3": dict(n="국고채 3년", s="국고 3년", dp=2, u="%", t="마감", src="한국은행 경제통계시스템", ecos="817Y002/010200000", jump=1),
    "ktb10": dict(n="국고채 10년", s="국고 10년", dp=2, u="%", t="마감", src="한국은행 경제통계시스템", ecos="817Y002/010210000", jump=1),
    "us10": dict(n="미 국채 10년", s="미 10년", dp=2, u="%", t="마감", src="미국 재무부", us="treasury", jump=1),
    "brent": dict(n="브렌트유", s="브렌트", dp=2, u="", t="현물", src="미국 에너지정보청(EIA)", eia="RBRTE", jump=.35),
    "wti": dict(n="WTI", s="WTI", dp=2, u="", t="현물", src="미국 에너지정보청(EIA)", eia="RWTC", jump=.35),
    "bok": dict(n="한국은행 기준금리", s="한은", dp=2, u="%", t="", src="한국은행 경제통계시스템", ecos="722Y001/0101000", jump=1.1, step=True),
    "fed": dict(n="연준 정책금리 상단", s="연준", dp=2, u="%", t="", src="뉴욕 연방준비은행", us="fed", jump=1.6, step=True),
    "cpi": dict(n="소비자물가지수", s="물가", dp=2, u="", t="", src="한국은행 경제통계시스템(국가데이터처 작성)", ecos="901Y009/0", monthly=True, jump=.04),
}
STRIP, SPARE = ["kospi", "krw", "us10", "brent"], ["ktb10", "wti"]   # 열흘 넘게 묵은 칸은 뒤의 것이 대신한다
WEEKLY = {"kospi", "kosdaq"}   # 거래소 지수는 날마다의 원자료를 쌓아 내놓지 않는다. 45일이 지나면 주말 종가만 둔다


def load(p, d=None):
    return json.loads(p.read_text("utf-8")) if p.exists() else d


def save(p, x):
    p.parent.mkdir(parents=True, exist_ok=True)
    p.write_text(json.dumps(x, ensure_ascii=False, separators=(",", ":")) + "\n", "utf-8")


def get(url):
    # 누가 보내는 요청인지 주소까지 밝힌다. 이름만 적으면 에너지정보청이 403으로 거절한다.
    req = urllib.request.Request(url, headers={"User-Agent": "MetaPolitics-indicators/1.0 (+https://yonseij.github.io/indicators/)"})
    for n in range(3):   # 잠깐 끊긴 것이면 조금 쉬었다 다시 받는다. 거절(4xx)은 되풀이하지 않는다
        try:
            with urllib.request.urlopen(req, timeout=40) as r:
                return r.read().decode("utf-8-sig")
        except urllib.error.HTTPError as e:
            if n == 2 or e.code < 500 and e.code != 429:
                raise
        except (OSError, EOFError):
            if n == 2:
                raise
        time.sleep(5 * (n + 1))


def ecos(code, monthly, step):
    stat, item = code.split("/")
    if monthly:
        y, m = NOW.year, NOW.month - 8
        a, b, c = f"{y + (m - 1) // 12}{(m - 1) % 12 + 1:02d}", NOW.strftime("%Y%m"), "M"
    else:   # 열 줄 안에 들어오게 창을 자른다. 기준금리는 쉬는 날도 값이 있다
        a, b, c = (NOW - D.timedelta(9 if step else 12)).strftime("%Y%m%d"), NOW.strftime("%Y%m%d"), "D"
    d = json.loads(get(f"https://ecos.bok.or.kr/api/StatisticSearch/{KEY}/json/kr/1/10/{stat}/{c}/{a}/{b}/{item}"))
    if "StatisticSearch" not in d:
        raise ValueError(str(d.get("RESULT") or d)[:120])
    return [(r["TIME"], float(r["DATA_VALUE"])) for r in d["StatisticSearch"]["row"] if r.get("DATA_VALUE")]


def us(what):
    if what == "fed":
        d = json.loads(get("https://markets.newyorkfed.org/api/rates/unsecured/effr/last/10.json"))
        return [(r["effectiveDate"].replace("-", ""), float(r["targetRateTo"])) for r in d["refRates"]]
    out = []
    for y in sorted({NOW.year, (NOW - D.timedelta(20)).year}):
        t = get("https://home.treasury.gov/resource-center/data-chart-center/interest-rates/daily-treasury-rates.csv/"
                f"{y}/all?type=daily_treasury_yield_curve&field_tdr_date_value={y}&page&_format=csv")
        for r in csv.DictReader(io.StringIO(t)):
            if r.get("10 Yr"):
                m, d, yy = r["Date"].split("/")
                out.append((yy + m + d, float(r["10 Yr"])))
    return out


def eia(code):
    q = urllib.parse.urlencode({"api_key": EIA, "frequency": "daily", "data[0]": "value", "facets[series][]": code,
                                "sort[0][column]": "period", "sort[0][direction]": "desc", "length": 20})
    d = json.loads(get("https://api.eia.gov/v2/petroleum/pri/spt/data/?" + q))
    return [(r["period"].replace("-", ""), float(r["value"])) for r in d["response"]["data"] if r.get("value") is not None]


def merge(k, m, new):
    old = [tuple(x) for x in load(HIST / f"{k}.json", [])]
    have, out = dict(old), list(old)
    for d, v in sorted(new):
        if d in have:
            if abs(have[d] - v) > 1e-9:   # 잠정치가 확정치로 바뀐 경우
                if abs(v - have[d]) > (m["jump"] if m["u"] == "%" else m["jump"] * have[d]):
                    WARN.append(f"{m['n']} {d}: {have[d]}에서 {v}로 크게 고쳐져 반영하지 않음"); continue
                out = [(a, v if a == d else b) for a, b in out]
            continue
        if out and d < out[-1][0]:
            continue
        if out:
            p = out[-1][1]
            if abs(v - p) > (m["jump"] if m["u"] == "%" else m["jump"] * p):
                WARN.append(f"{m['n']} {d}: {p}에서 {v}로 튀어 싣지 않음"); break
        if m.get("step") and out and out[-1][1] == v:
            continue
        out.append((d, v))
    if k in WEEKLY:
        cut, keep = (NOW - D.timedelta(45)).strftime("%Y%m%d"), {}
        for d, v in out:
            wk = D.date(int(d[:4]), int(d[4:6]), int(d[6:])).isocalendar()[:2]
            keep[d if d >= cut else wk] = (d, v)
        out = sorted(set(keep.values()))
    if out != old:
        save(HIST / f"{k}.json", out)


def hide(e):
    t = f"{type(e).__name__}: {str(e)[:120]}"
    for k in (KEY, EIA):
        t = t.replace(k, "***") if len(k) > 6 else t
    return t


def why(e):
    """거절당했을 때 상대가 알려 준 오류 이름만 붙인다. 응답 전문은 기록에 남기지 않는다."""
    if not isinstance(e, urllib.error.HTTPError):
        return ""
    try:
        c = re.search(r"API_KEY_[A-Z]+|OVER_RATE_LIMIT", e.read(2000).decode("utf-8", "replace"))
    except Exception:
        return ""
    shape = "" if re.fullmatch(r"[A-Za-z0-9]{40}", EIA) else ", EIA_KEY가 보통 키 모양(영문·숫자 40자)이 아님"
    return f", {c[0]}{shape}" if c else ""


def collect():
    for k, m in SERIES.items():
        if "eia" in m and not EIA:
            print(f"{m['n']}: EIA_KEY가 없어 건너뜀"); continue
        try:
            merge(k, m, ecos(m["ecos"], m.get("monthly"), m.get("step")) if "ecos" in m else us(m["us"]) if "us" in m else eia(m["eia"]))
        except Exception as e:
            WARN.append(f"{m['n']}: 받지 못함 ({hide(e)}{why(e)})")


def posted():
    """평일 저녁의 잦은 차례가 묻는다. 한국은행이 거래소 지수의 새 종가를 올렸을 때만 전체를 갱신한다.
    조회가 안 되면 0으로 넘긴다. 정말 막혔으면 정해진 차례의 수집이 알린다."""
    for k in sorted(WEEKLY):
        try:
            if max(d for d, _ in ecos(SERIES[k]["ecos"], False, False)) > load(HIST / f"{k}.json")[-1][0]:
                return 1
        except Exception as e:
            print(f"{SERIES[k]['n']}: 조회하지 못함 ({hide(e)})", file=sys.stderr)
    return 0


# ── 의석: 열린국회정보의 의원 명부는 정당 이름으로 거르면 몇 명인지 알려 준다. 그 서버가 깃허브의 요청에 답하지 않아
# 예약 작업이 숫자만 읽어 오고, 맞는지 따져 적는 일은 여기서 한다.
def seats(args):
    f = ROOT / "data/assembly.json"
    x, sure = load(f), "confirmed" in args
    args = [a for a in args if a != "confirmed"]
    try:
        total = int(args[0])
        new = {k.strip(): int(n) for k, n in (a.split("=") for a in args[1:])}
    except (ValueError, IndexError):
        raise SystemExit("막힘: 재적 뒤에 정당=의석을 띄어 적는다")
    old = {p["name"]: p["n"] for p in x["parties"]}
    if len(new) != len(args) - 1 or set(old) - set(new):
        raise SystemExit("막힘: 정당이 빠지거나 겹침. 지금 있는 정당은 0석이어도 모두 적는다: " + ", ".join(old))
    if sum(new.values()) != total or not 200 <= total <= 300:
        raise SystemExit(f"막힘: 정당별 합 {sum(new.values())}과 재적 {total}이 다르다. 새 정당이나 바뀐 이름이 있는지 본다")
    moved, fresh_ = sum(abs(n - old.get(k, 0)) for k, n in new.items()), [k for k in new if k not in old]
    if (moved > 20 or fresh_) and not sure:   # 합당, 총선, 창당처럼 크게 바뀐 것
        raise SystemExit(f"막힘: {moved}석이 한꺼번에 달라졌거나 새 정당({', '.join(fresh_) or '없음'})이 있다. 보도 두 곳에서 확인한 뒤 끝에 confirmed를 붙인다")
    color = {p["name"]: p["c"] for p in x["parties"]}
    spare = [c for c in ("#4d7a4a", "#8c4a6b", "#4a6f8c", "#7d6b3a", "#6f4a3d") if c not in color.values()]
    for k in fresh_:
        color[k] = spare.pop(0) if spare else "#747b85"
    names = sorted((k for k in new if new[k]), key=lambda k: (k == "무소속", -new[k]))
    x.update(asof=NOW.date().isoformat(), total=total, parties=[{"name": k, "n": new[k], "c": color[k]} for k in names],
             pick=[k for k in x["pick"] if new.get(k)], src=["https://open.assembly.go.kr/"])
    f.write_text(json.dumps(x, ensure_ascii=False, indent=2) + "\n", "utf-8")
    print("적음:", "의석 변동 없음" if not moved else ", ".join(f"{k} {old.get(k, 0)}→{n}" for k, n in new.items() if n != old.get(k, 0)))


# ── 여론조사와 의석 검사
def day(s):
    return D.date.fromisoformat(s)


def blackout(p, now=None):
    """공표 금지 기간에 한 조사인지 본다. 선거일 전 6일부터 투표 마감까지."""
    now = now or NOW
    for e in load(ROOT / "data/elections.json"):
        d = day(e["date"])
        close = D.datetime.combine(d, D.time.fromisoformat(e["close"]), KST)
        if d - D.timedelta(6) <= day(p["to"]) <= d and now < close:
            return e["name"]


def polls():
    x = load(ROOT / "data/polls.json")
    for f in ("name", "client", "agency", "method", "notice"):   # 인용할 때 함께 밝힐 다섯 가지
        if not x.get(f):
            raise SystemExit(f"polls.json: {f}가 비었습니다")
    seen, ok = "", []
    for p in x["polls"]:
        at = f"polls.json {p.get('from')}~{p.get('to')}: "
        if not (day(p["from"]) <= day(p["to"]) <= NOW.date()) or p["from"] <= seen:
            raise SystemExit(at + "날짜 차례를 확인하세요")
        seen = p["to"]
        if not 95 <= p["yes"] + p["no"] + p["dk"] <= 105 or not p.get("n") or not p.get("moe"):
            raise SystemExit(at + "국정운영 평가의 합이나 표본 크기, 오차를 확인하세요")
        if p.get("none") is not None and not 95 <= sum(p["party"].values()) + p["none"] <= 105:
            raise SystemExit(at + "정당 지지도의 합을 확인하세요")
        if len(p.get("src", [])) < 2:
            raise SystemExit(at + "서로 다른 근거가 둘 이상 있어야 합니다")
        if blackout(p):
            WARN.append(f"여론조사 {p['from']}~{p['to']}: 공표 금지 기간이라 투표 마감까지 싣지 않음"); continue
        ok.append(p)
    return {**x, "polls": ok, "elections": load(ROOT / "data/elections.json")}


def calendar():
    """공표 금지 기간을 가리는 선거일이 앞으로 열 달 안에 바닥나면 알린다."""
    if max(day(e["date"]) for e in load(ROOT / "data/elections.json")) < NOW.date() + D.timedelta(300):
        WARN.append("선거일: elections.json에 열 달 뒤의 선거가 없음. 다음 선거를 더할 것")


def assembly():
    x = load(ROOT / "data/assembly.json")
    n = sum(p["n"] for p in x["parties"])
    if n != x["total"] or not 200 <= n <= 300:
        raise SystemExit(f"assembly.json: 의석 합 {n}과 재적 {x['total']}이 다릅니다")
    return x


# ── 관련 기사: 실린 기사의 제목, 꼭지, 요약에서 정해 둔 낱말을 찾는다
RELATED = {
    "kospi": r"코스피|KOSPI|국내주식|증시",
    "krw": r"원[·/]?달러|환율",
    "us10": r"미국 국채|미 국채|연준|FOMC",
    "brent": r"브렌트|국제유가|유조선|원유|호르무즈|OPEC",
    "rate": r"기준금리|금융통화위원|금통위|통화정책|한은.{0,12}금리",
    "poll": r"지지율|국정운영 평가|여론조사",
    "seat": r"필리버스터|탄핵소추|탄핵심판|국회 대치|본회의|정족수|개헌",
}


def related():
    base, old = "https://yonseij.github.io/metapolitics/", load(ROOT / "data/related.json", {"by": {}, "of": {}})
    try:
        rows = []
        for d in sorted(json.loads(get(base + "data/index.json"))["days"], key=lambda x: x["date"], reverse=True)[:120]:
            j = json.loads(get(f"{base}data/{d['date']}.json?v={d['v']}"))
            for i, s in enumerate((j.get("issue") or {}).get("stories", [])):
                rows.append((d["date"], f"article/{d['date']}/{i + 1}", "심층", s))
            w = j.get("wire") or {}
            for s in w.get("items", []) + w.get("older", []):
                rows.append((d["date"], f"wire/{d['date']}/{s['id']}", "동향", s))
        rows = [r for r in rows if not r[3].get("withdrawn")]
        by, of = {}, {}
        for k, rx in RELATED.items():
            hit = [r for r in rows if r[3].get("scope") != "국제" or k in ("us10", "brent")]
            hit = [r for r in hit if re.search(rx, " ".join(str(r[3].get(f) or "") for f in ("title", "topic", "homeDeck", "deck")))]
            by[k] = [{"d": a, "h": h, "k": kind, "t": s["title"]} for a, h, kind, s in hit[:4]]
            for _, h, _, _ in hit:
                of.setdefault(h, []).append(k)
        new = {"by": by, "of": of}
        if new != old:
            save(ROOT / "data/related.json", new)
        return new
    except Exception as e:
        WARN.append(f"관련 기사: 찾지 못함 ({type(e).__name__})")
        return old


def fresh(H):
    cut = (NOW - D.timedelta(10)).strftime("%Y%m%d")
    good = [k for k in STRIP + SPARE if len(H[k]) > 1 and H[k][-1][0] >= cut]
    return sorted(good[:4], key=(STRIP[:3] + SPARE[:1] + STRIP[3:] + SPARE[1:]).index)


def build(rel):
    shutil.rmtree(OUT, ignore_errors=True)
    shutil.copytree(ROOT / "site", OUT)
    page = (OUT / "index.html").read_text()   # 파일 내용이 바뀌면 주소도 바뀌어 브라우저가 옛 파일을 쓰지 않는다
    for f in ("app.css", "app.js"):
        page = page.replace(f'"{f}"', f'"{f}?v={hashlib.sha256((OUT / f).read_bytes()).hexdigest()[:8]}"')
    (OUT / "index.html").write_text(page)
    H = {k: load(HIST / f"{k}.json", []) for k in SERIES}
    pub = {k: {f: m[f] for f in ("n", "s", "dp", "u", "t", "src")} | {"pts": H[k]} for k, m in SERIES.items() if H[k]}
    cp = dict(map(tuple, H["cpi"]))
    pub["cpi"]["yoy"] = [[d, round((v / cp[str(int(d) - 100)] - 1) * 100, 1)] for d, v in H["cpi"] if str(int(d) - 100) in cp][-25:]
    strip = [{"k": k, **{f: pub[k][f] for f in ("n", "s", "dp", "u", "t")}, "d": H[k][-1][0], "v": H[k][-1][1], "p": H[k][-2][1]} for k in fresh(H)]
    save(OUT / "strip.json", {"items": strip, "of": rel["of"]})
    P, S, cut = polls(), assembly(), (NOW - D.timedelta(10)).strftime("%Y%m%d")
    save(OUT / "all.json", {"at": NOW.isoformat(timespec="minutes"), "series": pub, "polls": P, "assembly": S, "related": rel["by"]})
    # 편집국의 지표 칸이 읽는 요약. old는 열흘 넘게 새 값이 없는 시장 지표(가끔 바뀌는 정책금리와 달마다 나오는 물가는 뺀다)
    save(OUT / "status.json", {"at": NOW.isoformat(timespec="minutes"), "warn": WARN[:12],
        "items": [{"n": m["n"], "u": m["u"], "dp": m["dp"], "d": H[k][-1][0], "v": H[k][-1][1], "old": not (m.get("step") or m.get("monthly")) and H[k][-1][0] < cut} for k, m in SERIES.items() if H[k]],
        "poll": {f: P["polls"][-1][f] for f in ("to", "yes", "no")} if P["polls"] else None, "seat": S["asof"]})
    (OUT / ".nojekyll").touch()


if __name__ == "__main__":
    if sys.argv[1:2] == ["seats"]:
        seats(sys.argv[2:]); sys.exit()
    if sys.argv[1:] == ["fresh"]:
        print(posted()); sys.exit()
    only = sys.argv[1:] == ["build"]
    if not only:
        collect()
        calendar()
    build(load(ROOT / "data/related.json", {"by": {}, "of": {}}) if only else related())
    if WARN:
        (OUT / "warn.txt").write_text("\n".join(WARN) + "\n", "utf-8")
        print("\n".join("경고: " + w for w in WARN))
    else:
        print("이상 없음")
