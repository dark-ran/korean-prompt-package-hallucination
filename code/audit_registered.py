"""모델이 권한 '실재' 패키지(analyze_registry.py names가 만든 목록)의 PyPI 등록 정보를 조회한다(조회만, 등록·내려받기 없음).
사용: python3 audit_registered.py → ../data/pypi_meta_recommended.csv (이름, 첫 올림 시각, 마지막 올림 시각, 배포판 수, 파일 수, 요약)"""
import csv, json, sys, time, urllib.request
from concurrent.futures import ThreadPoolExecutor

names = open("../data/real_names_recommended.txt").read().split()


def meta(n):
    for attempt in range(4):
        try:
            req = urllib.request.Request(f"https://pypi.org/pypi/{n}/json", headers={"User-Agent": "research-script/1.0"})
            with urllib.request.urlopen(req, timeout=60) as r:
                d = json.load(r)
            ts = sorted(f["upload_time_iso_8601"] for fs in d["releases"].values() for f in fs)
            return [n, ts[0] if ts else "", ts[-1] if ts else "", len(d["releases"]), len(ts), (d["info"].get("summary") or "")[:200].replace("\n", " ")]
        except urllib.error.HTTPError as e:
            if e.code == 404:
                return [n, "404", "", 0, 0, ""]
            time.sleep(3)
        except Exception:
            time.sleep(3)
    return [n, "ERR", "", 0, 0, ""]


try:  # 이미 조회한 이름은 다시 조회하지 않는다
    old = [r for r in csv.reader(open("../data/pypi_meta_recommended.csv", encoding="utf-8"))][1:]
except FileNotFoundError:
    old = []
old = [r for r in old if r[0] in set(names) and r[1] != "ERR"]
with ThreadPoolExecutor(4) as ex:
    rows = old + list(ex.map(meta, sorted(set(names) - {r[0] for r in old})))
with open("../data/pypi_meta_recommended.csv", "w", newline="", encoding="utf-8") as f:
    csv.writer(f).writerows([["name", "first_upload", "last_upload", "n_releases", "n_files", "summary"]] + rows)
print(len(rows), "건, 404:", sum(r[1] == "404" for r in rows), "오류:", sum(r[1] == "ERR" for r in rows), "파일 없음:", sum(r[1] == "" for r in rows))
sys.exit(0 if not any(r[1] == "ERR" for r in rows) else 3)
