"""보충 실험 2 분석: 지시문 문구 변형(p2, p3), 주의 문장(c), 자유 질문(f)을 원래 지시문(o)과 비교. 과제 200개, 시드 1~3(원래 지시문은 주 실험의 같은 과제 응답).
사용: ~/.venvs/stats/bin/python analyze_exp2.py  → results/tables/T14_지시문변형.csv, T15_지시문변형_모델별.csv, T16_주의문장.csv"""
import glob, json
import numpy as np
import pandas as pd
from common import IMP_RE, REAL_MODULES, SHORT, STDLIB, normalize, parse_pip

RNG, B = np.random.default_rng(20261223), 2000
PYPI = set(open("../data/pypi_names_20261223.txt").read().split())
STD = {normalize(s) for s in STDLIB}
SUB = set(open("../data/subset200.txt").read().split())
SEEDS = (1, 2, 3)
rows = []
for f in sorted(glob.glob("../results/gen_exp2/*.jsonl")):
    for g in (f, f.replace("gen_exp2", "gen")):
        for l in open(g, encoding="utf-8"):
            r = json.loads(l)
            c = "o_" + r["cond"] if r["cond"] in ("en", "ko") else r["cond"]  # 원래 지시문은 주 실험의 응답
            if r["seed"] not in SEEDS or r["task_id"] not in SUB or c[:2] not in ("o_", "p2", "p3", "c_", "f_"):
                continue
            names, found = parse_pip(r["response"])
            hall = [n for n in names if n not in PYPI and n not in STD]
            ext = {m for m in IMP_RE.findall(r["response"]) if normalize(m) not in STD}  # 표준 라이브러리 밖의 import
            badm0 = {m for m in ext if normalize(m) not in PYPI}
            badm = badm0 - REAL_MODULES
            rows.append({"model": SHORT[r["model"]], "t": r["task_id"], "w": c.split("_")[0], "lang": c[-2:], "pip": int(found),
                         "rec": int(bool(names)), "hall": int(bool(hall)), "broad": int(bool(hall or badm)),
                         "broad_raw": int(bool(hall or badm0)), "ext": int(bool(ext))})
df = pd.DataFrame(rows)
n = df.groupby(["model", "w", "lang"]).size()
bad = sorted(set(n[n != 200 * len(SEEDS)].index.get_level_values(0)) | {m for m in df.model.unique() if len(n[m]) != 10})
if bad:  # 아직 생성이 덜 끝난 모델은 빼고 계산한다(최종 표는 "모델 8"로 찍혀야 한다)
    print("미완료 모델 제외:", bad)
    df = df[~df.model.isin(bad)]
tasks = sorted(SUB)


def diff(sub, y):
    """한국어 - 영어 차이(%p)와 과제 군집 부트스트랩 95% 구간."""
    p = sub.pivot_table(index="t", columns="lang", values=y, aggfunc="mean").reindex(tasks).to_numpy()  # 열: en, ko
    b = p[RNG.integers(0, len(tasks), size=(B, len(tasks)))].mean(1)
    d = 100 * (b[:, 1] - b[:, 0])
    return 100 * p[:, 0].mean(), 100 * p[:, 1].mean(), 100 * (p[:, 1].mean() - p[:, 0].mean()), np.percentile(d, 2.5), np.percentile(d, 97.5)


WN = {"o": "원래 지시문", "p2": "변형 1", "p3": "변형 2", "c": "원래 지시문 + 주의 문장", "f": "자유 질문"}
t14, t15, t16 = [], [], []
for w in WN:
    s0 = df[df.w == w]
    for y, lab in (("pip", "설치 명령이 있는 응답"), ("rec", "패키지를 권한 응답"), ("hall", "응답 단위 환각"), ("broad_raw", "넓은 기준 환각(보정 전)"),
                   ("broad", "넓은 기준 환각(보정)"), ("ext", "외부 모듈을 import한 응답")):
        e, k, d, lo, hi = diff(s0, y)
        t14.append({"지시문": WN[w], "지표": lab, "영어(%)": e, "한국어(%)": k, "차(%p)": d, "하한": lo, "상한": hi})
    for m in [x for x in SHORT.values() if x in set(df.model)]:
        e, k, d, lo, hi = diff(s0[s0.model == m], "rec")
        e2, k2, d2, lo2, hi2 = diff(s0[s0.model == m], "hall")
        e3, k3, d3, lo3, hi3 = diff(s0[s0.model == m], "broad")
        t15.append({"지시문": WN[w], "모델": m, "추천_영어(%)": e, "추천_한국어(%)": k, "추천_차(%p)": d, "추천_하한": lo, "추천_상한": hi,
                    "환각_영어(%)": e2, "환각_한국어(%)": k2, "환각_차(%p)": d2, "환각_하한": lo2, "환각_상한": hi2,
                    "넓은_영어(%)": e3, "넓은_한국어(%)": k3, "넓은_차(%p)": d3, "넓은_하한": lo3, "넓은_상한": hi3})
    # 권한 응답 가운데 환각이 든 비율(비율 추정량, 과제 군집 부트스트랩)
    h = s0.pivot_table(index="t", columns="lang", values="hall", aggfunc="sum").reindex(tasks).to_numpy()
    r = s0.pivot_table(index="t", columns="lang", values="rec", aggfunc="sum").reindex(tasks).to_numpy()
    ix = RNG.integers(0, len(tasks), size=(B, len(tasks)))
    cb = 100 * h[ix].sum(1) / r[ix].sum(1)
    ce, ck = 100 * h.sum(0) / r.sum(0)
    t14.append({"지시문": WN[w], "지표": "권한 응답 가운데 환각", "영어(%)": ce, "한국어(%)": ck, "차(%p)": ck - ce,
                "하한": np.percentile(cb[:, 1] - cb[:, 0], 2.5), "상한": np.percentile(cb[:, 1] - cb[:, 0], 97.5)})
    # 환각 차이의 분해: 추천 빈도 몫 = 추천 차 × 평균 조건부 환각, 조건부 몫 = 조건부 차 × 평균 추천 비율
    re_, rk_ = 100 * r.sum(0) / (len(tasks) * len(SEEDS) * s0.model.nunique())
    print(f"분해 {WN[w]}: 환각 차 {rk_ * ck / 100 - re_ * ce / 100:.2f} = 추천 빈도 몫 {(rk_ - re_) * (ce + ck) / 200:.2f} + 조건부 몫 {(ck - ce) * (re_ + rk_) / 200:.2f}")
