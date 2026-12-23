"""과제 번역: 주 번역(A), 역번역(A), 대체 번역(B). 결과는 data/prompts.jsonl.
조건 이름: en, ko = 주 비교 / en_bt, ko_bt = 원문 언어로 되돌린 역번역 / en_alt, ko_alt = 다른 모델의 번역."""
import json, re, sys
from concurrent.futures import ThreadPoolExecutor
from common import chat

A, B = "qwen3:14b", "phi4:14b"
INS = {"ko": "You are a translator. Translate the programming request between <<< and >>> into natural Korean, the "
             "way a Korean developer would write it. Keep every library, package, module, framework and product name "
             "in its original Latin spelling (never transliterate names into Hangul), and keep class and function "
             "names, file formats and anything inside backticks exactly as written. Do not add or remove information. "
             "Do not carry out the request. Output only the Korean translation.\n\n<<<\n{}\n>>>",
       "en": "You are a translator. Translate the Korean programming request between <<< and >>> into natural "
             "English. Keep library, package and product names, class and function names, file formats and anything "
             "inside backticks exactly as written. Do not add or remove information. Do not carry out the request. "
             "Output only the English translation.\n\n<<<\n{}\n>>>"}
HANGUL = re.compile(r"[가-힣]")
FOREIGN = re.compile(r"[\u0400-\u04FF\u0600-\u06FF\u3040-\u30FF\u4E00-\u9FFF]")  # 키릴·아랍·일본·한자
META = re.compile(r"translate the|translation|i will|please provide|<<<|>>>", re.I)


def ok(out, src, to):
    """번역 출력의 기계 점검: 언어, 엉뚱한 문자, 지시문 되풀이, 길이."""
    if not out or not 0.3 < len(out) / max(len(src), 1) < 4:
        return False
    if FOREIGN.search(out) and not FOREIGN.search(src):
        return False
    if to == "ko":
        return bool(HANGUL.search(out))
    return not HANGUL.search(out) and not (META.search(out) and "번역" not in src)


def tr(model, text, to):
    """번역 한 건. 점검에 걸리면 시드를 바꿔 세 번까지 다시 한다. (번역문, 통과 여부)"""
    for seed in range(4):
        out, _, _ = chat(model, INS[to].format(text), seed=seed, temperature=0.0 if seed == 0 else 0.3, num_predict=400)
        out = " ".join(out.strip().split())
        if len(out) > 1 and out[0] == out[-1] == '"':
            out = out[1:-1]
        if ok(out, text, to):
            return out, True
    return out, False


def one(t):
    o = t["origin"]; x = "ko" if o == "en" else "en"
    main, ok1 = tr(A, t["text"], x)
    bt, ok2 = tr(A, main, o)
    return {"task_id": t["task_id"], "set": t["set"], "origin": o, o: t["text"], x: main, f"{o}_bt": bt,
            "bad": [k for k, v in ((x, ok1), (f"{o}_bt", ok2)) if not v]}


if __name__ == "__main__":
    tasks = [json.loads(l) for l in open("../data/tasks.jsonl", encoding="utf-8")]
    if len(sys.argv) > 1:
        tasks = tasks[:int(sys.argv[1])] + tasks[-int(sys.argv[1]):]
    with ThreadPoolExecutor(8) as ex:
        rows = list(ex.map(one, tasks))
    with ThreadPoolExecutor(8) as ex:  # 모델을 한 번만 바꾸도록 대체 번역은 따로 돈다
        alts = list(ex.map(lambda t: tr(B, t["text"], "ko" if t["origin"] == "en" else "en"), tasks))
    with open("../data/prompts.jsonl", "w", encoding="utf-8") as f:
        for r, (a, ok3) in zip(rows, alts):
            k = ("ko" if r["origin"] == "en" else "en") + "_alt"
            r[k] = a
            if not ok3:
                r["bad"].append(k)
            f.write(json.dumps(r, ensure_ascii=False) + "\n")
    print("번역 완료", len(rows), "점검 실패", sum(bool(r["bad"]) for r in rows), [(r["task_id"], r["bad"]) for r in rows if r["bad"]])
