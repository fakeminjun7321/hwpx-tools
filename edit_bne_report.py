#!/usr/bin/env python3
from __future__ import annotations

import argparse
import copy
import sys
import xml.etree.ElementTree as ET
import zipfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from hwpx_equation_tool import (  # noqa: E402
    EquationStyle,
    HP_NS,
    register_namespaces_from_xml,
    replace_placeholders_in_section,
    write_zip_with_updates,
)

HP = f"{{{HP_NS}}}"


def paragraph_text(paragraph: ET.Element) -> str:
    return "".join(t.text or "" for t in paragraph.iter(f"{HP}t"))


def direct_paragraphs(root: ET.Element) -> list[ET.Element]:
    return [child for child in list(root) if child.tag == f"{HP}p"]


def has_image_ref(paragraph: ET.Element, image_ref: str) -> bool:
    for elem in paragraph.iter():
        for key, value in elem.attrib.items():
            if key.endswith("binaryItemIDRef") and value == image_ref:
                return True
    return False


def find_paragraph_by_image(root: ET.Element, image_ref: str) -> ET.Element:
    for paragraph in direct_paragraphs(root):
        if has_image_ref(paragraph, image_ref):
            return paragraph
    raise ValueError(f"image paragraph not found: {image_ref}")


def find_paragraph_by_text(root: ET.Element, needle: str) -> ET.Element:
    for paragraph in direct_paragraphs(root):
        if needle in paragraph_text(paragraph):
            return paragraph
    raise ValueError(f"text paragraph not found: {needle}")


def clone_paragraph(template: ET.Element, text: str, *, char_pr_id: str | None = None) -> ET.Element:
    paragraph = ET.Element(template.tag, dict(template.attrib))
    run = ET.SubElement(
        paragraph,
        f"{HP}run",
        {"charPrIDRef": char_pr_id or first_char_pr_id(template)},
    )
    text_element = ET.SubElement(run, f"{HP}t")
    text_element.text = text
    return paragraph


def first_char_pr_id(paragraph: ET.Element) -> str:
    run = paragraph.find(f"{HP}run")
    if run is not None:
        return run.attrib.get("charPrIDRef", "0")
    return "0"


def replace_with_paragraphs(root: ET.Element, old: ET.Element, new_paragraphs: list[ET.Element]) -> None:
    children = list(root)
    index = children.index(old)
    root.remove(old)
    for offset, paragraph in enumerate(new_paragraphs):
        root.insert(index + offset, paragraph)


def replace_text(root: ET.Element, needle: str, new_text: str) -> None:
    old = find_paragraph_by_text(root, needle)
    replace_with_paragraphs(root, old, [clone_paragraph(old, new_text)])


def replace_two_paragraphs_with_one(root: ET.Element, first_needle: str, second_needle: str, new_text: str) -> None:
    first = find_paragraph_by_text(root, first_needle)
    second = find_paragraph_by_text(root, second_needle)
    new_para = clone_paragraph(first, new_text)
    root.remove(second)
    replace_with_paragraphs(root, first, [new_para])


def replace_range_with_paragraphs(
    root: ET.Element,
    start_needle: str,
    end_needle: str,
    new_paragraphs: list[ET.Element],
) -> None:
    paragraphs = direct_paragraphs(root)
    start = next(i for i, paragraph in enumerate(paragraphs) if paragraph_text(paragraph).strip() == start_needle)
    end = next(i for i, paragraph in enumerate(paragraphs) if paragraph_text(paragraph).strip() == end_needle)
    if end <= start:
        raise ValueError("invalid replacement range")

    children = list(root)
    start_child_index = children.index(paragraphs[start])
    for paragraph in paragraphs[start:end]:
        root.remove(paragraph)
    for offset, paragraph in enumerate(new_paragraphs):
        root.insert(start_child_index + offset, paragraph)


