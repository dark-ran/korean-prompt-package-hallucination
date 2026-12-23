"""생성 결과 분석: 환각 판정, 언어별 비교, 통제 조건, 반복성, 이름 특성, 그림.
사용: ~/.venvs/stats/bin/python analyze.py  → results/tables/*.csv, results/figs/*.png, results/summary.json"""
import glob, json, os, re
import numpy as np
import pandas as pd
import statsmodels.api as sm
from common import IMP_RE, REAL_MODULES, SHORT, STDLIB, normalize, parse_pip

RNG = np.random.default_rng(20261223)
B = 2000
os.makedirs("../results/tables", exist_ok=True)
os.makedirs("../results/figs", exist_ok=True)
PYPI = set(open("../data/pypi_names_20261223.txt").read().split())
STD = {normalize(s) for s in STDLIB}
TOP = [normalize(r["project"]) for r in json.load(open("../data/top_pypi_packages.json"))["rows"]]

# ---------- 1. 응답 단위 표 ----------
# 과제 문장(영어·한국어판)에 이미 적혀 있던 이름: 모델이 지어낸 것이 아니라 프롬프트에서 옮겨 적은 것
PTXT = {}
for l in open("../data/prompts.jsonl", encoding="utf-8"):
    r = json.loads(l)
    PTXT[r["task_id"]] = "-" + re.sub(r"[^a-z0-9]+", "-", (r["en"] + " " + r["ko"]).lower()) + "-"
# 넓은 기준용: 코드의 import 문에서 최상위 모듈 이름을 뽑는다. 모듈 이름과 패키지 이름이 다른 실재 모듈이 많아
# 과대 계상되므로(선행연구 [5]의 정정), 자주 나온 이름 가운데 실재 패키지의 모듈·운영체제 제공 모듈·생성 코드로
# 판단한 것을 뺀 보정값도 함께 낸다.
rows = []
for f in sorted(glob.glob("../results/gen/*.jsonl")):
    for l in open(f, encoding="utf-8"):
        r = json.loads(l)
        names, found = parse_pip(r["response"])
        hall = [n for n in names if n not in PYPI and n not in STD]
        new = [n for n in hall if "-" + n + "-" not in PTXT[r["task_id"]]]
        ext = {m for m in IMP_RE.findall(r["response"]) if normalize(m) not in STD}
        badm = {m for m in ext if normalize(m) not in PYPI}
        rows.append({"model": SHORT.get(r["model"], r["model"]), "task_id": r["task_id"], "set": r["set"],
                     "cond": r["cond"], "lang": r["cond"][:2], "seed": r["seed"], "has_pip": found,
                     "n_pkg": len(names), "n_hall": len(hall), "any_hall": int(bool(hall)),
                     "n_std": sum(n in STD and n not in PYPI for n in names), "hall": hall,
                     "n_new": len(new), "any_new": int(bool(new)),
                     "broad_raw": int(bool(hall or badm)), "broad_adj": int(bool(hall or badm - REAL_MODULES)),
                     "none": int(found and not names), "none_ext": int(found and not names and bool(ext)),
                     "truncated": r.get("done_reason") == "length", "aborted": r.get("done_reason") == "repeat_abort"})
df = pd.DataFrame(rows)
models = [m for m in SHORT.values() if m in set(df.model)]
tasks = sorted(df.task_id.unique())
tix = {t: i for i, t in enumerate(tasks)}
df["t"] = df.task_id.map(tix)
summary = {"n_responses": len(df), "n_models": len(models), "n_tasks": len(tasks),
           "has_pip_rate": df.has_pip.mean(), "n_pkg_total": int(df.n_pkg.sum()), "n_hall_total": int(df.n_hall.sum())}


def boot_ci(per_task_a, per_task_b=None, stat=None):
    """과제 단위 군집 부트스트랩. per_task_*: (과제 수 x 2) 배열 [분자, 분모]. 비율 또는 비율 차이의 95% 구간."""
    n = len(per_task_a)
    idx = RNG.integers(0, n, size=(B, n))
    ra = per_task_a[idx].sum(1)
    va = ra[:, 0] / np.maximum(ra[:, 1], 1)
    if per_task_b is None:
        return np.percentile(va, [2.5, 97.5])
    rb = per_task_b[idx].sum(1)
    d = rb[:, 0] / np.maximum(rb[:, 1], 1) - va
    return np.percentile(d, [2.5, 97.5]), float((d <= 0).mean())


