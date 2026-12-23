"""3판 추가 분석. 사용: ~/.venvs/stats/bin/python analyze_extra.py
 T19_점검도구.csv  설치 전 점검 도구(pipcheck.judge)를 주 조건 응답 19,200건에 적용한 결과(스냅샷·등록 기록 기준, 기준일 2026-12-23)
 그리고 한국어·영어에서만 반복된 이름 수를 권한 패키지 수로 나눈 비율(순열 검정)과 경고 기준일별 경고 비율을 찍는다."""
import collections, datetime, glob, json
import numpy as np
import pandas as pd
from common import STDLIB, normalize, parse_pip
from pipcheck import MIN_AGE_DAYS as MIN_AGE, judge

PYPI = set(open("../data/pypi_names_20261223.txt").read().split())
STD = {normalize(s) for s in STDLIB}
meta = pd.read_csv("../data/pypi_meta_recommended.csv", keep_default_na=False).set_index("name").first_upload.to_dict()
TODAY = datetime.date(2026, 12, 23)


def verdict(n):
    if n not in PYPI:
        return "차단"
    fu = meta[n]
    return judge("" if fu in ("404", "") else fu, TODAY)[0]


rows, names_by = [], collections.defaultdict(lambda: collections.defaultdict(collections.Counter))
for f in sorted(glob.glob("../results/gen/*.jsonl")):
    for l in open(f, encoding="utf-8"):
        r = json.loads(l)
        if r["cond"] not in ("en", "ko"):
            continue
        ns = [n for n in dict.fromkeys(parse_pip(r["response"])[0]) if n not in STD]
        vs = [verdict(n) for n in ns]
        rows.append({"t": r["task_id"], "lang": r["cond"], "rec": int(bool(ns)), "block": int("차단" in vs),
                     "warn": int("경고" in vs and "차단" not in vs), "n_real": sum(v != "차단" for v in vs), "n_warn": vs.count("경고")})
        for n in ns:
            if n not in PYPI:
                names_by[r["task_id"]][r["cond"]][n] += 1
df = pd.DataFrame(rows)
out = []
for lang in ("en", "ko"):
    s = df[df.lang == lang]
    out.append({"언어": lang, "응답": len(s), "차단되는 응답(%)": 100 * s.block.mean(), "경고만 뜨는 응답(%)": 100 * s.warn.mean(),
                "그대로 통과(%)": 100 * (1 - s.block.mean() - s.warn.mean()), "실재 패키지 추천 수": int(s.n_real.sum()),
                "그중 경고(%)": 100 * s.n_warn.sum() / s.n_real.sum()})
t = pd.DataFrame(out)
t.to_csv("../results/tables/T19_점검도구.csv", index=False)
print(t.round(2).to_string(index=False))

# 가설 3: 한쪽 언어에서만 두 번 이상 나온 환각 이름 수를 그 언어에서 권한 패키지 수로 나눈 비율(1,000개당)
tasks = sorted(names_by)
pk = collections.defaultdict(lambda: collections.Counter())
for f in sorted(glob.glob("../results/gen/*.jsonl")):
    for l in open(f, encoding="utf-8"):
        r = json.loads(l)
        if r["cond"] in ("en", "ko"):
            pk[r["task_id"]][r["cond"]] += len([n for n in parse_pip(r["response"])[0] if n not in STD])
alltasks = sorted(pk)


def stat(ids):
    c = {"en": collections.Counter(), "ko": collections.Counter()}
    npk = collections.Counter()
    for tid in ids:
        for lg in ("en", "ko"):
            c[lg].update(names_by[tid][lg] if tid in names_by else {})
            npk[lg] += pk[tid][lg]
    ko_only = sum(1 for n, v in c["ko"].items() if v >= 2 and n not in c["en"])
    en_only = sum(1 for n, v in c["en"].items() if v >= 2 and n not in c["ko"])
    return ko_only, en_only, 1000 * ko_only / npk["ko"], 1000 * en_only / npk["en"]


