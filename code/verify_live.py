"""환각으로 판정한 고유 이름을 PyPI 실시간 조회(JSON API)로 다시 확인한다. 404면 없음, 200이면 스냅샷 뒤 등록됐거나 판정 오류.
사용: python3 verify_live.py  → results/tables/실시간재확인.csv"""
import csv, time, urllib.request, urllib.error
from concurrent.futures import ThreadPoolExecutor

names = [r["이름"] for r in csv.DictReader(open("../results/tables/환각이름_전체(비공개).csv", encoding="utf-8"))]


def check(n):
    for _ in range(3):
        try:
            req = urllib.request.Request(f"https://pypi.org/pypi/{n}/json", method="HEAD",
                                         headers={"User-Agent": "research-script/1.0"})
            with urllib.request.urlopen(req, timeout=20) as r:
                return n, r.status
        except urllib.error.HTTPError as e:
            if e.code == 404:
                return n, 404
            time.sleep(2)
        except Exception:
            time.sleep(2)
    return n, -1


with ThreadPoolExecutor(6) as ex:
    res = list(ex.map(check, names))
with open("../results/tables/실시간재확인.csv", "w", newline="", encoding="utf-8") as f:
    w = csv.writer(f); w.writerow(["이름", "상태"]); w.writerows(res)
c = {}
for _, s in res:
    c[s] = c.get(s, 0) + 1
print("고유 이름", len(res), "상태별", c, "| 200(존재):", [n for n, s in res if s == 200][:30])