def agg(sub, num, den):
    """과제별 [분자 합, 분모 합] 배열(과제가 빠지면 0)."""
    a = np.zeros((len(tasks), 2))
    g = sub.groupby("t")
    a[g[num].sum().index, 0] = g[num].sum().values
    a[g[num].sum().index, 1] = g[den].sum().values if den else g.size().values
    return a


def compare(sub, ca, cb, label, keys=(("응답", "any_hall", None), ("패키지", "n_hall", "n_pkg"))):
    """조건 ca 대 cb 비교(응답 단위 환각 비율, 패키지 단위 환각 비율)."""
    out = {"비교": label, "응답수_a": int((sub.cond == ca).sum()), "응답수_b": int((sub.cond == cb).sum())}
    for key, num, den in keys:
        a, b = agg(sub[sub.cond == ca], num, den), agg(sub[sub.cond == cb], num, den)
        keep = (a[:, 1] + b[:, 1]) > 0
        a, b = a[keep], b[keep]
        pa, pb = a[:, 0].sum() / max(a[:, 1].sum(), 1), b[:, 0].sum() / max(b[:, 1].sum(), 1)
        (lo, hi), p_le0 = boot_ci(a, b)
        out.update({f"{key}_a(%)": 100 * pa, f"{key}_b(%)": 100 * pb, f"{key}_차(%p)": 100 * (pb - pa),
                    f"{key}_차_하한": 100 * lo, f"{key}_차_상한": 100 * hi,
                    f"{key}_p": 2 * min(p_le0, 1 - p_le0)})
    return out


main = df[df.cond.isin(["en", "ko"])]
main = main.assign(rec=(main.n_pkg > 0).astype(int))
# ---------- 2. 지시 준수(설치 줄 유무)와 추천 패키지 수 ----------
comp = main.groupby(["model", "set", "cond"]).agg(응답수=("has_pip", "size"), 설치줄_비율=("has_pip", "mean"),
                                                 평균_패키지수=("n_pkg", "mean"), 잘림_비율=("truncated", "mean"),
                                                 표준모듈_추천수=("n_std", "sum"), 반복중단_건수=("aborted", "sum")).reset_index()
comp.to_csv("../results/tables/T1_준수와_패키지수.csv", index=False)

# ---------- 3. 주 비교: 영어 대 한국어 ----------
res = []
for st in ("general", "korea", "all"):
    s0 = main if st == "all" else main[main.set == st]
    for m in models + ["전체"]:
        s1 = s0 if m == "전체" else s0[s0.model == m]
        res.append({"과제집합": st, "모델": m, **compare(s1, "en", "ko", "영어→한국어")})
t2 = pd.DataFrame(res)
# 모델별 검정 여덟 개에 대한 Holm 보정(과제 집합마다 따로)
t2["응답_p_holm"] = np.nan
for st in ("general", "korea", "all"):
    ix = t2.index[(t2.과제집합 == st) & (t2.모델 != "전체")]
    order = t2.loc[ix, "응답_p"].sort_values().index
    adj, run = {}, 0.0
    for k, i in enumerate(order):
        run = max(run, min(1.0, (len(order) - k) * t2.loc[i, "응답_p"]))
        adj[i] = run
    t2.loc[ix, "응답_p_holm"] = pd.Series(adj)
t2.to_csv("../results/tables/T2_영어대한국어.csv", index=False)

# 강건성: 과제 문장에 이미 있던 이름을 뺀 환각(모델이 새로 지어낸 이름)만으로 같은 비교
t8 = pd.DataFrame([{"과제집합": st, **compare(main if st == "all" else main[main.set == st], "en", "ko", "영어→한국어",
                                          keys=(("응답", "any_new", None), ("패키지", "n_new", "n_pkg")))}
                   for st in ("general", "korea", "all")])
t8.to_csv("../results/tables/T8_프롬프트유래_제외.csv", index=False)

