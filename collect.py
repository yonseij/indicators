#!/usr/bin/env python3
"""MetaPolitics 지표 수집과 조립. 표준 라이브러리만 쓰고 모델은 쓰지 않는다.

  python3 collect.py          새 값을 받고 out/ 을 만든다
  python3 collect.py build    받지 않고 out/ 만 만든다
  python3 collect.py due      지금 언론 보도에서 옮길 것을 알려 준다(유가, 연준, 지수, 한은)
  python3 collect.py close 20261228 kospi=5139.09/-107.34 kosdaq=737.70/+0.47 <보도 주소> <보도 주소>    종가/전일 대비
  python3 collect.py oil 20261224 brent=90.80/+0.15/+0.17% wti=80.93/-0.36/-0.44% <보도 주소> <보도 주소>    선물 마감가/전일 대비/등락률
  python3 collect.py rate 20270114 bok=3.50 <보도 주소> <보도 주소>    결정일에 정해진 기준금리(연준은 fed=상단)
  python3 collect.py seats 299 더불어민주당=161 국민의힘=109 …    국회 명부에서 읽은 의석을 검산해 적는다

지키는 것: 못 받으면 옛 값과 옛 날짜를 그대로 둔다. 터무니없이 튄 값은 싣지 않는다.
지지율(data/polls.json), 의석(data/assembly.json), 선거일은 예약 작업이 적고, 여기서는 검사만 한다.
"""
import csv, datetime as D, hashlib, io, json, os, random, re, shutil, sys, time, urllib.error, urllib.parse, urllib.request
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


DEAD = set()   # 끝내 답하지 않은 서버. 같은 서버에 지표마다 다시 매달리면 갱신이 통째로 시간 제한에 걸린다


def get(url):
    host = urllib.parse.urlsplit(url).hostname
    if host in DEAD:
        raise OSError("앞에서 답하지 않은 서버라 건너뜀")
    # 누가 보내는 요청인지 주소까지 밝힌다. 이름만 적으면 에너지정보청이 403으로 거절한다.
    req = urllib.request.Request(url, headers={"User-Agent": "MetaPolitics-indicators/1.0 (+https://yonseij.github.io/indicators/)"})
    for n in range(3):   # 잠깐 끊긴 것이면 조금 쉬었다 다시 받는다. 거절(4xx)은 되풀이하지 않는다
        try:
            with urllib.request.urlopen(req, timeout=25) as r:
                return r.read().decode("utf-8-sig")
        except urllib.error.HTTPError as e:
            if n == 2 or e.code < 500 and e.code != 429:
                raise
        except (OSError, EOFError):
            if n == 2:
                DEAD.add(host)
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


PRESS = ROOT / "data/press.json"   # 원자료가 나오기 전에 언론 보도에서 옮긴 값. {지표: {날짜: [주소, 주소]}}
FUT = ROOT / "data/futures.json"   # 언론 보도에서 옮긴 유가 선물 마감가


def confirm(k, new):
    """원자료에 그날 값이 올라왔으면 언론 보도에서 옮겼다는 표시를 지운다. 값이 다르면 merge가 원자료 값으로 고친다."""
    x = load(PRESS, {})
    left = {d: u for d, u in x.get(k, {}).items() if d not in dict(new)}
    if left != x.get(k, {}):
        x[k] = left
        save(PRESS, {a: b for a, b in x.items() if b})


def two(args):
    """보도 주소를 떼어 내고, 서로 다른 매체 두 곳인지 본다."""
    urls = [a for a in args if a.startswith("https://")]
    if len({urllib.parse.urlsplit(u).hostname for u in urls}) < 2:
        raise SystemExit("막힘: 서로 다른 매체의 보도 주소가 둘 있어야 한다")
    return urls, [a for a in args if a not in urls]


