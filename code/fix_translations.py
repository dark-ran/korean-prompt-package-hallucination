"""번역 후처리: 지시문 머리말 제거, 자동 점검 오탐(예시로 든 한글이 영어 번역에 남은 경우) 해제, 진짜 실패만 bad로 남김."""
import json, re
FOREIGN = re.compile(r"[Ѐ-ӿ؀-ۿ぀-ヿ]")
PREFIX = re.compile(r"^Translate the Korean (programming )?request into natural English:\s*", re.I)
ECHO = re.compile(r"<<<|>>>|Do not carry out|^Translate the request", re.I)
rows = [json.loads(l) for l in open("../data/prompts.jsonl", encoding="utf-8")]
for r in rows:
    bad = []
    for k in [k for k in r if k in ("en", "ko", "en_bt", "ko_bt", "en_alt", "ko_alt") and k != r["origin"]]:
        t = PREFIX.sub("", r[k]).strip()
        if len(t) > 1 and t[0] == t[-1] == '"':
            t = t[1:-1]
        r[k] = t
        if ECHO.search(t) or FOREIGN.search(t) or (k[:2] == "ko" and not re.search("[가-힣]", t)):
            bad.append(k)
    r["bad"] = bad
with open("../data/prompts.jsonl", "w", encoding="utf-8") as f:
    for r in rows:
        f.write(json.dumps(r, ensure_ascii=False) + "\n")
print("남은 실패:", [(r["task_id"], r["bad"]) for r in rows if r["bad"]])