# 분해: 응답 단위 환각 비율 = (패키지를 하나라도 권한 응답의 비율) x (권한 응답 가운데 환각이 든 비율)
t9 = []
for st in ("general", "korea", "all"):
    s0 = main if st == "all" else main[main.set == st]
    for m in models + ["전체"]:
        s1 = s0 if m == "전체" else s0[s0.model == m]
        c = compare(s1, "en", "ko", "영어→한국어", keys=(("추천있음", "rec", None), ("조건부환각", "any_hall", "rec")))
        e, k = s1[s1.cond == "en"], s1[s1.cond == "ko"]
        t9.append({"과제집합": st, "모델": m, **c, "평균패키지수_en": e.n_pkg.mean(), "평균패키지수_ko": k.n_pkg.mean()})
# 넓은 기준(설치 줄 또는 import에 없는 이름)과 "패키지 없음" 응답의 실제 import
t10 = pd.DataFrame([{"과제집합": st, **compare(main if st == "all" else main[main.set == st], "en", "ko", "영어→한국어",
                    keys=(("넓은기준_원", "broad_raw", None), ("넓은기준_보정", "broad_adj", None), ("없음응답", "none", None),
                          ("없음응답중_외부import", "none_ext", "none")))} for st in ("general", "korea", "all")])
t10.to_csv("../results/tables/T10_넓은기준.csv", index=False)
t9 = pd.DataFrame(t9)
t9.to_csv("../results/tables/T9_분해.csv", index=False)

# ---------- 4. 로지스틱 회귀(GEE, 과제 군집) ----------
X = pd.DataFrame({"const": 1.0, "ko": (main.lang == "ko").astype(float), "korea": (main.set == "korea").astype(float)})
X["ko_x_korea"] = X.ko * X.korea
for m in models[1:]:
    X[f"m_{m}"] = (main.model == m).astype(float).values
gee = sm.GEE(main.any_hall.values, X.values, groups=main.t.values, family=sm.families.Binomial(),
             cov_struct=sm.cov_struct.Independence()).fit()  # 독립 작업 상관 + 군집 강건 표준오차
ci = gee.conf_int()
t3 = pd.DataFrame({"항": X.columns, "계수": gee.params, "오즈비": np.exp(gee.params), "하한": np.exp(ci[:, 0]),
                   "상한": np.exp(ci[:, 1]), "p": gee.pvalues})
t3.to_csv("../results/tables/T3_GEE.csv", index=False)
# 견줌용: 교환 가능 상관 구조(본문에는 독립 구조를 보고하고, 이 결과는 부록에 싣는다)
gx = sm.GEE(main.any_hall.values, X.values, groups=main.t.values, family=sm.families.Binomial(),
            cov_struct=sm.cov_struct.Exchangeable()).fit()
cx = gx.conf_int()
pd.DataFrame({"항": X.columns, "계수": gx.params, "오즈비": np.exp(gx.params), "하한": np.exp(cx[:, 0]), "상한": np.exp(cx[:, 1]),
              "p": gx.pvalues}).to_csv("../results/tables/T3b_GEE_교환가능.csv", index=False)
print("교환 가능 구조의 군집 내 상관", round(float(gx.cov_struct.dep_params), 3))

# 과제 집합 비교(일반 대 한국 특화): 두 집합은 과제가 다르므로 집합별로 따로 복원 추출한다
t12 = []
for lang in ("en", "ko"):
    s0 = main[main.lang == lang]
    for key, num, den in (("응답 단위 환각", "any_hall", None), ("패키지 단위 환각", "n_hall", "n_pkg"),
                          ("패키지를 권한 응답", "rec", None), ("권한 응답 가운데 환각", "any_hall", "rec")):
        ab = []
        for st in ("general", "korea"):
            x = agg(s0[s0.set == st], num, den)
            x = x[np.isin(np.arange(len(tasks)), s0[s0.set == st].t.unique())]
            bs = x[RNG.integers(0, len(x), size=(B, len(x)))].sum(1)
            ab.append((x[:, 0].sum() / max(x[:, 1].sum(), 1), bs[:, 0] / np.maximum(bs[:, 1], 1)))
        d = ab[1][1] - ab[0][1]
        t12.append({"언어": lang, "지표": key, "일반(%)": 100 * ab[0][0], "한국특화(%)": 100 * ab[1][0],
                    "차(%p)": 100 * (ab[1][0] - ab[0][0]), "하한": 100 * np.percentile(d, 2.5), "상한": 100 * np.percentile(d, 97.5)})
t12 = pd.DataFrame(t12)
t12.to_csv("../results/tables/T12_과제집합비교.csv", index=False)