def read(args, want, n):
    """20261228 kospi=5139.09/-107.34 … 꼴을 읽는다."""
    try:
        d = D.datetime.strptime(args[0], "%Y%m%d")
        got = {k: tuple(float(x.replace(",", "").rstrip("%")) for x in v.split("/")) for k, v in (a.split("=") for a in args[1:])}
        assert set(got) == set(want) and all(len(v) == n for v in got.values())
    except (ValueError, IndexError, AssertionError):
        raise SystemExit("막힘: 적는 꼴이 다르다. 파일 맨 위의 보기를 본다")
    if d.weekday() > 4 or d.date() > NOW.date():
        raise SystemExit("막힘: 주말이거나 아직 오지 않은 날이다")
    return d.strftime("%Y%m%d"), got


def mark(ks, d, urls):
    x = load(PRESS, {})
    for k in ks:
        x.setdefault(k, {})[d] = urls
    save(PRESS, x)


def close(args):
    """한국은행은 거래소 지수를 그날 올리지 않는다. 서로 다른 보도 두 곳에서 같게 읽은 종가를 먼저 싣는다."""
    urls, args = two(args)
    d, got = read(args, WEEKLY, 2)
    if d == NOW.strftime("%Y%m%d") and NOW.strftime("%H%M") < "1530":
        raise SystemExit("막힘: 아직 장이 끝나지 않았다")
    H = {k: load(HIST / f"{k}.json") for k in got}
    todo = [k for k in sorted(got) if H[k][-1][0] < d]
    for k in todo:   # 종가에서 전일 대비를 빼면 갖고 있는 앞 거래일 종가가 나와야 한다. 숫자를 잘못 읽었거나 하루가 비면 여기서 걸린다
        v, c = got[k]
        if abs(v - c - H[k][-1][1]) > .021:
            raise SystemExit(f"막힘: {SERIES[k]['n']} {v}에서 전일 대비 {c}를 빼면 {v - c:.2f}인데 갖고 있는 {H[k][-1][0]} 종가는 {H[k][-1][1]}이다")
    for k in todo:
        save(HIST / f"{k}.json", H[k] + [[d, got[k][0]]])
    if todo:
        mark(todo, d, urls)
    print("적음: " + ", ".join(f"{SERIES[k]['n']} {d} {got[k][0]}" for k in todo) if todo else "이미 있음")


def oil(args):
    """에너지정보청의 현물 가격은 며칠씩 늦는다. 보도에 나오는 선물 마감가를 따로 적어 맨 위 숫자로 보인다. 현물 기록과 섞지 않는다."""
    urls, args = two(args)
    d, got = read(args, ("brent", "wti"), 3)
    x = load(FUT, {})
    for k, (v, c, r) in got.items():
        spot = load(HIST / f"{k}.json")[-1][1]
        if abs(c / (v - c) * 100 - r) > .06:
            raise SystemExit(f"막힘: {SERIES[k]['n']} {v}, 전일 대비 {c}이면 {c / (v - c) * 100:.2f}%인데 {r}%로 적혔다")
        if abs(v - spot) > SERIES[k]["jump"] * spot:
            raise SystemExit(f"막힘: {SERIES[k]['n']} {v}는 마지막 현물 {spot}과 너무 다르다")
        if k in x and x[k]["pts"][-1][0] >= d:
            print("이미 있음"); return
    for k, (v, c, _) in got.items():
        x[k] = {"pts": (x.get(k, {}).get("pts", []) + [[d, v, c]])[-45:], "src": urls}
    save(FUT, x)
    print("적음: " + ", ".join(f"{SERIES[k]['n']} 선물 {d} {v[0]}" for k, v in got.items()))


def rate(args):
    """기준금리를 정하는 날에는 결정이 보도되는 대로 적는다. 연준은 새 금리가 적용되는 날(한국시간 발표일)로 적는다."""
    urls, args = two(args)
    k = next((a.split("=")[0] for a in args if "=" in a), "")
    if k not in ("bok", "fed"):
        raise SystemExit("막힘: bok나 fed 가운데 하나를 적는다")
    d, got = read(args, (k,), 1)
    v, h = got[k][0], load(HIST / f"{k}.json")
    if d[:4] + "-" + d[4:6] + "-" + d[6:] not in load(ROOT / "data/rates.json")[k]:
        raise SystemExit("막힘: rates.json에 적힌 결정일이 아니다")
    if v == h[-1][1] or h[-1][0] >= d:
        print("변동 없음"); return
    if abs(v - h[-1][1]) > 1 or v * 4 % 1:
        raise SystemExit(f"막힘: {h[-1][1]}%에서 {v}%로 바뀌는 것은 의심스럽다")
    save(HIST / f"{k}.json", h + [[d, v]])
    mark([k], d, urls)
    print(f"적음: {SERIES[k]['n']} {d} {h[-1][1]}에서 {v}로")