def paragraph_series(template: ET.Element, lines: list[str], *, char_pr_id: str | None = None) -> list[ET.Element]:
    return [clone_paragraph(template, line, char_pr_id=char_pr_id) for line in lines]


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("input", type=Path)
    parser.add_argument("output", type=Path)
    args = parser.parse_args()

    section_name = "Contents/section0.xml"
    with zipfile.ZipFile(args.input, "r") as zf:
        xml_bytes = zf.read(section_name)

    register_namespaces_from_xml(xml_bytes)
    root = ET.fromstring(xml_bytes)

    # Formula images and duplicated plain-text formulas.
    image2 = find_paragraph_by_image(root, "image2")
    replace_with_paragraphs(
        root,
        image2,
        [
            clone_paragraph(
                image2,
                "{{EQ:sigma _{z} (h)=rho g lambda (1-e ^{-h/lambda } ),`` lambda ={D} over {4 mu _{w} K}}}",
            )
        ],
    )

    image3 = find_paragraph_by_image(root, "image3")
    replace_with_paragraphs(
        root,
        image3,
        [
            clone_paragraph(
                image3,
                "{{EQ:Gamma ={a omega ^{2}} over {g},`` omega =2 pi f=2 pi TIMES 20 roman(Hz)}}",
            )
        ],
    )

    replace_text(
        root,
        "진동의 강도는 진폭",
        "진동의 강도는 진폭 a와 각진동수 ω의 조합인 무차원 가속도 {{EQ:Gamma ={a omega ^{2}} over {g}}}로 표현된다. Γ < 1에서는 입자층이 진동을 단순히 따라 흔들릴 뿐 fluidization이 일어나지 않으며, Γ > 1에서 입자가 컨테이너로부터 잠시 분리되며 fluidization이 시작된다. 선행 연구에 따르면 BNE는 일반적으로 Γ ≈ 1.2~5 영역에서 잘 발현되며, 이 영역을 벗어나면 분리가 급격히 약화된다. 본 연구에서는 PASCO 클라드니 진동장치를 20 Hz, 10 V 입력 조건으로 통일하여 모든 시행에 동일한 진동을 가하였다. 입력 전압에 대응하는 실제 진폭 a는 영상에서 원통의 수직 변위를 측정하여 추정하고, 이로부터 Γ 값을 산출하여 실험 조건의 타당성을 검토하였다.",
    )
    replace_text(root, "v=Htarrival", "{{EQ:v={H} over {t _{arrival}}}}")
    replace_two_paragraphs_with_one(
        root,
        "직접 타당성 확인하는 계산 작성",
        "이를 통해 감마 값을 계산하면",
        "무하중 조건에서 원통의 최대 수직 변위를 영상으로 추정한 결과, Γ는 약 5로 계산되었다. 이는 일반적인 BNE 발현 영역(Γ ≈ 1.2~5)의 상한에 해당하므로, 본 실험의 진동 조건은 입자층을 유동화하기에 충분한 수준이라고 판단하였다.",
    )

    # Replace GPT screenshot images with editable paragraphs and equation objects.
    image4 = find_paragraph_by_image(root, "image4")
    replace_with_paragraphs(
        root,
        image4,
        paragraph_series(
            image4,
            [
                "상승속도의 수식화: 측정된 평균 상승속도 v를 인트루더와 작은 입자의 크기비, 밀도비, 충전 높이의 함수로 다음과 같이 모델링하였다.",
                "{{EQ:v=K( {D _{B}} over {D _{S}} ) ^{alpha } ( {rho _{S}} over {rho _{B}} ) ^{beta } e ^{-lambda H}}}",
                "여기서 D_B와 D_S는 각각 큰 입자(인트루더)와 작은 입자의 직경, ρ_B와 ρ_S는 인트루더와 작은 입자의 밀도, H는 충전 높이이다. K는 진동 조건에 의존하는 비례상수이며, α, β, λ는 각각 크기비, 밀도비, 깊이 감쇠에 대응하는 지수 또는 계수이다.",
                "• 크기비 항 (D_B/D_S)^α는 void-filling 메커니즘의 강도를 나타낸다. 인트루더가 작은 입자보다 클수록 작은 입자가 인트루더 아래 빈 공간을 채우기 쉬워져 BNE가 강해진다.",
                "• 밀도비 항 (ρ_S/ρ_B)^β는 인트루더가 상대적으로 가벼울수록 상승이 유리해지는 효과를 반영한다. 반대로 인트루더가 매우 무거우면 RBNE 영역으로 전이하여 상승속도가 감소할 수 있다.",
                "• 깊이 항 e^{-λH}는 얀센 효과와 에너지 전달 감쇠를 반영한다. 충전 높이가 깊어질수록 진동 에너지가 하부까지 전달되는 효율이 낮아져 상승속도가 지수적으로 감소한다.",
            ],
        ),
    )

    image5 = find_paragraph_by_image(root, "image5")
    replace_with_paragraphs(
        root,
        image5,
        paragraph_series(
            image5,
            [
                "위 식의 양변에 자연로그를 취하면 다음과 같다.",
                "{{EQ:ln v=ln K+alpha ln( {D _{B}} over {D _{S}} )+beta ln( {rho _{S}} over {rho _{B}} )-lambda H}}",
                "따라서 각 변인에 대한 단변량 분석 또는 다변량 회귀를 통해 α, β, λ, K를 추정할 수 있다. 구체적인 fitting 절차는 다음과 같다.",
                "(i) λ 추출: 같은 인트루더와 같은 작은 입자 조건에서 충전 높이만 변화시킨 데이터에 대해 ln v vs H 그래프를 그리고, 직선 기울기에서 −λ를 얻는다.",
                "(ii) α 추출: 동일한 인트루더 재질에서 크기를 변화시킨 데이터로부터 ln v vs ln(D_B/D_S) 그래프의 기울기를 구한다. 이때 H를 고정하면 깊이 항은 상수로 흡수된다.",
                "(iii) β 추출: 비슷한 크기의 인트루더끼리 재질 밀도를 변화시킨 데이터로부터 ln v vs ln(ρ_S/ρ_B) 그래프의 기울기를 구한다.",
                "(iv) K 결정: 앞에서 추출한 α, β, λ와 임의의 한 데이터점을 모델식에 대입하여 K를 산출한다.",
                "Trajectory 분석에서는 quasi-2D 셀에서 촬영한 영상을 Tracker 프로그램으로 분석하여 큰 입자 중심의 시간별 위치 h(t)를 추출하였다. 한 trial당 약 20~30개의 점을 얻어 곡선 형태를 구성하고, h(t)의 형태에 따라 매끄러운 상승, 계단식 상승, 중간 정지, 미상승을 구분하였다.",
                "또한 염색한 비즈가 진동 중 그리는 궤적을 영상에서 추적하여 대류 셀의 회전 방향과 상승·하강 영역의 위치를 정성적으로 판단하였다.",
                "진폭 a는 setup의 측면 촬영 영상에서 진동 1주기 동안 원통의 최대 수직 변위를 측정한 뒤, 그 절반을 진폭으로 보아 산출하였다. 이 값을 {{EQ:Gamma ={a omega ^{2}} over {g}}}에 대입하여 무차원 가속도 Γ를 계산하였다.",
                "갇힘 현상 관찰은 갇힘이 자주 발생하는 조건에서 추가 반복하여, 분류한 모드가 일회성 오차가 아니라 반복적으로 나타나는지 확인하였다.",
            ],
        ),
    )

    optimal = find_paragraph_by_text(root, "v = 0.183")
    replace_with_paragraphs(
        root,
        optimal,
        [
            clone_paragraph(
                optimal,
                "{{EQ:v=0.183( {D _{B}} over {D _{S}} ) ^{0.99} ( {rho _{S}} over {rho _{B}} ) ^{0.57} exp(-0.416H)}}",
            )
        ],
    )

    conclusion_template = find_paragraph_by_text(root, "6. 연구 결론")
    body_template = find_paragraph_by_text(root, "결론적으로 아래와")
    revised_conclusion = [
        clone_paragraph(conclusion_template, "6. 연구 결론"),
        clone_paragraph(
            body_template,
            "본 연구에서는 20 Hz, 10 V의 동일한 진동 조건에서 큰 입자 재질·크기, 작은 입자 종류, 충전 높이를 변화시키며 브라질넛 효과(BNE)의 발현 양상을 관찰하였다. 그 결과 정상적인 BNE뿐 아니라 표면 갇힘, 중간 갇힘, 초기 미상승, 상승 후 재하강 등 여러 비정형 거동이 함께 나타났다.",
        ),
        clone_paragraph(body_template, "가. Brazil Nut Effect 관측"),
        clone_paragraph(
            body_template,
            "상대적으로 가벼운 큰 입자(탁구공, 스티로폼공 등)는 여러 작은 입자 매질에서 표면까지 상승하는 경향을 보였다. 이는 진동에 의해 입자층이 유동화되고, 작은 입자가 큰 입자 아래 빈 공간을 채우는 void-filling과 대류 상승류가 함께 작용한 결과로 해석된다.",
        ),
        clone_paragraph(body_template, "나. 상승 후 재하강 및 대류 순환"),
        clone_paragraph(
            body_template,
            "일부 조건에서는 큰 입자가 상승한 뒤 표면에 안정적으로 포획되지 못하고 다시 하강하였다. 특히 모래 + POM 6.35 mm 조건에서는 Tracker 분석 결과 큰 입자가 대류 흐름을 따라 회전·하강하는 거동이 확인되었고, H 증가에 따라 v가 오히려 증가하는 양상도 나타났다. 따라서 이 경우는 안정적인 BNE라기보다 대류 지배 운동의 사례로 분류하는 것이 타당하다.",
        ),
        clone_paragraph(body_template, "다. 중간 갇힘 현상"),
        clone_paragraph(
            body_template,
            "큰 입자가 일정 높이까지 상승한 뒤 더 이상 표면으로 이동하지 못하고 중간 깊이에서 정지하는 경우가 반복적으로 관찰되었다. 이는 상승 과정에서 큰 입자 주변에 force chain 또는 jamming 구조가 형성되거나, 표면 근처 대류 흐름의 기하학적 한계로 인해 큰 입자가 안정적인 상승 경로를 잃었기 때문으로 해석된다.",
        ),
        clone_paragraph(body_template, "라. 초기 미상승"),
        clone_paragraph(
            body_template,
            "모래층이 10 cm 이상으로 깊어지면 아래쪽에서 가해진 진동이 입자층 전체의 균일한 재배열로 이어지기 어렵고, 입자 간 충돌과 마찰 과정에서 에너지가 일부 소산될 수 있다. 또한 모래는 입자 형상이 불규칙하고 표면 마찰이 커서 force chain과 jamming이 형성되기 쉽다. 그 결과 큰 입자 아래로 작은 입자가 침투하는 과정과 주변 입자의 국소적 재배열이 제한되어, 큰 입자가 처음 위치에서 거의 상승하지 못하는 바닥 상태의 갇힘이 나타난 것으로 해석된다.",
        ),
        clone_paragraph(body_template, "마. 변인별 수식화 결과"),
        clone_paragraph(
            body_template,
            "평균 상승속도는 {{EQ:v={H} over {t _{arrival}}}}로 정의하고, 충전 높이 H, 크기비 D_B/D_S, 밀도비 ρ_S/ρ_B를 변수로 하여 분석하였다. ln v vs H 분석에서는 대부분의 조합에서 λ > 0이 얻어져, 충전 높이가 커질수록 상승속도가 감소하는 경향이 확인되었다. 이는 하중 증가, jamming, 얀센 효과에 의한 에너지 전달 감쇠와 일관된다.",
        ),
        clone_paragraph(
            body_template,
            "크기비 지수 α는 조합별로 부호와 크기가 크게 달랐으며, 단순 산술평균은 α = 1.52 ± 1.62였다. 특히 일부 그룹의 R²가 낮아 단변량 분석만으로 α의 단일 값을 결정하기 어렵다. 즉 크기비는 BNE에 영향을 주지만, 큰 입자의 질량 증가와 공간 제약, 매질의 구조가 함께 작용하므로 단독 설명 변수로 보기는 어렵다.",
        ),
        clone_paragraph(
            body_template,
            "밀도비 지수 β 역시 부호가 일관되지 않았다. 가벼운 큰 입자에서는 BNE가 우세했지만, 밀도비만으로 상승속도를 예측하기에는 한계가 있었다. 종합하면 BNE 속도는 H, 크기비, 밀도비뿐 아니라 매질의 재밍성, 대류 구조, 벽면 마찰에 따른 응력 전달까지 함께 고려해야 한다.",
        ),
        clone_paragraph(
            body_template,
            "다변량 fitting 결과 작은비즈와 글비에서는 모델의 설명력이 높았으나, 모래에서는 R² = 0.434로 낮았다. 이는 모래 매질에서 불규칙한 입자 형상, 큰 마찰, jamming이 단순 거듭제곱·지수 모델의 설명 범위를 넘어서는 중요한 요인임을 보여준다.",
        ),
        clone_paragraph(conclusion_template, "7. 한계점 및 향후 과제"),
        clone_paragraph(body_template, "가. 큰 입자와 벽면 접촉에 의한 오차"),
        clone_paragraph(
            body_template,
            "큰 입자가 원통 벽에 닿으면 벽면 마찰 때문에 상승이 느려질 수 있다. 반대로 벽을 따라 구르거나 미끄러지는 운동이 발생하면 작은 입자를 밀어내야 하는 접촉 면적이 줄어 상승이 더 쉬워질 수도 있다. 이 두 효과가 서로 반대 방향으로 작용하므로, 벽면 접촉 여부는 trial별 오차 요인으로 작용했을 가능성이 있다.",
        ),
        clone_paragraph(body_template, "나. 대류 흐름 방향성에 따른 오차"),
        clone_paragraph(
            body_template,
            "염색한 비즈와 투명 비즈를 섞어 관찰한 결과, 대류 흐름이 한쪽 방향으로 우세하게 형성되는 경우가 있었다. 큰 입자가 상승류 영역에서 시작하면 더 빨리 상승할 수 있고, 하강류 영역에서 시작하면 상승이 지연되거나 갇힘처럼 관찰될 수 있다. 향후에는 큰 입자의 초기 위치를 대류 셀 구조와 함께 기록하고, 측면 영상으로 각 trial의 대류 방향을 정량화할 필요가 있다.",
        ),
        clone_paragraph(body_template, "다. 얀센 효과와 벽면 마찰 계수"),
        clone_paragraph(
            body_template,
            "얀센 효과는 입자층 내부 하중이 벽면 마찰을 통해 분산되는 현상이다. 입자들이 서로 접촉하며 힘을 옆 방향으로 전달하고, 그 힘이 용기 벽면에 의해 지지되면 입자층은 단순히 아래로 눌리는 것이 아니라 벽과 입자 사이의 마찰에 의해 안정화된다. 따라서 큰 입자가 상승하기 위해 주변 작은 입자를 재배열시키려 할 때, 입자들이 기존 force chain을 유지하려는 경향이 커져 BNE가 억제될 수 있다.",
        ),
        clone_paragraph(
            body_template,
            "본 연구에서는 입자별 마찰계수와 높이에 따른 벽면 접촉 면적을 직접 측정하지 못했으므로, 얀센 효과는 정성적 해석에 머물렀다. 향후에는 용기 직경을 바꾸거나 벽면 재질을 바꾸는 실험을 통해 벽면 지지 효과를 분리해 검증할 필요가 있다.",
        ),
        clone_paragraph(body_template, "라. 진동장치의 공간적 불균일성"),
        clone_paragraph(
            body_template,
            "클라드니 진동장치는 판 위의 위치와 부착 조건에 따라 실제 진동 모드가 달라질 수 있다. 따라서 신호발생기에서 같은 20 Hz, 10 V를 입력하더라도 원통 바닥 전체가 완전히 균일한 수직 가속도를 받는다고 보기는 어렵다. 본 연구에서는 모든 시행에서 같은 장치를 사용해 조건을 통제했지만, 향후에는 가속도 센서나 고속 영상 분석을 통해 원통 바닥의 실제 진폭과 위치별 진동 차이를 함께 측정하는 것이 바람직하다.",
        ),
        clone_paragraph(body_template, "마. 향후 과제"),
        clone_paragraph(
            body_template,
            "향후 연구에서는 (1) 큰 입자와 벽면 접촉 여부의 정량 기록, (2) 대류 셀의 방향과 속도장 추적, (3) 벽면 재질·용기 직경 변화 실험을 통한 얀센 효과 분리, (4) 반복 trial 확대를 통한 fitting 매개변수의 신뢰구간 축소가 필요하다. 이를 통해 본 연구에서 제안한 BNE 상승속도 모델과 갇힘 모드 분류를 더 엄밀하게 검증할 수 있을 것이다.",
        ),
    ]
    replace_range_with_paragraphs(root, "6. 연구 결론", "<참고 문헌>", revised_conclusion)

    staged_xml = ET.tostring(root, encoding="utf-8", xml_declaration=True)
    staged_xml, count = replace_placeholders_in_section(
        staged_xml,
        style=EquationStyle(base_unit=1100, line_thickness=100),
    )

    write_zip_with_updates(args.input, args.output, {section_name: staged_xml})
    print(f"Wrote {args.output}")
    print(f"Inserted equation placeholders: {count}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
