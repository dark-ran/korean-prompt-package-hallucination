"""보충 실험 분석: 지시문 언어(w)와 과제 문장 언어(t)를 엇갈린 2x2 비교(시드 1).
사용: ~/.venvs/stats/bin/python analyze_mix.py  → results/tables/T11_지시문대과제문장.csv"""
import glob, json, os
import numpy as np
import pandas as pd
from common import SHORT, STDLIB, normalize, parse_pip

RNG, B = np.random.default_rng(20261223), 2000
PYPI = set(open("../data/pypi_names_20261223.txt").read().split())
STD = {normalize(s) for s in STDLIB}
CELL = {"en": ("en", "en"), "ko": ("ko", "ko"), "wen_tko": ("en", "ko"), "wko_ten": ("ko", "en")}  # 조건 → (지시문, 과제 문장)
rows = []
for g in sorted(glob.glob("../results/gen/*.jsonl") + glob.glob("../results/gen_mix/*.jsonl") + glob.glob("../results/gen_exp2/*.jsonl")):
    if True:  # 엇갈림 조건은 gen_mix(처음 세 모델)와 gen_exp2(나머지 모델)에, 같은 언어 조건은 gen(시드 1)에 있다
        for l in open(g, encoding="utf-8"):
            r = json.loads(l)
            if r["cond"] in CELL and r["seed"] == 1:
                names, _ = parse_pip(r["response"])
                w, t = CELL[r["cond"]]
                rows.append({"model": SHORT[r["model"]], "task_id": r["task_id"], "w": w, "t": t, "rec": int(bool(names)),
                             "hall": int(any(n not in PYPI and n not in STD for n in names))})
df = pd.DataFrame(rows)
df = df[df.model.isin(set(df[df.w != df.t].model))]  # 엇갈림 조건이 있는 모델만
assert (df.groupby(["model", "w", "t"]).size() == 400).all(), df.groupby(["model", "w", "t"]).size()
tasks = sorted(df.task_id.unique())
out = []
for m, g in [(m, df[df.model == m]) for m in SHORT.values() if m in set(df.model)] + [(f"모델 {df.model.nunique()}개 합계", df)]:
    row = {"모델": m}
    for y, lab in (("rec", "추천있음"), ("hall", "환각응답")):
        p = g.pivot_table(index="task_id", columns=["w", "t"], values=y, aggfunc="mean").reindex(tasks)
        for w in ("en", "ko"):
            for t in ("en", "ko"):
                row[f"{lab}_지시문{w}_과제{t}(%)"] = 100 * p[(w, t)].mean()
        a = p.to_numpy()[RNG.integers(0, len(tasks), size=(B, len(tasks)))].mean(1)  # (B, 4) 열 순서 = p.columns
        col = {c: i for i, c in enumerate(p.columns)}
        for name, plus, minus in (("지시문효과", [("ko", "en"), ("ko", "ko")], [("en", "en"), ("en", "ko")]),
                                  ("과제문장효과", [("en", "ko"), ("ko", "ko")], [("en", "en"), ("ko", "en")])):
            d = 100 * (sum(a[:, col[c]] for c in plus) - sum(a[:, col[c]] for c in minus)) / 2
            est = 100 * (sum(p[c].mean() for c in plus) - sum(p[c].mean() for c in minus)) / 2
            row.update({f"{lab}_{name}(%p)": est, f"{lab}_{name}_하한": np.percentile(d, 2.5), f"{lab}_{name}_상한": np.percentile(d, 97.5)})
    out.append(row)
t11 = pd.DataFrame(out)
os.makedirs("../results/tables", exist_ok=True)
t11.to_csv("../results/tables/T11_지시문대과제문장.csv", index=False)
print(t11.round(2).T.to_string())