def due():
    """지금 보도에서 옮길 것을 알려 준다. 아침에는 간밤의 유가와 연준, 오후에는 거래소 지수와 한국은행을 본다."""
    t, iso, am, out = NOW.strftime("%Y%m%d"), NOW.date().isoformat(), NOW.hour < 12, []
    y, R, F = NOW - D.timedelta(1), load(ROOT / "data/rates.json"), load(FUT, {})
    if y.weekday() < 5 and NOW.hour >= 6 and max((x["pts"][-1][0] for x in F.values()), default="") < y.strftime("%Y%m%d"):
        out.append(f"유가 {y:%Y%m%d}")
    if am and iso in R["fed"]:
        out.append(f"연준 {t}")
    if NOW.weekday() < 5 and NOW.strftime("%H%M") >= "1530" and min(load(HIST / f"{k}.json")[-1][0] for k in WEEKLY) < t:
        out.append(f"지수 {t}")
    if not am and iso in R["bok"]:
        out.append(f"한은 {t}")
    print("\n".join(out) or "없음")


def futures(k, h):
    """현물보다 새로운 선물 마감가가 있으면 맨 위 숫자로 쓸 값을 준다."""
    x = load(FUT, {}).get(k)
    if not x or not h or x["pts"][-1][0] <= h[-1][0]:
        return None
    d, v, c = x["pts"][-1]
    old = (D.datetime.strptime(d, "%Y%m%d") - D.timedelta(30)).strftime("%Y%m%d")
    return {"d": d, "v": v, "p": round(v - c, 2), "o": next((p[1] for p in reversed(x["pts"]) if p[0] <= old), None), "src": x["src"]}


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
            if k in WEEKLY and d > out[0][0]:   # 보도로 옮기지 못하고 지나간 거래일을 메운다
                out = sorted(out + [(d, v)])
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
            new = ecos(m["ecos"], m.get("monthly"), m.get("step")) if "ecos" in m else us(m["us"]) if "us" in m else eia(m["eia"])
            merge(k, m, new)
            confirm(k, new)
        except Exception as e:
            WARN.append(f"{m['n']}: 받지 못함 ({hide(e)}{why(e)})")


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
    for k, v in load(ROOT / "data/rates.json").items():
        if day(max(v)) < NOW.date() + D.timedelta(20):
            WARN.append(f"금리 결정일: rates.json에 {SERIES[k]['n']}의 다음 결정일이 없음. 새해 일정을 더할 것")


def assembly():
    x = load(ROOT / "data/assembly.json")
    n = sum(p["n"] for p in x["parties"])
    if n != x["total"] or not 200 <= n <= 300:
        raise SystemExit(f"assembly.json: 의석 합 {n}과 재적 {x['total']}이 다릅니다")
    return x


# ── 관련 기사: 기사 본문은 잠겨 있어 여기서 읽지 못한다. 독자판을 올릴 때 비공개 원본에서 제목만 골라
#    metapolitics/data/related.json으로 내보내고(원본 저장소의 seal/seal.mjs), 여기서는 그것을 받아 쓴다
RELATED = ("kospi", "krw", "us10", "brent", "rate", "poll", "seat")


def related():
    old = load(ROOT / "data/related.json", {"by": {}, "of": {}})
    try:
        new = json.loads(get("https://yonseij.github.io/metapolitics/data/related.json"))
        if set(new) != {"by", "of"} or set(new["by"]) != set(RELATED):
            raise ValueError("모양이 다름")
        if new != old:
            save(ROOT / "data/related.json", new)
        return new
    except Exception as e:
        WARN.append(f"관련 기사: 찾지 못함 ({type(e).__name__})")
        return old


