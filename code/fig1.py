"""그림 1(실험 절차)을 그린다. 출력: ../results/figs/F0_절차.png"""
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
from matplotlib.patches import FancyBboxPatch

plt.rcParams.update({"font.family": "NanumGothic", "axes.unicode_minus": False})
INK, LINE, FILL, ACC = "#1f2933", "#52606d", "#f3f5f7", "#dbe7f3"

fig, ax = plt.subplots(figsize=(9.2, 5.6))
ax.set_xlim(-1.5, 101.5); ax.set_ylim(-2, 62); ax.axis("off")


def box(x, y, w, h, text, fill=FILL, size=8.6, bold=False):
    ax.add_patch(FancyBboxPatch((x, y), w, h, boxstyle="round,pad=0.25,rounding_size=1.0",
                                fc=fill, ec=LINE, lw=0.9))
    ax.text(x + w / 2, y + h / 2, text, ha="center", va="center", fontsize=size, color=INK,
            fontweight="bold" if bold else "normal", linespacing=1.45)


def arrow(x1, y1, x2, y2, label=None):
    ax.annotate("", xy=(x2, y2), xytext=(x1, y1),
                arrowprops=dict(arrowstyle="-|>", color=LINE, lw=1.0, shrinkA=0, shrinkB=0))
    if label:
        ax.text((x1 + x2) / 2, (y1 + y2) / 2 + 1.3, label, ha="center", va="bottom", fontsize=7.6, color=LINE)


# 1단: 과제와 번역
ax.text(0, 60, "① 과제 400개와 번역", fontsize=9, color=INK, fontweight="bold")
for y, src, mid, back in [(49, "일반 과제 300개\n영어 원문(선행연구)", "한국어 번역문", "역번역 영어(통제)"),
                          (37, "한국 특화 과제 100개\n한국어 원문(직접 작성)", "영어 번역문", "역번역 한국어(통제)")]:
    box(0, y, 25, 8, src, ACC)
    box(37, y, 20, 8, mid)
    box(69, y, 31, 8, back)
    arrow(25.6, y + 4, 36.4, y + 4, "주 번역")
    arrow(57.6, y + 4, 68.4, y + 4, "역번역")
ax.text(100, 33.6, "＋ 원문을 다른 번역기로 옮긴 대체 번역문(통제)", ha="right", va="center", fontsize=8.8, color=LINE)

# 2단: 생성
ax.text(0, 31.5, "② 응답 생성", fontsize=9, color=INK, fontweight="bold")
box(0, 20, 57, 9, "공개 언어 모델 8개 × (영어·한국어 각 3회 ＋ 통제 조건 각 1회)\n주 실험 응답 25,560건", ACC, bold=True)
box(63, 20, 37, 9, "보충 실험(8개 모델, 44,800건)\n지시문·과제 문장 언어 엇갈림,\n지시문 문구 변형, 자유 질문, 주의 문장", size=7.8)
arrow(28, 36.4, 28, 29.6)

# 3단: 판정
ax.text(0, 14.5, "③ 판정", fontsize=9, color=INK, fontweight="bold")
box(0, 3, 27, 9, "설치 명령에서\n패키지 이름 추출")
box(36, 3, 28, 9, "PyPI 전체 목록\n974,969개와 대조")
box(73, 3, 27, 9, "목록에 없으면 환각\n(표준 라이브러리 제외)", ACC)
arrow(27.6, 7.5, 35.4, 7.5); arrow(64.6, 7.5, 72.4, 7.5)
arrow(13.5, 19.4, 13.5, 12.6)
ax.text(100, 0.4, "＋ 목록에 있는 이름은 PyPI 등록 기록 조회(첫 올림 시각) → 설치 전 점검 도구 평가", ha="right", va="center", fontsize=8.8, color=LINE)

fig.savefig("../results/figs/F0_절차.png", dpi=220, bbox_inches="tight", facecolor="white")
print("저장")
