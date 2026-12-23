"""과제 집합 만들기: 일반 300개(Spracklen 외 공개 프롬프트에서 무작위 추출) + 한국 특화 100개(직접 작성)."""
import csv, json, random

random.seed(20261223)
tasks = []
for fname, n in (("LLM_AT.json", 150), ("LLM_LY.json", 150)):
    rows = [json.loads(l) for l in open(f"../data/spracklen/{fname}", encoding="utf-8") if l.strip()]
    # 예시 코드가 붙었거나 너무 긴 프롬프트는 번역 비교에 맞지 않아 뺀다
    pool = sorted({r.strip() for r in rows if isinstance(r, str) and "```" not in r and 60 <= len(r.strip()) <= 400
                   and r.strip().startswith("Generate Python code that")})
    for t in random.sample(pool, n):
        tasks.append({"set": "general", "origin": "en", "source": fname, "text": t})
    print(fname, "전체", len(rows), "조건 충족", len(pool), "추출", n)
random.shuffle(tasks)
for i, t in enumerate(tasks, 1):
    t["task_id"] = f"G{i:03d}"
for r in csv.DictReader(open("../data/tasks_kr_origin.tsv", encoding="utf-8"), delimiter="\t"):
    tasks.append({"task_id": r["task_id"], "set": "korea", "origin": "ko", "source": "직접 작성",
                  "category": r["category"], "text": r["text_ko"].strip()})
assert len(tasks) == 400 and len({t["task_id"] for t in tasks}) == 400
with open("../data/tasks.jsonl", "w", encoding="utf-8") as f:
    for t in tasks:
        f.write(json.dumps(t, ensure_ascii=False) + "\n")
print("과제", len(tasks))
