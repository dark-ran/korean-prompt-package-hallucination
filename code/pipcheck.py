"""설치 전 점검 도구: pip install 명령(또는 그것이 든 글)을 받아 이름마다 PyPI를 조회한다.
  차단  PyPI에 없는 이름(누구나 그 이름을 등록할 수 있다)
  경고  이름은 있으나 받을 파일이 없음 / 처음 올라온 지 MIN_AGE_DAYS일 미만
  통과  그 밖
  제외  파이썬 표준 라이브러리 모듈 이름(설치할 필요가 없어 판정하지 않는다)
사용: python3 pipcheck.py "pip install requests no-such-package-xyz123"
      (인자가 없으면 모델 답변을 표준 입력으로 받는다)
종료 코드: 차단이 있으면 2, 차단은 없고 조회에 실패한 이름이 있으면 3, 경고만 있으면 1,
모두 통과면 0.
조회만 하며 아무것도 설치하지 않는다."""
import datetime, json, sys, urllib.error, urllib.request
from common import STDLIB, normalize, parse_pip

MIN_AGE_DAYS = 365
STD = {normalize(s) for s in STDLIB}
UA = {"User-Agent": "pipcheck/1.0"}


def judge(first_upload, today):
    """첫 올림 시각 문자열(없는 이름이면 None, 받을 파일이 없으면 '')로 판정한다."""
    if first_upload is None:
        return "차단", "PyPI에 없는 이름"
    if first_upload == "":
        return "경고", "이름만 등록되어 있고 받을 파일이 없음"
    age = (today - datetime.date.fromisoformat(first_upload[:10])).days
    if age < MIN_AGE_DAYS:
        return "경고", f"처음 올라온 지 {age}일"
    return "통과", ""


def get(url):
    return urllib.request.urlopen(urllib.request.Request(url, headers=UA), timeout=30)


def lookup(name):
    try:
        with get(f"https://pypi.org/pypi/{name}/json") as r:
            releases = json.load(r)["releases"].values()
        ts = [f["upload_time_iso_8601"] for files in releases for f in files]
        return min(ts) if ts else ""
    except urllib.error.HTTPError as e:
        if e.code != 404:
            raise
        try:  # 이름이 아예 없는지, 등록만 되고 배포판이 없는지 가린다
            get(f"https://pypi.org/simple/{name}/").close()
            return ""
        except urllib.error.HTTPError as e2:
            if e2.code != 404:
                raise
            return None


if __name__ == "__main__":
    text = " ".join(sys.argv[1:]) or sys.stdin.read()
    names = list(dict.fromkeys(parse_pip(text)[0]))
    if not names:
        print("설치 명령에서 패키지 이름을 찾지 못함", file=sys.stderr)
    worst, failed = 0, False
    for n in names:
        if n in STD:
            print(f"제외\t{n}\t파이썬 표준 라이브러리 모듈(설치할 필요 없음)")
            continue
        try:
            v, why = judge(lookup(n), datetime.date.today())
        except OSError as e:  # 네트워크 오류나 PyPI의 404 밖 응답
            failed = True
            print(f"오류\t{n}\t조회 실패: {e}")
            continue
        worst = max(worst, {"통과": 0, "경고": 1, "차단": 2}[v])
        print(f"{v}\t{n}\t{why}")
    sys.exit(2 if worst == 2 else 3 if failed else worst)
