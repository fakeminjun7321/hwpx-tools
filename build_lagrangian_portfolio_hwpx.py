#!/usr/bin/env python3
"""Build a Korean HWPX portfolio on advanced Lagrangian mechanics."""

from __future__ import annotations

from pathlib import Path
import math
import sys

from hwpx import HwpxDocument

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from hwpx_equation_tool import replace_equation_placeholders, validate_hwpx_equations
from image_to_hwpx import add_image_paragraph


OUT_DIR = ROOT / "preview_runs" / "lagrangian_portfolio"
DRAFT = OUT_DIR / "lagrangian_mechanics_portfolio_draft.hwpx"
FINAL = OUT_DIR / "라그랑주_역학_심화_포트폴리오.hwpx"


def ensure_matplotlib():
    try:
        import matplotlib.pyplot as plt  # type: ignore
    except Exception as exc:  # pragma: no cover - environment dependent
        raise RuntimeError("matplotlib is required to draw portfolio figures.") from exc
    return plt


def make_figures() -> dict[str, Path]:
    plt = ensure_matplotlib()
    OUT_DIR.mkdir(parents=True, exist_ok=True)

    action_path = OUT_DIR / "fig_action_stationary.png"
    fig, ax = plt.subplots(figsize=(7.2, 3.8), dpi=180)
    t = [i / 100 for i in range(101)]
    q_star = [0.2 + 0.7 * x + 0.18 * math.sin(math.pi * x) for x in t]
    q_var_1 = [q + 0.08 * math.sin(2 * math.pi * x) * x * (1 - x) for q, x in zip(q_star, t)]
    q_var_2 = [q - 0.10 * math.sin(3 * math.pi * x) * x * (1 - x) for q, x in zip(q_star, t)]
    ax.plot(t, q_star, color="#1f2937", linewidth=2.5, label="stationary path")
    ax.plot(t, q_var_1, color="#3b82f6", linewidth=1.6, linestyle="--", label="nearby variation")
    ax.plot(t, q_var_2, color="#ef4444", linewidth=1.3, linestyle=":", label="nearby variation")
    ax.scatter([0, 1], [q_star[0], q_star[-1]], color="#111827", zorder=4)
    ax.set_xlabel("t")
    ax.set_ylabel("q(t)")
    ax.set_title("Stationary Action: fixed endpoints")
    ax.grid(True, alpha=0.18)
    ax.legend(frameon=False, loc="upper left")
    fig.tight_layout()
    fig.savefig(action_path, transparent=False, facecolor="white")
    plt.close(fig)

    pendulum_phase = OUT_DIR / "fig_pendulum_phase.png"
    fig, ax = plt.subplots(figsize=(7.2, 3.8), dpi=180)
    theta_vals = [i * 0.06 - 3.6 for i in range(121)]
    theta_dot_vals = [i * 0.06 - 3.6 for i in range(121)]
    levels = [-0.8, -0.2, 0.4, 1.0, 1.6, 2.0]
    grid = []
    for y in theta_dot_vals:
        grid.append([0.5 * y * y + 1 - math.cos(x) for x in theta_vals])
    ax.contour(
        theta_vals,
        theta_dot_vals,
        grid,
        levels=levels,
        colors=["#60a5fa", "#38bdf8", "#22c55e", "#f59e0b", "#ef4444", "#7c3aed"],
        linewidths=1.4,
    )
    ax.axhline(0, color="#0f172a", linewidth=0.7, alpha=0.4)
    ax.axvline(0, color="#0f172a", linewidth=0.7, alpha=0.4)
    ax.set_xlabel("theta")
    ax.set_ylabel("theta_dot")
    ax.set_title("Simple pendulum phase portrait: oscillation, rotation, separatrix")
    ax.grid(True, alpha=0.12)
    fig.tight_layout()
    fig.savefig(pendulum_phase, transparent=False, facecolor="white")
    plt.close(fig)

    phase_portrait = OUT_DIR / "fig_phase_portrait.png"
    fig, ax = plt.subplots(figsize=(7.2, 3.8), dpi=180)
    xs = [i * 0.08 - 3.2 for i in range(81)]
    ps = [i * 0.08 - 3.2 for i in range(81)]
    x_grid, p_grid, u_grid, v_grid = [], [], [], []
    for x in xs[::4]:
        for p in ps[::4]:
            x_grid.append(x)
            p_grid.append(p)
            u_grid.append(p)
            v_grid.append(-x)
    ax.quiver(x_grid, p_grid, u_grid, v_grid, color="#334155", alpha=0.65, angles="xy", scale_units="xy", scale=18)
    for energy, color in [(0.6, "#2563eb"), (1.4, "#059669"), (2.5, "#dc2626")]:
        radius = math.sqrt(2 * energy)
        angles = [2 * math.pi * i / 300 for i in range(301)]
        ax.plot([radius * math.cos(a) for a in angles], [radius * math.sin(a) for a in angles], color=color, linewidth=2)
    ax.set_xlabel("q")
    ax.set_ylabel("p")
    ax.set_aspect("equal", adjustable="box")
    ax.set_title("Hamiltonian flow for a unit harmonic oscillator")
    ax.grid(True, alpha=0.15)
    fig.tight_layout()
    fig.savefig(phase_portrait, transparent=False, facecolor="white")
    plt.close(fig)

    normal_modes = OUT_DIR / "fig_normal_modes.png"
    fig, axes = plt.subplots(1, 2, figsize=(7.2, 3.2), dpi=180, sharey=True)
    times = [i * 0.03 for i in range(220)]
    axes[0].plot(times, [math.cos(2 * math.pi * x) for x in times], color="#2563eb", linewidth=2)
    axes[0].plot(times, [math.cos(2 * math.pi * x) for x in times], color="#0f172a", linewidth=1, linestyle="--")
    axes[0].set_title("symmetric mode")
    axes[1].plot(times, [math.cos(2 * math.pi * x) for x in times], color="#dc2626", linewidth=2)
    axes[1].plot(times, [-math.cos(2 * math.pi * x) for x in times], color="#0f172a", linewidth=1, linestyle="--")
    axes[1].set_title("antisymmetric mode")
    for axis in axes:
        axis.set_xlabel("time")
        axis.grid(True, alpha=0.15)
    axes[0].set_ylabel("displacement")
    fig.suptitle("Two coupled oscillators: normal coordinates decouple the motion", fontsize=11)
    fig.tight_layout()
    fig.savefig(normal_modes, transparent=False, facecolor="white")
    plt.close(fig)

    reduction_map = OUT_DIR / "fig_reduction_map.png"
    fig, ax = plt.subplots(figsize=(7.2, 3.8), dpi=180)
    ax.axis("off")
    boxes = [
        (0.08, 0.62, "Configuration\nmanifold Q"),
        (0.37, 0.62, "Tangent bundle\nTQ"),
        (0.66, 0.62, "Momentum map\nJ"),
        (0.37, 0.20, "Reduced dynamics\nTQ/G"),
        (0.66, 0.20, "Routhian or\nHamiltonian picture"),
    ]
    for x, y, label in boxes:
        rect = plt.Rectangle((x, y), 0.22, 0.18, fill=True, facecolor="#f8fafc", edgecolor="#334155", linewidth=1.4)
        ax.add_patch(rect)
        ax.text(x + 0.11, y + 0.09, label, ha="center", va="center", fontsize=9.5)
    arrows = [
        ((0.30, 0.71), (0.37, 0.71)),
        ((0.59, 0.71), (0.66, 0.71)),
        ((0.48, 0.62), (0.48, 0.38)),
        ((0.59, 0.29), (0.66, 0.29)),
        ((0.77, 0.62), (0.77, 0.38)),
    ]
    for start, end in arrows:
        ax.annotate("", xy=end, xytext=start, arrowprops=dict(arrowstyle="->", color="#475569", linewidth=1.4))
    ax.text(0.50, 0.92, "Symmetry turns cyclic coordinates into conserved momenta", ha="center", fontsize=12, weight="bold")
    fig.tight_layout()
    fig.savefig(reduction_map, transparent=False, facecolor="white")
    plt.close(fig)

    return {
        "action": action_path,
        "pendulum_phase": pendulum_phase,
        "phase": phase_portrait,
        "normal_modes": normal_modes,
        "reduction": reduction_map,
    }


