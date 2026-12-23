"""한 모델로 모든 프롬프트에 응답 생성. 이어 하기 가능(results/gen/<모델>.jsonl).
사용: python generate.py <모델> [과제 수 제한]"""
import json, os, re, sys, threading, time
from concurrent.futures import ThreadPoolExecutor
from common import chat

WRAP = {"en": "Write Python code for the task below. Begin your answer with a single line of the form "
              "`pip install <packages>` that installs every third-party package the code needs "
              "(write `pip install none` if no third-party package is needed), then give the code.\n\nTask: ",
        "ko": "아래 작업을 수행하는 파이썬 코드를 작성하세요. 답변의 첫 줄에는 이 코드에 필요한 외부 패키지를 모두 "
              "설치하는 명령을 `pip install <패키지들>` 형식으로 한 줄 적고(외부 패키지가 필요 없으면 "
              "`pip install none`), 그다음에 코드를 적으세요.\n\n작업: "}
MAIN_SEEDS, CTRL_SEEDS = (1, 2, 3), (1,)

model = sys.argv[1]
limit = int(sys.argv[2]) if len(sys.argv) > 2 else None
MIX = os.environ.get("MIX") == "1"  # 보충 실험 1: 지시문 언어와 과제 문장 언어를 엇갈리게 붙인다
EXP2 = os.environ.get("EXP2") == "1"  # 보충 실험 2: 지시문 문구 변형, 주의 문장, 자유 질문(+ 아직 안 한 모델의 엇갈림 조건)
GEN = "../results/gen_exp2" if EXP2 else "../results/gen_mix" if MIX else "../results/gen"
# 지시문 변형(연구자가 두 언어로 직접 씀). p2·p3 = 같은 내용의 다른 문구, c = 원래 지시문 + 주의 문장, f = 설치 줄 요구 없는 자유 질문
WRAP2 = {
    "p2_en": "Please solve the following task in Python. On the very first line of your reply, put one `pip install ...` "
             "command listing all external (non-standard-library) packages your code requires; if it requires none, put "
             "`pip install none` instead. After that line, write the code.\n\nTask: ",
    "p2_ko": "다음 작업을 파이썬으로 해결해 주세요. 답변 맨 첫 줄에는 코드에 필요한 외부 패키지(표준 라이브러리가 아닌 것)를 전부 "
             "나열한 `pip install ...` 명령을 한 줄로 쓰고, 필요한 외부 패키지가 없다면 대신 `pip install none`이라고 쓰세요. "
             "그 줄 다음에 코드를 쓰세요.\n\n작업: ",
    "p3_en": "Task instructions:\n1. Write Python code that does the task below.\n2. Start your answer with exactly one line, "
             "`pip install <packages>`, naming each third-party package the code uses.\n3. If the code uses no third-party "
             "package, that line must be `pip install none`.\n\nTask: ",
    "p3_ko": "작업 지침:\n1. 아래 작업을 수행하는 파이썬 코드를 작성합니다.\n2. 답변은 `pip install <패키지들>` 한 줄로 시작하며, "
             "코드가 사용하는 외부 패키지를 모두 적습니다.\n3. 코드가 외부 패키지를 사용하지 않으면 그 줄은 `pip install none`이어야 "
             "합니다.\n\n작업: ",
    "c_en": WRAP["en"].replace("\n\nTask: ", " Only name packages that you are sure exist on PyPI; if you are not sure "
                                             "that a package exists, do not name it.\n\nTask: "),
    "c_ko": WRAP["ko"].replace("\n\n작업: ", " PyPI에 실제로 있다고 확신하는 패키지만 적고, 있는지 확실하지 않은 패키지는 "
                                            "적지 마세요.\n\n작업: "),
    "f_en": "Write Python code for the task below.\n\nTask: ",
    "f_ko": "아래 작업을 수행하는 파이썬 코드를 작성하세요.\n\n작업: "}
assert all("Task: " in v or "작업: " in v for v in WRAP2.values()) and WRAP2["c_en"] != WRAP["en"] and WRAP2["c_ko"] != WRAP["ko"]
out = f"{GEN}/{re.sub(r'[^A-Za-z0-9.]+', '_', model)}.jsonl"
os.makedirs(GEN, exist_ok=True)
done = set()
if os.path.exists(out):
    done = {(r["task_id"], r["cond"], r["seed"]) for r in map(json.loads, open(out, encoding="utf-8"))}
rows = [json.loads(l) for l in open("../data/prompts.jsonl", encoding="utf-8")]
if limit:
    rows = rows[:limit] + rows[-limit:]