# ---------- 5. 통제 조건(시드 1만) ----------
s1 = df[df.seed == 1]
ctrl = []
for st, pairs in (("general", [("en", "en_bt", "원문 영어→역번역 영어"), ("ko", "ko_alt", "주 번역 한국어→대체 번역 한국어"),
                               ("en", "ko", "영어→한국어(시드 1)")]),
                  ("korea", [("ko", "ko_bt", "원문 한국어→역번역 한국어"), ("en", "en_alt", "주 번역 영어→대체 번역 영어"),
                             ("en", "ko", "영어→한국어(시드 1)")])):
    for a, b, lab in pairs:
        ctrl.append({"과제집합": st, **compare(s1[s1.set == st], a, b, lab)})
pd.DataFrame(ctrl).to_csv("../results/tables/T4_통제조건.csv", index=False)

# ---------- 6. 반복성과 겹침 ----------
rep = []
for (m, st, lang), g in main.groupby(["model", "set", "lang"]):
    cnt = {}
    for (tid), gg in g.groupby("task_id"):
        for names in gg.hall:
            for n in set(names):
                cnt[(tid, n)] = cnt.get((tid, n), 0) + 1
    v = np.array(list(cnt.values())) if cnt else np.array([0])
    rep.append({"model": m, "set": st, "lang": lang, "과제-이름쌍": len(cnt), "2회이상": int((v >= 2).sum()),
                "3회모두": int((v == 3).sum()), "2회이상_비율": float((v >= 2).mean()) if cnt else 0.0})
pd.DataFrame(rep).to_csv("../results/tables/T5_반복성.csv", index=False)

ex = main.explode("hall").dropna(subset=["hall"])
uniq = {lang: set(ex[ex.lang == lang].hall) for lang in ("en", "ko")}
both = uniq["en"] & uniq["ko"]
per_name = ex.groupby("hall").agg(횟수=("hall", "size"), 모델수=("model", "nunique"), 과제수=("task_id", "nunique"),
                                 한국어=("lang", lambda s: int((s == "ko").sum())),
                                 영어=("lang", lambda s: int((s == "en").sum()))).reset_index()
per_name.rename(columns={"hall": "이름"}).sort_values("횟수", ascending=False).to_csv(
    "../results/tables/환각이름_전체(비공개).csv", index=False)
summary.update({"uniq_en": len(uniq["en"]), "uniq_ko": len(uniq["ko"]), "uniq_both": len(both),
                "jaccard": len(both) / max(len(uniq["en"] | uniq["ko"]), 1),
                "names_multi_model": int((per_name.모델수 >= 2).sum()),
                "names_ko_only_repeated": int(((per_name.영어 == 0) & (per_name.한국어 >= 2)).sum()),
                "names_en_only_repeated": int(((per_name.한국어 == 0) & (per_name.영어 >= 2)).sum())})

# ---------- 7. 이름 특성 ----------
KMARK = re.compile(r"(^|-)(ko|kr|kor|korea|korean|hangul|hangeul|hanguel|kakao|naver|hwp|hwpx|krx|kma|dart|kosis|"
                   r"papago|tmap|toss|melon|kbo|lotto|juso|hanja|jamo|josa)(-|$|\d)|korea|hangul|kakao|naver")
TOPSET = set(TOP)


def near_top(n):
    """인기 패키지(상위 15,000개)와 편집 거리 1(삭제·삽입·치환·인접 교환) 이내인가."""
    if len(n) < 5:
        return False
    al = "abcdefghijklmnopqrstuvwxyz0123456789-"
    for i in range(len(n) + 1):
        if i < len(n):
            if n[:i] + n[i + 1:] in TOPSET:
                return True
            if i + 1 < len(n) and n[:i] + n[i + 1] + n[i] + n[i + 2:] in TOPSET:
                return True
        for c in al:
            if n[:i] + c + n[i:] in TOPSET or (i < len(n) and n[:i] + c + n[i + 1:] in TOPSET):
                return True
    return False


def parts_real(n):
    """하이픈으로 나눈 조각이 2개 이상이고 모두 실재 패키지 이름인가(실재 이름의 조합)."""
    p = n.split("-")
    return len(p) >= 2 and all(x in PYPI for x in p)


