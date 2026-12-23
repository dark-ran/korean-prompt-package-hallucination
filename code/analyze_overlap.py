"""환각 이름 집합이 언어 사이에서 얼마나 겹치는지를, 같은 언어의 다른 시드끼리 겹치는 정도(기준선)와 견준다.
사용: ~/.venvs/stats/bin/python analyze_overlap.py → results/tables/T17_이름겹침.csv (주 실험 gen, 영어·한국어, 시드 1~3)
보충 실험 2의 세 문구를 합친 '권한 응답 가운데 환각'도 함께 찍는다."""
import glob, itertools, json
import numpy as np
import pandas as pd
from common import STDLIB, normalize, parse_pip

PYPI = set(open("../data/pypi_names_20261223.txt").read().split())
STD = {normalize(s) for s in STDLIB}
S = {}  # (언어, 시드) -> 환각 이름 집합
for f in sorted(glob.glob("../results/gen/*.jsonl")):
    for l in open(f, encoding="utf-8"):
        r = json.loads(l)
        if r["cond"] in ("en", "ko"):
            S.setdefault((r["cond"], r["seed"]), set()).update(n for n in parse_pip(r["response"])[0] if n not in PYPI and n not in STD)
jac = lambda a, b: len(a & b) / len(a | b)
out = []
for a, b in itertools.combinations((1, 2, 3), 2):
    out += [("영어 시드끼리", a, b, jac(S["en", a], S["en", b])), ("한국어 시드끼리", a, b, jac(S["ko", a], S["ko", b])),
            ("영어 대 한국어(다른 시드)", a, b, jac(S["en", a], S["ko", b])), ("영어 대 한국어(다른 시드)", b, a, jac(S["en", b], S["ko", a]))]
out += [("영어 대 한국어(같은 시드)", s, s, jac(S["en", s], S["ko", s])) for s in (1, 2, 3)]
t = pd.DataFrame(out, columns=["비교", "시드_가", "시드_나", "자카드"])
t.to_csv("../results/tables/T17_이름겹침.csv", index=False)
print({k: len(v) for k, v in S.items()})
print(t.groupby("비교")["자카드"].agg(["mean", "min", "max", "size"]).round(3))
# 시드 하나의 집합 크기가 다르므로, 작은 집합 기준 겹침 비율(|A∩B|/min)도 본다
ov = lambda a, b: len(a & b) / min(len(a), len(b))
print("작은 집합 기준 겹침: 영어끼리", np.mean([ov(S["en", a], S["en", b]) for a, b in itertools.combinations((1, 2, 3), 2)]).round(3),
      "한국어끼리", np.mean([ov(S["ko", a], S["ko", b]) for a, b in itertools.combinations((1, 2, 3), 2)]).round(3),
      "영어 대 한국어", np.mean([ov(S["en", a], S["ko", b]) for a in (1, 2, 3) for b in (1, 2, 3)]).round(3))

# 과제 군집 부트스트랩: (같은 언어 시드끼리 평균 자카드) - (언어 사이 다른 시드 평균 자카드)
T = {}  # 과제 -> (언어, 시드) -> 이름 집합
for f in sorted(glob.glob("../results/gen/*.jsonl")):
    for l in open(f, encoding="utf-8"):
        r = json.loads(l)
        if r["cond"] in ("en", "ko"):
            T.setdefault(r["task_id"], {}).setdefault((r["cond"], r["seed"]), set()).update(
                n for n in parse_pip(r["response"])[0] if n not in PYPI and n not in STD)
tasks = sorted(T)
rng = np.random.default_rng(20261223)


def stat(ids):
    U = {k: set().union(*(T[t].get(k, set()) for t in ids)) for k in S}
    within = np.mean([jac(U[g, a], U[g, b]) for g in ("en", "ko") for a, b in itertools.combinations((1, 2, 3), 2)])
    cross = np.mean([jac(U["en", a], U["ko", b]) for a in (1, 2, 3) for b in (1, 2, 3) if a != b])
    return within, cross


w0, c0 = stat(tasks)
bs = np.array([stat([tasks[i] for i in rng.integers(0, len(tasks), len(tasks))]) for _ in range(2000)])
d = bs[:, 0] - bs[:, 1]
print(f"같은 언어 시드끼리 {w0:.3f}, 언어 사이 {c0:.3f}, 차 {w0 - c0:.3f} [{np.percentile(d, 2.5):.3f}, {np.percentile(d, 97.5):.3f}]")