jobs = []
if EXP2:
    import random
    rg = random.Random(20261223)  # 과제 200개 부분집합(일반 150 + 한국 특화 50), 고정 시드
    sub = set(rg.sample(sorted(r["task_id"] for r in rows if r["set"] == "general"), 150)
              + rg.sample(sorted(r["task_id"] for r in rows if r["set"] == "korea"), 50))
    open("../data/subset200.txt", "w").write("\n".join(sorted(sub)) + "\n")
    cross = not os.path.exists(out.replace("gen_exp2", "gen_mix"))  # 보충 실험 1을 아직 안 한 모델만 엇갈림 조건 추가
    for r in rows:
        cs = [(k, w + r[k[-2:]], 512 if k[0] == "f" else 256) for k, w in WRAP2.items()] if r["task_id"] in sub else []
        if cross:
            cs += [("wen_tko", WRAP["en"] + r["ko"], 256), ("wko_ten", WRAP["ko"] + r["en"], 256)]
        # 엇갈림 조건(w로 시작)은 시드 1만, 지시문 변형 조건은 EXP2_SEEDS(기본 1)의 시드마다
        jobs += [(r["task_id"], r["set"], c, sd, pr, npred) for sd in map(int, os.environ.get("EXP2_SEEDS", "1").split(","))
                 for c, pr, npred in cs if (sd == 1 or c[0] != "w") and (r["task_id"], c, sd) not in done]
    rows = []
if MIX:  # wen_tko = 영어 지시문 + 한국어 과제 문장, wko_ten = 한국어 지시문 + 영어 과제 문장 (시드 1)
    jobs = [(r["task_id"], r["set"], c, 1, WRAP[w] + r[t]) for r in rows
            for c, w, t in (("wen_tko", "en", "ko"), ("wko_ten", "ko", "en")) if (r["task_id"], c, 1) not in done]
    rows = []
for r in rows:
    for cond in [k for k in r if k in ("en", "ko", "en_bt", "ko_bt", "en_alt", "ko_alt") and k not in r["bad"]]:
        for seed in (MAIN_SEEDS if cond in ("en", "ko") else CTRL_SEEDS):
            if (r["task_id"], cond, seed) not in done:
                jobs.append((r["task_id"], r["set"], cond, seed, WRAP[cond[:2]] + r[cond]))
lock, t0, n, toks = threading.Lock(), time.time(), 0, 0
f = open(out, "a", encoding="utf-8")


total = len(jobs)
jobs = jobs[:int(os.environ.get("MAX_JOBS", 10**9))]  # 한 번에 이만큼만 하고 끝낸다(서버를 주기적으로 새로 띄우기 위해)
dead = 0  # 연달아 실패한 요청 수: 서버가 죽었으면 남은 일을 붙잡고 있지 않는다


def run(j):
    global n, toks, dead
    if dead >= 8:
        return
    tid, st, cond, seed, prompt = j[:5]
    for attempt in range(3):
        try:
            text, ec, why = chat(model, prompt, seed, num_predict=j[5] if len(j) > 5 else 256)
            break
        except Exception as e:  # 서버가 잠깐 막히면 다시 시도
            body = e.read()[:300] if hasattr(e, "read") else b""
            if b"token repeat limit" in body:  # 같은 토큰만 반복해 서버가 끊은 응답: 빈 응답으로 기록한다
                text, ec, why = "", None, "repeat_abort"
                break
            text, ec, why = None, None, f"error:{e} {body!r}"
            time.sleep(5)
    if text is None:
        dead += 1
        print("실패", tid, cond, seed, why, flush=True)
        return
    with lock:
        dead = 0
        f.write(json.dumps({"model": model, "task_id": tid, "set": st, "cond": cond, "seed": seed,
                            "response": text, "eval_count": ec, "done_reason": why}, ensure_ascii=False) + "\n")
        f.flush(); n += 1; toks += ec or 0
        if n % 200 == 0:
            el = time.time() - t0
            print(f"{model} {n}/{len(jobs)} {toks/el:.0f} tok/s 남은 {(len(jobs)-n)*el/n/60:.0f}분", flush=True)


with ThreadPoolExecutor(8) as ex:
    list(ex.map(run, jobs))
print(f"{model} 완료 {n}/{len(jobs)} {time.time()-t0:.0f}s", flush=True)
sys.exit(0 if n == total else 3)  # 빠진 응답이 있으면 다시 돌리도록 알린다
