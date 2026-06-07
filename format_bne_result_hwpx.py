#!/usr/bin/env python3
"""Polish the BNE result-report HWPX without rewriting its prose."""

from __future__ import annotations

import argparse
from pathlib import Path
import sys
import zipfile
import xml.etree.ElementTree as ET

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from hwpx_equation_tool import (
    EquationStyle,
    HP_NS,
    IdGenerator,
    make_equation_run,
    make_text_run,
    qname,
    register_namespaces_from_xml,
    write_zip_with_updates,
)


HH_NS = "http://www.hancom.co.kr/hwpml/2011/head"
HC_NS = "http://www.hancom.co.kr/hwpml/2011/core"


def _set_margin_and_spacing(
    para_pr: ET.Element,
    *,
    prev: str | None = None,
    next_: str | None = None,
    line_spacing: str | None = None,
) -> None:
    for margin in para_pr.findall(f".//{{{HH_NS}}}margin"):
        if prev is not None:
            prev_elem = margin.find(f"{{{HC_NS}}}prev")
            if prev_elem is not None:
                prev_elem.set("value", prev)
        if next_ is not None:
            next_elem = margin.find(f"{{{HC_NS}}}next")
            if next_elem is not None:
                next_elem.set("value", next_)

    for line in para_pr.findall(f".//{{{HH_NS}}}lineSpacing"):
        if line_spacing is not None:
            line.set("value", line_spacing)


def polish_header(xml_bytes: bytes) -> bytes:
    register_namespaces_from_xml(xml_bytes)
    root = ET.fromstring(xml_bytes)

    # Body paragraphs: make report prose read like a finished Korean report.
    body_pr = root.find(f".//{{{HH_NS}}}paraPr[@id='3']")
    if body_pr is not None:
        align = body_pr.find(f"{{{HH_NS}}}align")
        if align is not None:
            align.set("horizontal", "JUSTIFY")
        _set_margin_and_spacing(body_pr, next_="500", line_spacing="145")

    # Headings and captions: keep the existing hierarchy, just tighten the rhythm.
    heading_pr = root.find(f".//{{{HH_NS}}}paraPr[@id='2']")
    if heading_pr is not None:
        _set_margin_and_spacing(heading_pr, prev="1300", next_="650", line_spacing="110")

    caption_pr = root.find(f".//{{{HH_NS}}}paraPr[@id='5']")
    if caption_pr is not None:
        _set_margin_and_spacing(caption_pr, next_="900", line_spacing="110")

    return ET.tostring(root, encoding="utf-8", xml_declaration=True)


def paragraph_text(para: ET.Element) -> str:
    parts: list[str] = []
    for elem in para.iter():
        if elem.tag == qname(HP_NS, "t") and elem.text:
            parts.append(elem.text)
        elif elem.tag == qname(HP_NS, "script") and elem.text:
            parts.append(elem.text)
    return "".join(parts)


def has_visible_control(para: ET.Element) -> bool:
    control_tags = {
        qname(HP_NS, "pic"),
        qname(HP_NS, "tbl"),
        qname(HP_NS, "equation"),
    }
    return any(elem.tag in control_tags for elem in para.iter())


def remove_empty_top_level_paragraphs(root: ET.Element) -> int:
    removed = 0
    for para in list(root):
        if para.tag != qname(HP_NS, "p"):
            continue
        if para.attrib.get("pageBreak") == "1" or para.attrib.get("columnBreak") == "1":
            continue
        if paragraph_text(para).strip() or has_visible_control(para):
            continue
        root.remove(para)
        removed += 1
    return removed


def replace_exact_run_with_equation(
    root: ET.Element,
    id_gen: IdGenerator,
    *,
    text: str,
    script: str,
    style: EquationStyle,
) -> int:
    changed = 0
    for run in root.findall(f".//{{{HP_NS}}}run"):
        text_elems = [child for child in list(run) if child.tag == qname(HP_NS, "t")]
        if len(text_elems) != 1 or (text_elems[0].text or "") != text:
            continue
        for child in list(run):
            run.remove(child)
        equation_run = make_equation_run(script, id_gen.next(), dict(run.attrib), style=style)
        for child in list(equation_run):
            run.append(child)
        changed += 1
    return changed


