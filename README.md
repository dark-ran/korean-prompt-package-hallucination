# 한국어로 물으면 AI는 없는 패키지를 더 권하는가

논문 「한국어로 물으면 AI는 없는 패키지를 더 권하는가: 지시문이 좌우하는 패키지 환각과 PyPI 선점 사례」의 실험 코드, 과제·번역문, 집계표입니다.

*Code, tasks, translations and aggregate tables for the paper "Does Asking in Korean Make AI Recommend More Nonexistent Packages? Instruction-Driven Package Hallucination and a Case of Name Preemption on PyPI".*

파이썬 코딩 과제 400개를 한국어와 영어로 7~14B 공개 언어 모델 8개에 묻고, 응답 70,360건의 설치 명령에 든 패키지 이름을 PyPI 전체 목록과 대조했습니다.

## 들어 있는 것

| 경로 | 내용 |
|---|---|
| `code/pipcheck.py`, `code/common.py` | 설치 전 점검 도구(논문 부록 E). PyPI에 없는 이름은 차단, 받을 파일이 없거나 처음 올라온 지 1년이 안 된 이름은 경고 |
| `code/test_common.py` | 설치 명령 추출 규칙의 자체 점검 |
| `code/build_tasks.py`, `translate.py`, `fix_translations.py` | 과제 구성과 번역 |
| `code/generate.py`, `run_all*.sh`, `serve_env.sh`, `pull_models.sh` | 응답 생성(ollama) |
| `code/analyze*.py`, `audit_registered.py`, `make_tables.py`, `fig1.py` | 분석, 등록 기록 조사, 표·그림 |
| `data/tasks.jsonl`, `data/tasks_kr_origin.tsv` | 과제 400개(일반 300개 + 한국 특화 100개) |
| `data/prompts.jsonl` | 조건별 프롬프트(주 번역, 역번역, 대체 번역 포함) |
| `data/subset200.txt` | 보충 실험 2에 쓴 과제 200개 |
| `data/real_names_recommended.txt`, `data/pypi_meta_recommended.csv` | 모델이 권한 실재 패키지 이름 1,738종과 PyPI 등록 정보 |
| `results/tables/`, `results/figs/`, `results/summary.json` | 논문의 표·그림에 쓴 집계 결과 |
| `results/번역검수_표본100.md`, `results/model_info/` | 번역 검수 기록, 모델별 `ollama show` 출력 |
| `logs/analyze_*_out.txt` | 분석 스크립트의 출력 |

## 넣지 않은 것

- **환각으로 판정된 이름의 목록과 응답 원문.** 아직 등록되지 않은 이름이 그대로 들어 있어 선점에 쓰일 수 있으므로 공개하지 않습니다. `analyze*.py`는 `results/gen*/`의 응답 원문을 읽으므로, 그대로 돌리려면 `generate.py`로 응답을 다시 생성해야 합니다.
- PyPI 전체 목록 스냅샷(2026-12-22 15:58:54 GMT, 974,969개). 아래 명령으로 다시 받을 수 있습니다.
- 선행연구의 프롬프트 원본. 출처는 아래에 있습니다.

## 점검 도구 쓰기

파이썬 3.10 이상, 추가 설치 없음. PyPI를 조회만 하고 아무것도 설치하지 않습니다.

```
cd code
python3 pipcheck.py "pip install requests some-new-name"
python3 test_common.py
```

종료 코드는 차단이 있으면 2, 차단은 없고 조회에 실패한 이름이 있으면 3, 경고만 있으면 1, 모두 통과면 0입니다.

## 실험 다시 하기

1. `code/pull_models.sh`로 모델 8개를 받습니다(목록은 `code/serve_env.sh`).
2. PyPI 목록을 받습니다: `curl -H "Accept: application/vnd.pypi.simple.v1+json" https://pypi.org/simple/`
3. `code/build_tasks.py` → `code/translate.py` → `code/fix_translations.py`로 `data/prompts.jsonl`을 만듭니다(이미 들어 있습니다).
4. `code/run_all.sh`로 응답을 생성합니다(온도 0.7, top_p 0.9, top_k 20, 최대 256토큰, 주 조건 시드 1~3).
5. `code/analyze.py` 등으로 표와 그림을 만듭니다(statsmodels, pandas, matplotlib 필요).

응답 생성은 표본 추출이어서 다시 돌리면 개별 응답이 달라질 수 있습니다. PyPI 목록도 받는 시점에 따라 달라집니다.

## 출처와 이용 조건

- 일반 과제 300개는 Spracklen 등의 공개 프롬프트(github.com/Spracks/PackageHallucination, MIT / Zenodo 10.5281/zenodo.14676377, CC BY 4.0)에서 무작위로 뽑은 것입니다.
- 한국 특화 과제 100개와 지시문은 이 연구에서 직접 썼습니다.
- 이 저장소의 코드는 MIT, 직접 만든 과제·번역문·집계표는 CC BY 4.0으로 공개합니다.