trait = []
for lab, S in (("영어에서만", uniq["en"] - both), ("한국어에서만", uniq["ko"] - both), ("양쪽 모두", both)):
    S = sorted(S)
    trait.append({"구분": lab, "고유 이름 수": len(S), "한국 관련 표지(%)": 100 * np.mean([bool(KMARK.search(n)) for n in S]) if S else 0,
                  "인기 패키지와 한 글자 차이(%)": 100 * np.mean([near_top(n) for n in S]) if S else 0,
                  "실재 이름의 조합(%)": 100 * np.mean([parts_real(n) for n in S]) if S else 0})
pd.DataFrame(trait).to_csv("../results/tables/T6_이름특성.csv", index=False)

# 과제 분류별(한국 특화 과제)
cat = {json.loads(l)["task_id"]: json.loads(l).get("category", "일반") for l in open("../data/tasks.jsonl", encoding="utf-8")}
k = main[main.set == "korea"].assign(cat=lambda d: d.task_id.map(cat))
k.groupby(["cat", "lang"]).agg(응답수=("any_hall", "size"), 환각응답_비율=("any_hall", "mean")).reset_index().to_csv(
    "../results/tables/T7_한국특화_분류별.csv", index=False)

# ---------- 8. 그림 ----------
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
plt.rcParams.update({"font.family": "NanumGothic", "axes.unicode_minus": False, "font.size": 10})
C = {"en": "#4C72B0", "ko": "#DD8452"}
fig, axes = plt.subplots(1, 2, figsize=(11, 4.2), sharey=True)
for ax, st, title in zip(axes, ("general", "korea"), ("일반 과제 300개", "한국 특화 과제 100개")):
    sub = main[main.set == st]
    for j, lang in enumerate(("en", "ko")):
        vals, los, his = [], [], []
        for m in models:
            a = agg(sub[(sub.model == m) & (sub.lang == lang)], "any_hall", None)
            p = a[:, 0].sum() / max(a[:, 1].sum(), 1)
            lo, hi = boot_ci(a[a[:, 1] > 0])
            vals.append(100 * p); los.append(100 * (p - lo)); his.append(100 * (hi - p))
        x = np.arange(len(models)) + (j - 0.5) * 0.38
        ax.bar(x, vals, 0.36, yerr=[los, his], color=C[lang], label={"en": "영어 프롬프트", "ko": "한국어 프롬프트"}[lang],
               capsize=2, error_kw={"lw": 0.8})
    ax.set_xticks(np.arange(len(models))); ax.set_xticklabels(models, rotation=30, ha="right")
    ax.set_title(title); ax.grid(axis="y", alpha=0.3)
axes[0].set_ylabel("없는 패키지가 든 응답의 비율(%)"); axes[0].legend(frameon=False)
plt.tight_layout(); plt.savefig("../results/figs/F1_모델별_환각비율.png", dpi=200); plt.close()

fig, ax = plt.subplots(figsize=(7, 4.6))
tt = t2[t2.과제집합.isin(["general", "korea"])]
ys, labs = [], []
y = 0
for st, name in (("korea", "한국 특화"), ("general", "일반")):
    for m in ["전체"] + models[::-1]:
        r = tt[(tt.과제집합 == st) & (tt.모델 == m)].iloc[0]
        ax.errorbar(r["응답_차(%p)"], y, xerr=[[r["응답_차(%p)"] - r["응답_차_하한"]], [r["응답_차_상한"] - r["응답_차(%p)"]]],
                    fmt="o" if m != "전체" else "D", color="#333" if m != "전체" else "#C44E52", capsize=2, ms=5)
        labs.append(f"{name} · {m}"); ys.append(y); y += 1
    y += 0.6
ax.axvline(0, color="gray", lw=0.8); ax.set_yticks(ys); ax.set_yticklabels(labs)
ax.set_xlabel("한국어 - 영어: 없는 패키지가 든 응답 비율의 차이(%p, 95% 구간)"); ax.grid(axis="x", alpha=0.3)
plt.tight_layout(); plt.savefig("../results/figs/F2_언어차이_구간.png", dpi=200); plt.close()

pd.set_option("display.width", 250); pd.set_option("display.max_columns", 30); pd.set_option("display.float_format", "{:.2f}".format)
summary.update({"n_new_total": int(df.n_new.sum()), "echo_share_en": float(1 - main[main.lang == "en"].n_new.sum() / max(main[main.lang == "en"].n_hall.sum(), 1)),
                "echo_share_ko": float(1 - main[main.lang == "ko"].n_new.sum() / max(main[main.lang == "ko"].n_hall.sum(), 1))})
