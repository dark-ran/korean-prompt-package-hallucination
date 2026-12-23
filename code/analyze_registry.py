"""모델이 권한 실재 패키지의 PyPI 등록 기록 분석. 사용(순서대로):
  ~/.venvs/stats/bin/python analyze_registry.py names   # 모든 응답에서 실재 이름 목록 → ../data/real_names_recommended.txt
  python3 audit_registered.py                           # 아직 조회하지 않은 이름만 PyPI에서 조회(조회만)
  ~/.venvs/stats/bin/python analyze_registry.py         # ../results/tables/T18_공개후등록.csv 와 요약 출력
'공개 후 등록'은 남아 있는 배포판의 첫 올림 시각이 CUTOFF(여덟 모델이 모두 공개된 뒤) 이후인 이름이다."""
import collections, glob, json, sys
import pandas as pd
from common import STDLIB, normalize, parse_pip

CUTOFF = "2025-06-01"
PYPI = set(open("../data/pypi_names_20261223.txt").read().split())
STD = {normalize(s) for s in STDLIB}

rec = collections.defaultdict(lambda: {"all": 0, "main_en": 0, "main_ko": 0, "models": set(), "tasks": set(), "korea": 0})
n_resp = collections.Counter()
per_resp = []  # 주 조건 응답마다 권한 실재 이름
for d in ("gen", "gen_mix", "gen_exp2"):
    for f in sorted(glob.glob(f"../results/{d}/*.jsonl")):
        for l in open(f, encoding="utf-8"):
            r = json.loads(l)
            main = d == "gen" and r["cond"] in ("en", "ko")
            ns = [n for n in dict.fromkeys(parse_pip(r["response"])[0]) if n in PYPI and n not in STD]
            n_resp[d] += 1
            if main:
                per_resp.append((r["cond"], ns))
            for n in ns:
                x = rec[n]
                x["all"] += 1
                x["models"].add(r["model"])
                x["tasks"].add(r["task_id"])
                x["korea"] += r["task_id"].startswith("K")
                if main:
                    x["main_" + r["cond"]] += 1

if sys.argv[1:] == ["names"]:
    open("../data/real_names_recommended.txt", "w").write("\n".join(sorted(rec)) + "\n")
    print("응답", dict(n_resp), "실재 이름", len(rec), "종")
    sys.exit()

meta = pd.read_csv("../data/pypi_meta_recommended.csv", keep_default_na=False).set_index("name")
missing = set(rec) - set(meta.index)
assert not missing, f"조회하지 않은 이름 {len(missing)}종: audit_registered.py를 먼저 실행"
fu = meta.first_upload.to_dict()
nofile = {n for n in rec if fu[n] in ("", "404")}
late = {n for n in rec if fu[n] not in ("", "404") and fu[n][:10] >= CUTOFF}
print(f"응답 {dict(n_resp)} | 실재 이름 {len(rec)}종 | 받을 파일 없음 {len(nofile)}종(그중 JSON 404 {sum(fu[n] == '404' for n in nofile)}) | {CUTOFF} 이후 첫 올림 {len(late)}종")
t = pd.DataFrame([{"name": n, "first_upload": fu[n][:10], "모든 조건 추천 수": rec[n]["all"], "주 조건 영어": rec[n]["main_en"], "주 조건 한국어": rec[n]["main_ko"],
                   "모델 수": len(rec[n]["models"]), "과제 수": len(rec[n]["tasks"]), "한국 특화 과제에서": rec[n]["korea"], "summary": meta.summary[n]} for n in sorted(late)])
t.to_csv("../results/tables/T18_공개후등록.csv", index=False)
print(t.drop(columns="summary").to_string())
main_names = {n for n in rec if rec[n]["main_en"] + rec[n]["main_ko"]}
print(f"주 조건: 실재 이름 {len(main_names)}종, 파일 없음 {len(main_names & nofile)}종, 공개 후 등록 {len(main_names & late)}종")
for lang in ("en", "ko"):
    rs = [ns for c, ns in per_resp if c == lang]
    print(lang, f"응답 {len(rs)} | 파일 없는 이름이 든 응답 {100 * sum(any(n in nofile for n in ns) for ns in rs) / len(rs):.2f}% | 공개 후 등록 이름이 든 응답 {100 * sum(any(n in late for n in ns) for ns in rs) / len(rs):.2f}%")
print("파일 없는 이름(추천 많은 순):", ", ".join(f"{n}({rec[n]['all']})" for n in sorted(nofile, key=lambda n: -rec[n]["all"])[:25]))