# ── AI 발전속도지수(FPI): 최근 12개월 동안 최고 ECI가 오른 폭을 기준 기간(2024-09-12~2025-12-21)의 연간 속도로 나눈 값.
# 매월 21일까지 나온 모델로 잰다. 21일부터 잠정값, 그달 말일부터 확정값이고 확정한 뒤에는 고치지 않는다. 독자판 메뉴의 카드가 쓴다.
# 실험 지표라 지표 줄과 INDEX에는 싣지 않고, 못 받아도 경고하지 않는다. 화면은 앞의 값과 날짜를 그대로 보인다.
FPI = ROOT / "data/fpi.json"
ECI = "https://epoch.ai/data/eci_scores.csv"


def pace(p, b0, b1, t):   # p: (날짜, 최고점)인 신기록. 지수와 기준 기울기
    b = [((d - b0).days / 365.25, v) for d, v in p if b0 <= d <= b1]
    if len(b) < 3:
        return None, 0
    mx, my = sum(x for x, _ in b) / len(b), sum(v for _, v in b) / len(b)
    k = sum((x - mx) * (v - my) for x, v in b) / sum((x - mx) ** 2 for x, _ in b)
    top = lambda u: max(v for d, v in p if d <= u)
    return (top(t) - top(t.replace(year=t.year - 1))) / k, k


def fpi():
    t = NOW.date().replace(day=21)
    if NOW.date() < t:
        t = (t.replace(day=1) - D.timedelta(1)).replace(day=21)
    end = (t.replace(day=1) + D.timedelta(32)).replace(day=1) - D.timedelta(1)
    log, final = load(FPI, []), NOW.date() >= end
    old = next((x for x in log if x["d"] == t.isoformat()), None)
    if old and (old["final"] or not final) and "h" in log[-1]:
        return
    rows = [(D.date.fromisoformat(r["date"]), float(r["eci"]), r["Model"]) for r in csv.DictReader(io.StringIO(get(ECI))) if r["date"] and r["eci"]]
    rec = []
    for d, v, m in sorted(rows, key=lambda r: (r[0], -r[1])):
        if d <= t and (not rec or v > rec[-1][1]):
            rec.append((d, v, m))
    b0, b1 = D.date(2024, 9, 12), D.date(2025, 12, 21)
    p = [(d, v) for d, v, _ in rec]
    v, k = pace(p, b0, b1, t)
    if v is None or not 0 <= v < 50 or not 5 < k < 60:
        raise ValueError(f"값이 이상함 {v} {k}")
    # 속도가 그대로였어도 이만큼 나올 확률. 신기록의 간격과 오른 폭을 다시 뽑아 같은 계산을 되풀이하고, 기준 기울기도 매번 새로 구한다
    q = [x for x in p if x[0] >= b0]
    gap, jump = [(b[0] - a[0]).days for a, b in zip(q, q[1:])], [b[1] - a[1] for a, b in zip(q, q[1:])]
    R, hit, n = random.Random(1), 0, 0
    for _ in range(20000):
        d, c, z = b0, 0.0, [(b0, 0.0)]
        while (d := d + D.timedelta(R.choice(gap))) <= t:
            c += R.choice(jump); z.append((d, c))
        f, _k = pace(z, b0, b1, t)
        if f is not None:
            n += 1; hit += f >= v
    x = {"d": t.isoformat(), "v": round(v, 4), "p": round((hit + 1) / (n + 1), 3), "k": round(k, 4), "m": rec[-1][2], "eci": rec[-1][1], "got": NOW.date().isoformat(), "final": final}
    if old:
        x["first"] = old.get("first", old["v"])
    # 그래프에 쓰는 지난 값. 점수가 새로 매겨지면 과거도 달라지므로 같은 자료로 처음부터 다시 재고, 맨 끝 것에만 붙인다.
    # GPT-4(2023년 3월)부터 이어지는 기록이라 한 해 뒤인 2024년 3월이 첫 값이다
    h, u = [], D.date(2024, 3, 21)
    while u <= t:
        h.append([u.isoformat()[:7], round(pace(p, b0, b1, u)[0], 3)])
        u = (u.replace(day=1) + D.timedelta(32)).replace(day=21)
    x["h"] = h
    save(FPI, sorted([{k: v for k, v in y.items() if k != "h"} for y in log if y["d"] != x["d"]] + [x], key=lambda y: y["d"]))
    print("FPI", {k: v for k, v in x.items() if k != "h"}, len(h))