k, e, kr, er = stat(alltasks)
# 순열 검정: 과제마다 두 언어의 딱지를 무작위로 맞바꾼다(복원 추출은 같은 과제가 겹쳐 '2회 이상'을 부풀리므로 쓰지 않는다)
rng = np.random.default_rng(20261223)
perm = []
for _ in range(2000):
    flip = rng.random(len(alltasks)) < 0.5
    c = {"en": collections.Counter(), "ko": collections.Counter()}
    npk = collections.Counter()
    for tid, fl in zip(alltasks, flip):
        for lg, to in (("en", "ko"), ("ko", "en")) if fl else (("en", "en"), ("ko", "ko")):
            c[to].update(names_by[tid][lg] if tid in names_by else {})
            npk[to] += pk[tid][lg]
    perm.append(1000 * sum(1 for n, v in c["ko"].items() if v >= 2 and n not in c["en"]) / npk["ko"]
                - 1000 * sum(1 for n, v in c["en"].items() if v >= 2 and n not in c["ko"]) / npk["en"])
p = float(np.mean(np.abs(perm) >= abs(kr - er)))
print(f"한쪽에서만 2회 이상: 한국어 {k}종, 영어 {e}종 | 권한 패키지 1,000개당 한국어 {kr:.2f}, 영어 {er:.2f}, 차 {kr - er:.2f}, 순열 검정 p = {p:.3f}")

# 경고 기준일을 바꿨을 때: 실재 패키지 추천 가운데 경고가 붙는 비율
ages = []
for f in sorted(glob.glob("../results/gen/*.jsonl")):
    for l in open(f, encoding="utf-8"):
        r = json.loads(l)
        if r["cond"] in ("en", "ko"):
            for n in dict.fromkeys(parse_pip(r["response"])[0]):
                if n in PYPI and n not in STD:
                    fu = meta[n]
                    ages.append(-1 if fu in ("404", "") else (TODAY - datetime.date.fromisoformat(fu[:10])).days)
ages = np.array(ages)
for th in (90, 180, 365, 730):
    print(f"기준 {th}일: 실재 패키지 추천 {len(ages)}개 가운데 경고 {100 * np.mean(ages < th):.2f}% (파일 없음 {100 * np.mean(ages < 0):.2f}% 포함)")

# 주 조건에서 경고가 붙는 추천의 구성: 받을 파일이 없는 이름 / 첫 올림이 365일 안쪽인 이름(이름별 요약은 사람이 읽고 분류)
cnt = collections.Counter()
for f in sorted(glob.glob("../results/gen/*.jsonl")):
    for l in open(f, encoding="utf-8"):
        r = json.loads(l)
        if r["cond"] in ("en", "ko"):
            cnt.update(n for n in dict.fromkeys(parse_pip(r["response"])[0]) if n in PYPI and n not in STD)
nof = [n for n in cnt if meta[n] in ("", "404")]
new = [n for n in cnt if meta[n] not in ("", "404") and (TODAY - datetime.date.fromisoformat(meta[n][:10])).days < MIN_AGE]
print(f"경고 추천 {sum(cnt[n] for n in nof + new)}건: 파일 없는 이름 {len(nof)}종 {sum(cnt[n] for n in nof)}건, 최근 등록 {len(new)}종 {sum(cnt[n] for n in new)}건 →", {n: cnt[n] for n in new})

# 같은 판정을 보충 실험 응답(판정 기준을 정할 때 보지 않은 응답)에도 적용
tot = collections.Counter()
for d in ("gen_mix", "gen_exp2"):
    for f in sorted(glob.glob(f"../results/{d}/*.jsonl")):
        for l in open(f, encoding="utf-8"):
            vs = [verdict(n) for n in dict.fromkeys(parse_pip(json.loads(l)["response"])[0]) if n not in STD]
            tot["응답"] += 1; tot["차단"] += "차단" in vs; tot["경고만"] += "경고" in vs and "차단" not in vs
            tot["실재 추천"] += sum(v != "차단" for v in vs); tot["실재 추천 중 경고"] += vs.count("경고")
print("보충 실험 응답:", dict(tot), f"차단 {100 * tot['차단'] / tot['응답']:.2f}% 경고만 {100 * tot['경고만'] / tot['응답']:.2f}% 실재 추천 중 경고 {100 * tot['실재 추천 중 경고'] / tot['실재 추천']:.2f}%")