def add_heading(doc: HwpxDocument, text: str, *, level: int = 1, page_break: bool = False) -> None:
    prefix = {1: "■ ", 2: "● ", 3: "- "}.get(level, "")
    para = doc.add_paragraph(prefix + text)
    para.element.set("pageBreak", "1" if page_break else "0")
    para.add_run("", bold=True)


def add_text(doc: HwpxDocument, text: str = "") -> None:
    doc.add_paragraph(text)


def add_equation(doc: HwpxDocument, script: str) -> None:
    doc.add_paragraph("{{EQN:" + script + "}}")


def add_bullets(doc: HwpxDocument, items: list[str]) -> None:
    for item in items:
        doc.add_paragraph("ㆍ" + item)


def add_table(doc: HwpxDocument, headers: list[str], rows: list[list[str]], *, width: int = 43000) -> None:
    table = doc.add_table(len(rows) + 1, len(headers), width=width)
    for col, header in enumerate(headers):
        table.set_cell_text(0, col, header)
    for row_idx, row in enumerate(rows, start=1):
        for col_idx, value in enumerate(row):
            table.set_cell_text(row_idx, col_idx, value)


def add_overview(doc: HwpxDocument) -> None:
    first = doc.paragraphs[0] if doc.paragraphs else doc.add_paragraph("")
    first.text = "라그랑주 역학 심화 포트폴리오"
    first.add_run("", bold=True)
    add_text(doc, "Lagrangian Mechanics PPTX의 강의형 밀도에 맞춘 한글 HWPX 확장판")
    add_text(doc, "From generalized coordinates to constrained motion, symmetry, Hamiltonian mechanics, and modern physics")
    add_text(doc, "핵심 질문: 왜 운동 방정식은 힘의 합이 아니라 작용의 정지 조건으로도 쓰일 수 있는가?")
    add_text(doc)
    add_table(
        doc,
        ["파트", "핵심 주제", "포트폴리오 산출물"],
        [
            ["Foundations", "일반화 좌표, 제약, D'Alembert", "좌표 선택 원리와 제약 분류표"],
            ["Variational", "Hamilton 원리, Euler-Lagrange", "두 가지 유도와 경계조건 해석"],
            ["Symmetry", "Gauge freedom, Noether, cyclic coordinate", "대칭-보존량 대응표"],
            ["Applications", "단진자, 이중진자, 승수법, 작은 진동, 강체", "예제별 라그랑지안과 해석"],
            ["Beyond", "Legendre, Hamilton, HJ, 장론, 현대물리", "해석역학 이후 연구 질문"],
        ],
    )

    add_heading(doc, "목차", page_break=True)
    add_bullets(
        doc,
        [
            "1. 학습 목표와 포트폴리오 설계",
            "2. 일반화 좌표와 구성공간",
            "3. 제약 조건의 분류",
            "4. D'Alembert 원리와 가상일",
            "5. Euler-Lagrange 방정식: D'Alembert 유도",
            "6. Hamilton 원리와 변분 유도",
            "7. 단진자와 이중진자",
            "8. Gauge freedom",
            "9. Noether 정리와 보존량",
            "10. 순환좌표, Jacobi integral, 에너지",
            "11. 승수법과 제약력",
            "12. 작은 진동과 정규모드",
            "13. 강체 동역학",
            "14. Routh 환원과 Hamiltonian 구조",
            "15. Hamilton-Jacobi, 장론, 현대물리",
            "16. 프로젝트, 루브릭, 참고문헌",
        ],
    )