def replace_inline_formula(
    root: ET.Element,
    id_gen: IdGenerator,
    *,
    target: str,
    script: str,
    style: EquationStyle,
) -> int:
    changed = 0
    for para in root.findall(f".//{{{HP_NS}}}p"):
        runs = list(para)
        for index, run in enumerate(runs):
            if run.tag != qname(HP_NS, "run"):
                continue
            text_elems = [child for child in list(run) if child.tag == qname(HP_NS, "t")]
            if len(text_elems) != 1:
                continue
            text = text_elems[0].text or ""
            if target not in text:
                continue

            prefix, suffix = text.split(target, 1)
            new_runs: list[ET.Element] = []
            attrs = dict(run.attrib)
            if prefix:
                new_runs.append(make_text_run(prefix, attrs))
            new_runs.append(make_equation_run(script, id_gen.next(), attrs, style=style))
            if suffix:
                new_runs.append(make_text_run(suffix, attrs))

            para.remove(run)
            for offset, new_run in enumerate(new_runs):
                para.insert(index + offset, new_run)
            changed += 1
            break
    return changed


def replace_display_model_formula(
    root: ET.Element,
    id_gen: IdGenerator,
    *,
    style: EquationStyle,
) -> int:
    target_text = (
        "    v = 0.183 · (D_B/D_S)^0.99 · "
        "(ρ_S/ρ_B)^0.57 · exp(−0.416 · H)         "
        "(단위: v는 cm/s, H는 cm)"
    )
    script = (
        "v = 0.183 TIMES ( {D _{B}} over {D _{S}} ) ^{0.99} "
        "TIMES ( {rho _{S}} over {rho _{B}} ) ^{0.57} "
        "TIMES exp ( -0.416 TIMES H )"
    )

    for para_index, para in enumerate(list(root)):
        if para.tag != qname(HP_NS, "p"):
            continue
        if paragraph_text(para) != target_text:
            continue

        for child in list(para):
            if child.tag == qname(HP_NS, "run"):
                para.remove(child)

        para.append(make_text_run("    ", {"charPrIDRef": "13"}))
        para.append(make_equation_run(script, id_gen.next(), {"charPrIDRef": "20"}, style=style))

        unit_para = ET.Element(
            qname(HP_NS, "p"),
            {
                "id": id_gen.next(),
                "paraPrIDRef": "8",
                "styleIDRef": "0",
                "pageBreak": "0",
                "columnBreak": "0",
                "merged": "0",
            },
        )
        unit_para.append(make_text_run("(단위: v는 cm/s, H는 cm)", {"charPrIDRef": "13"}))
        root.insert(para_index + 1, unit_para)
        return 1
    return 0


def polish_section(xml_bytes: bytes) -> tuple[bytes, dict[str, int]]:
    register_namespaces_from_xml(xml_bytes)
    root = ET.fromstring(xml_bytes)
    id_gen = IdGenerator(root)
    style = EquationStyle(base_unit=1000, text_color="#000000", line_thickness=100)

    counts = {
        "removed_empty_paragraphs": remove_empty_top_level_paragraphs(root),
        "inline_equations": 0,
        "display_equations": 0,
    }

    counts["inline_equations"] += replace_exact_run_with_equation(
        root,
        id_gen,
        text="v = H / t",
        script="v = {H} over {t}",
        style=style,
    )
    counts["inline_equations"] += replace_inline_formula(
        root,
        id_gen,
        target="ln v = ln K + α ln(D_B/D_S) + β ln(ρ_S/ρ_B) − λH",
        script=(
            "ln v = ln K + alpha ln ( {D _{B}} over {D _{S}} ) "
            "+ beta ln ( {rho _{S}} over {rho _{B}} ) - lambda H"
        ),
        style=style,
    )
    counts["display_equations"] += replace_display_model_formula(root, id_gen, style=style)

    return ET.tostring(root, encoding="utf-8", xml_declaration=True), counts


def polish_hwpx(input_path: Path, output_path: Path) -> dict[str, int]:
    with zipfile.ZipFile(input_path, "r") as zf:
        section_xml = zf.read("Contents/section0.xml")

    new_section, counts = polish_section(section_xml)

    write_zip_with_updates(
        input_path,
        output_path,
        {
            "Contents/section0.xml": new_section,
        },
    )
    return counts


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("input", type=Path)
    parser.add_argument("output", type=Path)
    args = parser.parse_args()

    counts = polish_hwpx(args.input, args.output)
    for key, value in counts.items():
        print(f"{key}: {value}")
    print(args.output)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