def fresh(H):
    cut = (NOW - D.timedelta(10)).strftime("%Y%m%d")
    good = [k for k in STRIP + SPARE if len(H[k]) > 1 and (futures(k, H[k]) or {"d": H[k][-1][0]})["d"] >= cut]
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
    for k, x in load(PRESS, {}).items():
        d = max(x, default="")
        if k in pub and d == H[k][-1][0]:
            pub[k]["press"] = {"d": d, "src": x[d]}
    for k in ("brent", "wti"):
        if k in pub and (x := futures(k, H[k])):
            pub[k]["fut"] = x
    cp = dict(map(tuple, H["cpi"]))
    pub["cpi"]["yoy"] = [[d, round((v / cp[str(int(d) - 100)] - 1) * 100, 1)] for d, v in H["cpi"] if str(int(d) - 100) in cp][-25:]
    strip = [{"k": k, **{f: pub[k][f] for f in ("n", "s", "dp", "u", "t")}, "d": H[k][-1][0], "v": H[k][-1][1], "p": H[k][-2][1]} | ({"t": "선물"} | {f: x[f] for f in ("d", "v", "p")} if (x := pub[k].get("fut")) else {}) for k in fresh(H)]
    save(OUT / "strip.json", {"items": strip, "of": rel["of"]})
    top = lambda k: (pub[k]["fut"]["d"], pub[k]["fut"]["v"]) if "fut" in pub[k] else H[k][-1]
    P, S, cut = polls(), assembly(), (NOW - D.timedelta(10)).strftime("%Y%m%d")
    save(OUT / "all.json", {"at": NOW.isoformat(timespec="minutes"), "series": pub, "polls": P, "assembly": S, "related": rel["by"]})
    # 편집국의 지표 칸이 읽는 요약. old는 열흘 넘게 새 값이 없는 시장 지표(가끔 바뀌는 정책금리와 달마다 나오는 물가는 뺀다)
    save(OUT / "status.json", {"at": NOW.isoformat(timespec="minutes"), "warn": WARN[:12],
        "items": [{"n": m["n"], "u": m["u"], "dp": m["dp"], "d": d, "v": v, "old": not (m.get("step") or m.get("monthly")) and d < cut} for k, m in SERIES.items() if H[k] for d, v in [top(k)]],
        "poll": {f: P["polls"][-1][f] for f in ("to", "yes", "no")} if P["polls"] else None, "seat": S["asof"]})
    if x := load(FPI, []):
        save(OUT / "fpi.json", x[-1])
    (OUT / ".nojekyll").touch()


if __name__ == "__main__":
    if sys.argv[1:2] == ["seats"]:
        seats(sys.argv[2:]); sys.exit()
    if sys.argv[1:2] and sys.argv[1] in ("close", "oil", "rate"):
        {"close": close, "oil": oil, "rate": rate}[sys.argv[1]](sys.argv[2:]); sys.exit()
    if sys.argv[1:] == ["due"]:
        due(); sys.exit()
    only = sys.argv[1:] == ["build"]
    if not only:
        collect()
        calendar()
        try:
            fpi()
        except Exception as e:
            print(f"FPI: 새로 재지 못함 ({hide(e)})")
    build(load(ROOT / "data/related.json", {"by": {}, "of": {}}) if only else related())
    if WARN:
        (OUT / "warn.txt").write_text("\n".join(WARN) + "\n", "utf-8")
        print("\n".join("경고: " + w for w in WARN))
    else:
        print("이상 없음")