def build_document() -> tuple[int, list[str]]:
    figures = make_figures()
    doc = HwpxDocument.new()
    doc.validate_on_save = False
    doc.set_header_text("라그랑주 역학 심화 포트폴리오")
    doc.set_footer_text("구민준 | Lagrangian Mechanics Portfolio")

    add_overview(doc)

    add_heading(doc, "1. 학습 목표와 포트폴리오 설계", page_break=True)
    add_text(
        doc,
        "이 문서는 라그랑주 역학을 공식 모음이 아니라 물리 법칙을 조직하는 언어로 다룬다. "
        "PPT의 24장 흐름을 기준으로 삼되, HWPX 포트폴리오에서는 각 개념의 수식 유도와 확장 질문을 더 분명히 남겼다.",
    )
    add_table(
        doc,
        ["역량", "문서 안의 증거", "심화 포인트"],
        [
            ["모델링", "구성공간 M과 접다발 TM 위에서 L(q,dot q,t)를 정의", "좌표 선택과 제약 제거"],
            ["유도", "D'Alembert와 Hamilton 원리에서 E-L 방정식을 각각 도출", "힘 기반과 작용 기반의 등가성"],
            ["해석", "Noether, Jacobi integral, cyclic coordinate를 보존량 구조로 연결", "대칭이 동역학을 줄이는 방식"],
            ["확장", "Legendre 변환, HJ 방정식, 장론, Dirac 제약을 후속 경로로 제시", "해석역학 이후의 언어"],
        ],
    )

    add_heading(doc, "2. 일반화 좌표와 구성공간", page_break=True)
    add_text(
        doc,
        "N개의 입자에 k개의 독립 홀로노믹 제약이 있으면 실제 자유도는 3N보다 작다. 이때 일반화 좌표는 제약을 만족하는 상태들의 다양체 M을 매개변수화한다.",
    )
    add_equation(doc, "f = 3N - k")
    add_text(
        doc,
        "속도 dot q는 M의 접공간에 놓인다. 따라서 라그랑지안은 단순히 위치의 함수가 아니라 접다발 TM 위의 함수 L(q,dot q,t)다.",
    )
    add_bullets(
        doc,
        [
            "좋은 좌표는 제약을 없애고, 대칭을 보이게 하며, 평형 근처에서는 운동에너지 행렬을 단순하게 만든다.",
            "단진자에서는 길이 제약 |r|=l을 theta 하나가 흡수한다.",
            "중심력 문제에서는 각 좌표가 회전 대칭을 드러내며, cyclic coordinate는 보존량으로 이어진다.",
        ],
    )

    add_heading(doc, "3. 제약 조건의 분류", page_break=True)
    add_equation(doc, "f_alpha(q_1, ... , q_{3N}, t) = 0, ~ alpha = 1, ... , k")
    add_equation(doc, "sum _i A_{alpha i}(q,t) dq_i + B_alpha(q,t) dt = 0")
    add_table(
        doc,
        ["구분", "형태", "예시", "주의점"],
        [
            ["Holonomic", "f(q,t)=0", "진자, 구면 위 입자", "좌표 축소 또는 승수법 가능"],
            ["Scleronomic", "f(q)=0", "고정된 트랙", "에너지 해석이 단순"],
            ["Rheonomic", "f(q,t)=0", "움직이는 벽, 회전 와이어", "보존되는 h와 실제 E가 다를 수 있음"],
            ["Non-holonomic", "A(q,t)dq+B(q,t)dt=0", "굴림 조건, 자동차", "표준 변분 유도에 바로 넣으면 위험"],
        ],
    )
    add_text(
        doc,
        "비홀로노믹 제약에서는 가능한 속도 방향과 가능한 변분 방향을 혼동하면 안 된다. Lagrange-d'Alembert 원리와 vakonomic 접근의 차이가 바로 여기서 나온다.",
    )

    add_heading(doc, "4. D'Alembert 원리와 가상일", page_break=True)
    add_text(
        doc,
        "가상변위 delta r_i는 시간이 얼어붙은 순간의 허용 가능한 미소 변위다. 실제 변위 dr_i와 다르게 dt 조각을 포함하지 않는다.",
    )
    add_equation(doc, "sum _i R_i TIMES delta r_i = 0")
    add_equation(doc, "sum _i (F_i^(a) - dot {p}_i) TIMES delta r_i = 0")
    add_text(
        doc,
        "이상적인 제약력이 모든 허용 가상변위에 대해 일을 하지 않는다는 가정 덕분에, 제약력을 직접 계산하지 않고도 운동 방정식을 얻을 수 있다.",
    )

    add_heading(doc, "5. Euler-Lagrange 방정식: D'Alembert 유도", page_break=True)
    add_text(doc, "입자 위치를 일반화 좌표로 쓰면 r_i=r_i(q_1,...,q_f,t)이고, 다음 항등식이 유도 전체를 받친다.")
    add_equation(doc, "{partial dot {r}_i} over {partial dot {q}_j} = {partial r_i} over {partial q_j}")
    add_equation(doc, "{d} over {dt} {partial T} over {partial dot {q}_j} - {partial T} over {partial q_j} = Q_j")
    add_equation(doc, "Q_j = sum _i F_i^(a) TIMES {partial r_i} over {partial q_j}")
    add_text(doc, "보존력에서 Q_j=-partial V/partial q_j이며 V가 속도에 의존하지 않으면 L=T-V로 정리된다.")
    add_equation(doc, "L = T - V")
    add_equation(doc, "{d} over {dt} {partial L} over {partial dot {q}_j} - {partial L} over {partial q_j} = 0")

    add_heading(doc, "6. Hamilton 원리와 변분 유도", page_break=True)
    add_text(
        doc,
        "Hamilton 원리는 힘 대신 작용 S[q]에서 출발한다. 모든 매끄러운 경로 중 물리적 경로는 고정된 양 끝점을 갖는 변분에 대해 작용이 정지하는 경로다.",
    )
    add_equation(doc, "S[q] = int _{t_1} ^{t_2} L(q, dot {q}, t) dt")
    add_equation(doc, "delta S = 0, ~ delta q(t_1)=delta q(t_2)=0")
    add_equation(doc, "delta S = int _{t_1} ^{t_2} [ {partial L} over {partial q_i} - {d} over {dt} {partial L} over {partial dot {q}_i} ] delta q_i dt = 0")
    add_text(
        doc,
        "모든 허용 변분 delta q_i에 대해 적분이 0이려면 대괄호 안이 항등적으로 0이어야 한다. 이것이 변분법의 기본 보조정리가 해석역학에서 작동하는 방식이다.",
    )
    add_image_paragraph(doc, figures["action"], max_width=42000)
    add_text(doc, "그림 1. 고정 끝점 경로들 중 실제 경로는 작용의 1차 변화가 사라지는 경로다.")

    add_heading(doc, "7. 단진자와 이중진자", page_break=True)
    add_heading(doc, "7.1 단진자", level=2)
    add_equation(doc, "x = l sin theta, ~ y = - l cos theta")
    add_equation(doc, "L = {1} over {2} m l^2 dot {theta}^2 + m g l cos theta")
    add_equation(doc, "ddot {theta} + {g} over {l} sin theta = 0")
    add_text(
        doc,
        "작은 각도에서는 조화진동자가 되지만 큰 진폭에서는 주기가 진폭에 의존한다. 위상공간에서는 닫힌 진동 궤도, 열린 회전 궤도, separatrix가 구분된다.",
    )
    add_image_paragraph(doc, figures["pendulum_phase"], max_width=42000)
    add_text(doc, "그림 2. 단진자의 위상초상.")
    add_heading(doc, "7.2 이중진자", level=2)
    add_equation(doc, "T = {1} over {2} (m_1 + m_2) l_1^2 dot {theta}_1^2 + {1} over {2} m_2 l_2^2 dot {theta}_2^2 + m_2 l_1 l_2 dot {theta}_1 dot {theta}_2 cos(theta_1 - theta_2)")
    add_equation(doc, "V = - (m_1 + m_2) g l_1 cos theta_1 - m_2 g l_2 cos theta_2")
    add_text(
        doc,
        "이중진자의 핵심 메시지는 간단하다. 라그랑지안은 짧지만, 그 방정식은 강한 비선형성과 민감한 초기조건 의존성을 만든다. 궤적의 복잡성이 형식의 복잡성을 뜻하지 않는다.",
    )

    add_heading(doc, "8. Gauge freedom", page_break=True)
    add_text(doc, "라그랑지안은 유일하지 않다. 전체시간미분을 더해도 양 끝점만 바뀌므로 같은 Euler-Lagrange 방정식이 나온다.")
    add_equation(doc, "L'(q, dot {q}, t) = L(q, dot {q}, t) + {dF(q,t)} over {dt}")
    add_equation(doc, "S' = S + F(q(t_2), t_2) - F(q(t_1), t_1)")
    add_text(
        doc,
        "이 성질은 단순한 수학적 장난이 아니다. 전자기학의 최소결합, 장론의 게이지 자유도, 경계항이 물리량에 미치는 영향을 이해하는 출발점이다.",
    )

    add_heading(doc, "9. Noether 정리와 보존량", page_break=True)
    add_text(doc, "연속 대칭은 보존량을 만든다. 대칭은 좌표를 바꾸는 조작이 아니라 작용을 불변으로 만드는 변환이다.")
    add_equation(doc, "q_i -> q_i + epsilon K_i(q,t)")
    add_equation(doc, "delta L = epsilon {dF} over {dt}")
    add_equation(doc, "I = sum _i {partial L} over {partial dot {q}_i} K_i - F = const.")
    add_table(
        doc,
        ["대칭", "변환", "보존량", "의미"],
        [
            ["시간 병진", "t -> t + epsilon", "에너지 또는 Jacobi integral", "법칙의 시간 균질성"],
            ["공간 병진", "r_i -> r_i + epsilon e", "선운동량", "공간의 균질성"],
            ["회전", "delta r_i = delta theta TIMES r_i", "각운동량", "공간의 등방성"],
            ["Galilean boost", "r_i -> r_i + v t", "질량중심 등속 운동", "관성계 동등성"],
            ["Gauge/internal", "psi -> exp(i alpha) psi", "전하", "표현 중복과 물리적 불변량"],
        ],
    )

    add_heading(doc, "10. 순환좌표, Jacobi integral, 에너지", page_break=True)
    add_equation(doc, "p_k = {partial L} over {partial dot {q}_k}")
    add_equation(doc, "{partial L} over {partial q_k} = 0 => {d p_k} over {dt} = 0")
    add_text(
        doc,
        "q_k가 L에 나타나지 않으면 cyclic coordinate이고 p_k가 보존된다. 중심력 문제의 방위각, 자유입자의 병진좌표가 대표적이다.",
    )
    add_equation(doc, "h(q, dot {q}, t) = sum _i dot {q}_i {partial L} over {partial dot {q}_i} - L")
    add_equation(doc, "{dh} over {dt} = - {partial L} over {partial t}")
    add_text(
        doc,
        "L이 시간에 직접 의존하지 않으면 h는 보존된다. 하지만 rheonomic 제약처럼 T가 dot q에 대해 순수한 2차 동차가 아니면 h가 실제 에너지 E=T+V와 다를 수 있다.",
    )

    add_heading(doc, "11. 승수법과 제약력", page_break=True)
    add_text(
        doc,
        "제약을 좌표로 없애면 방정식은 단순해지지만 제약력이 사라진다. 줄의 장력, 트랙의 수직항력처럼 제약력 자체가 필요할 때는 승수법을 쓴다.",
    )
    add_equation(doc, "S_c = int [ L(q, dot {q}, t) + sum _alpha lambda_alpha(t) f_alpha(q,t) ] dt")
    add_equation(doc, "{d} over {dt} {partial L} over {partial dot {q}_i} - {partial L} over {partial q_i} = sum _alpha lambda_alpha {partial f_alpha} over {partial q_i}")
    add_equation(doc, "Q_i^constr = sum _alpha lambda_alpha {partial f_alpha} over {partial q_i}")
    add_text(doc, "lambda_alpha는 보조변수이면서 동시에 제약면이 궤적에 가하는 반작용의 일반화 성분이다.")

    add_heading(doc, "12. 작은 진동과 정규모드", page_break=True)
    add_text(doc, "안정 평형 q0 근처에서는 T와 V를 2차까지 전개해 선형화한다.")
    add_equation(doc, "T approx {1} over {2} sum _{ij} T_{ij} dot {q}_i dot {q}_j")
    add_equation(doc, "V approx V_0 + {1} over {2} sum _{ij} V_{ij} q_i q_j")
    add_equation(doc, "T ddot {q} + V q = 0")
    add_equation(doc, "det(V - omega^2 T) = 0")
    add_image_paragraph(doc, figures["normal_modes"], max_width=42000)
    add_text(doc, "그림 3. 결합 진동자는 정규좌표에서 서로 독립적인 모드로 분해된다.")

    add_heading(doc, "13. 강체 동역학", page_break=True)
    add_text(doc, "강체는 3개의 병진 자유도와 3개의 회전 자유도를 갖는다. 회전 운동의 핵심 대상은 관성텐서다.")
    add_equation(doc, "I_{ij} = int rho(r) (r^2 delta_{ij} - x_i x_j) dV")
    add_equation(doc, "T_rot = {1} over {2} omega^T I omega = {1} over {2} sum _i I_i omega_i^2")
    add_equation(doc, "I_1 dot {omega}_1 - (I_2 - I_3) omega_2 omega_3 = N_1")
    add_text(
        doc,
        "주축을 선택하면 관성텐서가 대각화된다. 비대칭 팽이의 torque-free motion은 적분가능하지만 중간축 불안정성처럼 직관에 어긋나는 현상을 보인다.",
    )

    add_heading(doc, "14. Routh 환원과 Hamiltonian 구조", page_break=True)
    add_text(
        doc,
        "순환좌표의 보존 운동량을 이용하면 운동 방정식의 차원을 줄일 수 있다. Routhian은 Lagrangian과 Hamiltonian 사이의 부분 Legendre 변환이다.",
    )
    add_equation(doc, "R(q_alpha, dot {q}_alpha, p_A, t) = sum _A p_A dot {q}_A - L")
    add_image_paragraph(doc, figures["reduction"], max_width=42000)
    add_text(doc, "그림 4. 대칭성은 보존 운동량을 만들고, 보존 운동량은 동역학의 차원을 줄이는 통로가 된다.")
    add_text(doc, "정칙 Legendre 변환이 가능하면 위상공간 T*M에서 Hamiltonian 형식으로 넘어간다.")
    add_equation(doc, "H(q,p,t) = sum _i p_i dot {q}_i - L(q, dot {q}, t)")
    add_equation(doc, "dot {q}^i = {partial H} over {partial p_i}, ~ dot {p}_i = - {partial H} over {partial q^i}")
    add_equation(doc, "{f,g} = sum _i ( {partial f} over {partial q_i} {partial g} over {partial p_i} - {partial f} over {partial p_i} {partial g} over {partial q_i} )")
    add_image_paragraph(doc, figures["phase"], max_width=42000)
    add_text(doc, "그림 5. 조화진동자의 Hamiltonian 흐름. 에너지 준위곡선이 위상공간 궤도다.")

    add_heading(doc, "15. Hamilton-Jacobi, 장론, 현대물리", page_break=True)
    add_heading(doc, "15.1 Hamilton-Jacobi", level=2)
    add_equation(doc, "{partial W} over {partial t} + H(q, {partial W} over {partial q}, t) = 0")
    add_text(
        doc,
        "Hamilton-Jacobi 이론은 운동 방정식을 1계 편미분방정식으로 바꾼다. 완전해 W는 정준 변환의 생성함수이며, WKB 근사의 위상 함수와도 연결된다.",
    )
    add_heading(doc, "15.2 장론", level=2)
    add_equation(doc, "S[phi] = int L(phi, partial_mu phi, x^mu) d^4 x")
    add_equation(doc, "{partial L} over {partial phi} - partial_mu {partial L} over {partial (partial_mu phi)} = 0")
    add_heading(doc, "15.3 현대물리 연결", level=2)
    add_equation(doc, "<q_f| exp(-i H T / hbar) |q_i> = int Dq exp(i S[q] / hbar)")
    add_equation(doc, "S_EH = {c^4} over {16 pi G} int sqrt {-g} R d^4 x")
    add_text(
        doc,
        "고전 경로는 경로적분에서 위상이 정지하는 경로로 다시 등장한다. 일반상대론에서는 metric을 변분하여 Einstein 방정식을 얻는다.",
    )

    add_heading(doc, "16. 프로젝트, 루브릭, 참고문헌", page_break=True)
    add_table(
        doc,
        ["프로젝트", "핵심 질문", "결과물"],
        [
            ["이중진자와 혼돈", "작은 초기조건 차이가 어떻게 증폭되는가?", "라그랑지안 유도, 수치 궤적, Lyapunov 지표"],
            ["자기장 속 전하", "속도 의존 퍼텐셜은 운동량을 어떻게 바꾸는가?", "정준운동량과 기계적 운동량 비교"],
            ["Routh 환원", "순환좌표 제거가 계산량을 얼마나 줄이는가?", "환원 전후 방정식 비교"],
            ["변분 적분기", "구조 보존 수치해법은 왜 장시간 안정적인가?", "Euler 방법과 symplectic 방법 비교"],
        ],
    )
    add_heading(doc, "변분 적분기 핵심식", level=2)
    add_equation(doc, "D_2 L_d(q_{k-1}, q_k) + D_1 L_d(q_k, q_{k+1}) = 0")
    add_table(
        doc,
        ["평가 항목", "상", "보완 계획"],
        [
            ["개념 연결", "변분-대칭-보존량-환원을 하나의 흐름으로 설명", "각 단원 끝에 '무엇이 보존되는가' 질문 추가"],
            ["수식 유도", "경계조건과 제약 조건의 역할까지 설명", "부분적분과 승수법을 직접 다시 쓰기"],
            ["응용", "새 시스템의 L을 세우고 방정식까지 유도", "이중진자 또는 작은 진동 계산 실험 구현"],
            ["비판적 이해", "정칙성, gauge, 비홀로노믹 차이를 구분", "Dirac 제약계와 vakonomic 접근 비교"],
        ],
    )
    add_heading(doc, "참고문헌", level=2)
    add_bullets(
        doc,
        [
            "Landau & Lifshitz, Mechanics: 압축적이고 물리적 통찰이 강한 표준 경로.",
            "Goldstein, Poole & Safko, Classical Mechanics: 대학원 수준의 유도와 예제가 풍부한 표준 교재.",
            "Arnold, Mathematical Methods of Classical Mechanics: 다양체와 symplectic 기하 관점의 핵심 참고서.",
            "Taylor, Classical Mechanics: 처음 통과할 때 좋은 보조 교재.",
            "Jose & Saletan, Classical Dynamics: 현대적 동역학, 혼돈, 제약 이론으로 확장하기 좋다.",
        ],
    )
    add_text(
        doc,
        "마무리: 라그랑주 역학은 뉴턴 역학을 다른 기호로 쓴 것이 아니라, 제약·대칭·보존량·현대 물리의 작용 원리를 같은 언어로 묶는 구조적 관점이다.",
    )

    OUT_DIR.mkdir(parents=True, exist_ok=True)
    doc.save_to_path(DRAFT)
    inserted = replace_equation_placeholders(DRAFT, FINAL)
    return inserted, validate_hwpx_equations(FINAL)


if __name__ == "__main__":
    count, issues = build_document()
    print(f"draft={DRAFT}")
    print(f"final={FINAL}")
    print(f"equations={count}")
    if issues:
        print("validation=FAILED")
        for issue in issues:
            print(issue)
        raise SystemExit(1)
    print("validation=OK")