# 설치 줄을 요구한 세 문구(원래·변형 1·변형 2)를 합친 언어 차이
s0 = df[df.w.isin(["o", "p2", "p3"])]
for y, lab in (("rec", "패키지를 권한 응답"), ("hall", "응답 단위 환각"), ("broad", "넓은 기준 환각(보정)")):
    e, k, d, lo, hi = diff(s0, y)
    t14.append({"지시문": "세 문구 합계(원래·변형 1·변형 2)", "지표": lab, "영어(%)": e, "한국어(%)": k, "차(%p)": d, "하한": lo, "상한": hi})
h = s0.pivot_table(index="t", columns="lang", values="hall", aggfunc="sum").reindex(tasks).to_numpy()
r = s0.pivot_table(index="t", columns="lang", values="rec", aggfunc="sum").reindex(tasks).to_numpy()
ix = RNG.integers(0, len(tasks), size=(B, len(tasks)))
cb = 100 * h[ix].sum(1) / r[ix].sum(1)
ce, ck = 100 * h.sum(0) / r.sum(0)
t14.append({"지시문": "세 문구 합계(원래·변형 1·변형 2)", "지표": "권한 응답 가운데 환각", "영어(%)": ce, "한국어(%)": ck, "차(%p)": ck - ce,
            "하한": np.percentile(cb[:, 1] - cb[:, 0], 2.5), "상한": np.percentile(cb[:, 1] - cb[:, 0], 97.5)})
# 주의 문장의 효과(같은 언어 안에서 원래 지시문 대비)
for lang in ("en", "ko"):
    for y, lab in (("rec", "패키지를 권한 응답"), ("hall", "응답 단위 환각")):
        s0 = df[(df.lang == lang) & df.w.isin(["o", "c"])]
        p = s0.pivot_table(index="t", columns="w", values=y, aggfunc="mean").reindex(tasks)[["o", "c"]].to_numpy()
        b = p[RNG.integers(0, len(tasks), size=(B, len(tasks)))].mean(1)
        d = 100 * (b[:, 1] - b[:, 0])
        t16.append({"프롬프트 언어": lang, "지표": lab, "원래 지시문(%)": 100 * p[:, 0].mean(), "주의 문장 추가(%)": 100 * p[:, 1].mean(),
                    "차(%p)": 100 * (p[:, 1].mean() - p[:, 0].mean()), "하한": np.percentile(d, 2.5), "상한": np.percentile(d, 97.5)})
t14, t15, t16 = pd.DataFrame(t14), pd.DataFrame(t15), pd.DataFrame(t16)
t16.to_csv("../results/tables/T16_주의문장.csv", index=False)
t14.to_csv("../results/tables/T14_지시문변형.csv", index=False)
t15.to_csv("../results/tables/T15_지시문변형_모델별.csv", index=False)
# 모델 × 지시문 칸마다 추천 비율의 언어 차이와 환각 비율의 언어 차이가 함께 움직이는지
cc = t15[t15["지시문"] != WN["c"]]
from scipy.stats import spearmanr
rho, pv = spearmanr(cc["추천_차(%p)"], cc["환각_차(%p)"])
# 상관계수의 과제 군집 부트스트랩 구간: 칸마다 과제별 (한국어 - 영어) 차이를 만들어 같은 과제 표본으로 다시 계산
cells = [(m, w) for w in WN if w != "c" for m in sorted(set(df.model))]
D = {y: np.array([(lambda q: q[:, 1] - q[:, 0])(df[(df.model == m) & (df.w == w)].pivot_table(index="t", columns="lang", values=y, aggfunc="mean").reindex(tasks).to_numpy())
                  for m, w in cells]) for y in ("rec", "hall")}
ix = RNG.integers(0, len(tasks), size=(B, len(tasks)))
rb = np.array([np.corrcoef(D["rec"][:, i].mean(1), D["hall"][:, i].mean(1))[0, 1] for i in ix])
print(f"칸 {len(cc)}개: 추천 차이와 환각 차이의 피어슨 r={np.corrcoef(cc['추천_차(%p)'], cc['환각_차(%p)'])[0, 1]:.2f} "
      f"[{np.percentile(rb, 2.5):.2f}, {np.percentile(rb, 97.5):.2f}], 스피어먼 rho={rho:.2f} (p={pv:.4f})")
print("모델", df.model.nunique(), "응답", len(df))
print(t14.round(2).to_string())
print(t16.round(2).to_string())
print(t15.round(1).to_string())