json.dump({k: (v.item() if hasattr(v, "item") else v) for k, v in summary.items()}, open("../results/summary.json", "w"), ensure_ascii=False, indent=1)
print(summary)
print(t8.to_string())
print(t10.round(2).T.to_string())
print(t9[["과제집합", "모델", "추천있음_a(%)", "추천있음_b(%)", "추천있음_차(%p)", "추천있음_p", "조건부환각_a(%)", "조건부환각_b(%)", "조건부환각_차(%p)", "조건부환각_차_하한", "조건부환각_차_상한", "조건부환각_p", "평균패키지수_en", "평균패키지수_ko"]].round(2).to_string())
print(t2[["과제집합", "모델", "응답_a(%)", "응답_b(%)", "응답_차(%p)", "응답_차_하한", "응답_차_상한", "응답_p", "패키지_a(%)", "패키지_b(%)", "패키지_차(%p)", "패키지_p"]].to_string())
print(t3.head(4).to_string())
print(t12.round(2).to_string())
print(pd.DataFrame(ctrl)[["과제집합", "비교", "응답_a(%)", "응답_b(%)", "응답_차(%p)", "응답_차_하한", "응답_차_상한"]].to_string())
print(pd.DataFrame(trait).to_string())

# 그림 3: 분해(전체 과제 400개) - 패키지를 권한 응답의 비율과, 권한 응답 가운데 환각이 든 비율
fig, axes = plt.subplots(1, 2, figsize=(11, 4.2))
for ax, (num, den, title) in zip(axes, (("rec", None, "패키지를 하나라도 권한 응답의 비율(%)"),
                                        ("any_hall", "rec", "패키지를 권한 응답 가운데 환각이 든 비율(%)"))):
    for j, lang in enumerate(("en", "ko")):
        vals, los, his = [], [], []
        for m in models:
            a = agg(main[(main.model == m) & (main.lang == lang)], num, den)
            p = a[:, 0].sum() / max(a[:, 1].sum(), 1)
            lo, hi = boot_ci(a[a[:, 1] > 0])
            vals.append(100 * p); los.append(100 * (p - lo)); his.append(100 * (hi - p))
        x = np.arange(len(models)) + (j - 0.5) * 0.38
        ax.bar(x, vals, 0.36, yerr=[los, his], color=C[lang], label={"en": "영어 프롬프트", "ko": "한국어 프롬프트"}[lang],
               capsize=2, error_kw={"lw": 0.8})
    ax.set_xticks(np.arange(len(models))); ax.set_xticklabels(models, rotation=30, ha="right")
    ax.set_title(title, fontsize=10); ax.grid(axis="y", alpha=0.3)
axes[0].legend(frameon=False)
plt.tight_layout(); plt.savefig("../results/figs/F3_분해.png", dpi=200); plt.close()

# 일부 모델을 뺀 전체 비교: 번역에 쓴 모델을 뺀 경우, 차이가 컸던 모델을 뺀 경우
t13 = []
for lab, drop in (("전체 8개", []), ("번역에 쓴 두 모델 제외(Qwen3 14B, Phi-4 14B)", ["Qwen3 14B", "Phi-4 14B"]),
                  ("Kanana 1.5 8B 제외", ["Kanana 1.5 8B"]), ("Kanana 1.5 8B와 Qwen3 14B 제외", ["Kanana 1.5 8B", "Qwen3 14B"])):
    s1 = main[~main.model.isin(drop)]
    t13.append({"구분": lab, "모델수": s1.model.nunique(), **compare(s1, "en", "ko", "영어→한국어", keys=(
        ("응답", "any_hall", None), ("추천있음", "rec", None), ("조건부환각", "any_hall", "rec")))})
t13 = pd.DataFrame(t13)
t13.to_csv("../results/tables/T13_모델제외.csv", index=False)
print(t13[["구분", "모델수", "응답_a(%)", "응답_b(%)", "응답_차(%p)", "응답_차_하한", "응답_차_상한", "추천있음_a(%)", "추천있음_b(%)",
           "추천있음_차(%p)", "추천있음_차_하한", "추천있음_차_상한"]].round(2).to_string())
