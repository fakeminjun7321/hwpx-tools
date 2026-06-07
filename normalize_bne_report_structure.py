#!/usr/bin/env python3
from __future__ import annotations

import argparse
import re
import sys
import xml.etree.ElementTree as ET
import zipfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from hwpx_equation_tool import (  # noqa: E402
    EquationStyle,
    register_namespaces_from_xml,
    replace_placeholders_in_section,
    write_zip_with_updates,
)

HP_NS = "http://www.hancom.co.kr/hwpml/2011/paragraph"
HH_NS = "http://www.hancom.co.kr/hwpml/2011/head"
HP = f"{{{HP_NS}}}"
HH = f"{{{HH_NS}}}"


MAJOR_PARA_PR = "34"
MAJOR_STYLE = "44"
MAJOR_CHAR = "36"

SUB_PARA_PR = "35"
SUB_STYLE = "45"
SUB_MARK_CHAR = "37"
SUB_TITLE_CHAR = "62"

BODY_PARA_PR = "46"
BODY_STYLE = "0"
BODY_CHAR = "63"

ITEM_PARA_PR = "36"
ITEM_STYLE = "16"
ITEM_MARK_CHAR = "4"
ITEM_BODY_CHAR = "66"

VISIBLE_TABLE_IDS = {"1084031645", "1084031646", "1084031654"}

FORMULA_REPLACEMENTS = [
    (
        "ln v = ln K + α ln(D_B/D_S) + β ln(ρ_S/ρ_B) − λH",
        "ln v=ln K+alpha ln( {D _{B}} over {D _{S}} )+beta ln( {rho _{S}} over {rho _{B}} )-lambda H",
    ),
    ("v = H / t", "v={H} over {t}"),
    ("(D_B/D_S)^α", "( {D _{B}} over {D _{S}} ) ^{alpha}"),
    ("(ρ_S/ρ_B)^β", "( {rho _{S}} over {rho _{B}} ) ^{beta}"),
    ("exp(−λH)", "exp(-lambda H)"),
    ("e^{-λH}", "e ^{-lambda H}"),
    ("α = +0.99", "alpha = +0.99"),
    ("β = +0.57", "beta = +0.57"),
    ("λ = +0.42 cm⁻¹", "lambda = +0.42cm ^{-1}"),
    ("α = 1.52 ± 1.62", "alpha = 1.52 +- 1.62"),
    ("β = -0.28 ± 1.38", "beta = -0.28 +- 1.38"),
    ("λ = −0.009 cm⁻¹", "lambda = -0.009cm ^{-1}"),
    ("λ = 0.388 ± 0.217 cm⁻¹", "lambda = 0.388 +- 0.217cm ^{-1}"),
]


def text_of(paragraph: ET.Element) -> str:
    return "".join(t.text or "" for t in paragraph.iter(f"{HP}t")).replace("\u200b", "")


def direct_paragraphs(root: ET.Element) -> list[ET.Element]:
    return [child for child in list(root) if child.tag == f"{HP}p"]


def clear_runs(paragraph: ET.Element) -> None:
    for child in list(paragraph):
        if child.tag in {f"{HP}run", f"{HP}linesegarray"}:
            paragraph.remove(child)


def append_text_run(paragraph: ET.Element, text: str, char_pr: str) -> None:
    run = ET.SubElement(paragraph, f"{HP}run", {"charPrIDRef": char_pr})
    t = ET.SubElement(run, f"{HP}t")
    t.text = text


def set_plain_paragraph(paragraph: ET.Element, text: str, para_pr: str, style: str, char_pr: str) -> None:
    paragraph.set("paraPrIDRef", para_pr)
    paragraph.set("styleIDRef", style)
    clear_runs(paragraph)
    append_text_run(paragraph, text, char_pr)


def set_major_heading(paragraph: ET.Element) -> None:
    text = normalize_spaces(text_of(paragraph).strip())
    set_plain_paragraph(paragraph, text, MAJOR_PARA_PR, MAJOR_STYLE, MAJOR_CHAR)


def set_sub_heading(paragraph: ET.Element, replacement: str | None = None) -> None:
    text = normalize_spaces((replacement or text_of(paragraph)).strip())
    match = re.match(r"^([가-힣]\.)\s*(.*)$", text)
    paragraph.set("paraPrIDRef", SUB_PARA_PR)
    paragraph.set("styleIDRef", SUB_STYLE)
    clear_runs(paragraph)
    if match:
        append_text_run(paragraph, match.group(1) + " ", SUB_MARK_CHAR)
        append_text_run(paragraph, match.group(2), SUB_TITLE_CHAR)
    else:
        append_text_run(paragraph, text, SUB_TITLE_CHAR)


def set_body(paragraph: ET.Element) -> None:
    paragraph.set("paraPrIDRef", BODY_PARA_PR)
    paragraph.set("styleIDRef", BODY_STYLE)
    for run in paragraph.findall(f"{HP}run"):
        if run.find(f"{HP}equation") is None:
            run.set("charPrIDRef", BODY_CHAR)


def set_item(paragraph: ET.Element) -> None:
    text = normalize_spaces(text_of(paragraph).strip())
    match = re.match(r"^(\d+\))\s*(.*)$", text)
    paragraph.set("paraPrIDRef", ITEM_PARA_PR)
    paragraph.set("styleIDRef", ITEM_STYLE)
    clear_runs(paragraph)
    if match:
        append_text_run(paragraph, match.group(1) + " ", ITEM_MARK_CHAR)
        append_text_run(paragraph, match.group(2), ITEM_BODY_CHAR)
    else:
        append_text_run(paragraph, text, ITEM_BODY_CHAR)


def normalize_spaces(text: str) -> str:
    text = re.sub(r"([가-힣A-Za-z0-9)])\.([가-힣A-Za-z(])", r"\1. \2", text)
    text = re.sub(r"([가-힣A-Za-z0-9)])\?([가-힣A-Za-z(])", r"\1? \2", text)
    text = re.sub(r"([가-힣A-Za-z0-9)])!([가-힣A-Za-z(])", r"\1! \2", text)
    text = re.sub(r"^([가-힣]\.)\s{2,}", r"\1 ", text)
    text = re.sub(r"^(\d+\))\s{2,}", r"\1 ", text)
    text = re.sub(r"\s{2,}", " ", text)
    return text.strip()


def normalize_text_runs(paragraph: ET.Element) -> None:
    for t in paragraph.iter(f"{HP}t"):
        if t.text:
            leading = re.match(r"^\s*", t.text).group(0)
            trailing = re.search(r"\s*$", t.text).group(0)
            core_start = len(leading)
            core_end = len(t.text) - len(trailing)
            core = t.text[core_start:core_end]
            if core:
                t.text = leading + normalize_spaces(core) + trailing


def mark_formula_placeholders(root: ET.Element, changes: list[str]) -> None:
    counts: dict[str, int] = {}
    for t in root.iter(f"{HP}t"):
        if not t.text:
            continue
        text = t.text
        for visible_text, script in FORMULA_REPLACEMENTS:
            if visible_text not in text:
                continue
            placeholder = f"{{{{EQ:{script}}}}}"
            hit_count = text.count(visible_text)
            text = text.replace(visible_text, placeholder)
            counts[visible_text] = counts.get(visible_text, 0) + hit_count
        t.text = text

    for visible_text, count in counts.items():
        changes.append(f"formula text -> equation placeholder: {visible_text} ({count})")


def normalize_equation_scripts(root: ET.Element, changes: list[str]) -> None:
    changed = 0
    for script in root.iter(f"{HP}script"):
        if script.text is None:
            continue
        before = script.text
        after = before.replace("−", "-")
        after = re.sub(r"\s{2,}", " ", after)
        after = re.sub(r"\{\s*-\s*", "{-", after)
        after = re.sub(r"\s+}", "}", after)
        after = re.sub(r"\s+_", " _", after)
        if after != before:
            script.text = after
            changed += 1
    if changed:
        changes.append(f"equation script punctuation/spacing normalized: {changed}")


def make_section_updates(xml_bytes: bytes) -> tuple[bytes, list[str]]:
    register_namespaces_from_xml(xml_bytes)
    root = ET.fromstring(xml_bytes)
    paragraphs = direct_paragraphs(root)
    changes: list[str] = []

    for table in root.iter(f"{HP}tbl"):
        table_id = table.attrib.get("id")
        if table_id not in VISIBLE_TABLE_IDS:
            continue
        table.set("borderFillIDRef", "8")
        for row_index, row in enumerate(table.findall(f"{HP}tr")):
            border_id = "9" if row_index == 0 else "10"
            for cell in row.findall(f"{HP}tc"):
                cell.set("borderFillIDRef", border_id)
        changes.append(f"table {table_id}: visible grid border")

    # Major headings: match the visible 1/2/3/4/5 chapter style throughout.
    for idx, paragraph in enumerate(paragraphs):
        text = text_of(paragraph).strip()
        if re.match(r"^[1-9]\.\s+", text):
            before = (paragraph.attrib.get("paraPrIDRef"), paragraph.attrib.get("styleIDRef"))
            set_major_heading(paragraph)
            after = (paragraph.attrib.get("paraPrIDRef"), paragraph.attrib.get("styleIDRef"))
            if before != after:
                changes.append(f"P{idx}: major heading style {before}->{after}")

    # Theory section: fix repeated Korean heading letters while keeping each
    # heading's topic text intact, except the duplicated final heading whose
    # following paragraphs are clearly the literature review.
    theory_heading_replacements = {
        "마. 얀센 효과": "바. 얀센 효과",
        "마. 진동 매개변수와 BNE 발현 영역": "사. 진동 매개변수와 BNE 발현 영역",
    }
    seen_vibration_heading = False
    for idx, paragraph in enumerate(paragraphs):
        text = normalize_spaces(text_of(paragraph).strip())
        if not re.match(r"^[가-힣]\.", text):
            continue
        replacement = theory_heading_replacements.get(text)
        if text == "마. 진동 매개변수와 BNE 발현 영역":
            if seen_vibration_heading:
                replacement = "아. 선행 연구 검토"
            seen_vibration_heading = True
        before = text
        set_sub_heading(paragraph, replacement)
        after = normalize_spaces(text_of(paragraph).strip())
        if before != after or paragraph.attrib.get("paraPrIDRef") != SUB_PARA_PR:
            changes.append(f"P{idx}: subheading '{before}' -> '{after}'")

    for idx, paragraph in enumerate(paragraphs):
        text = text_of(paragraph).strip()
        if re.match(r"^\d+\)\s*", text):
            before = text
            set_item(paragraph)
            after = text_of(paragraph).strip()
            if before != after:
                changes.append(f"P{idx}: item spacing normalized")

    # Sections 6 and 7 body paragraphs were imported with default body style.
    in_tail_sections = False
    for idx, paragraph in enumerate(paragraphs):
        text = text_of(paragraph).strip()
        if text.startswith("6. ") or text.startswith("7. "):
            in_tail_sections = True
            continue
        if text.startswith("<참고 문헌>"):
            in_tail_sections = False
        if in_tail_sections and text and not re.match(r"^[가-힣]\.", text):
            set_body(paragraph)
            changes.append(f"P{idx}: tail-section body style normalized")

    for idx, paragraph in enumerate(paragraphs):
        before = text_of(paragraph)
        normalize_text_runs(paragraph)
        after = text_of(paragraph)
        if before != after:
            changes.append(f"P{idx}: sentence spacing normalized")

    mark_formula_placeholders(root, changes)
    staged_xml = ET.tostring(root, encoding="utf-8", xml_declaration=True)
    staged_xml, equation_count = replace_placeholders_in_section(
        staged_xml,
        style=EquationStyle(base_unit=1050, line_thickness=100),
    )
    if equation_count:
        changes.append(f"formula placeholders converted to equation objects: {equation_count}")

    root = ET.fromstring(staged_xml)
    normalize_equation_scripts(root, changes)
    staged_xml = ET.tostring(root, encoding="utf-8", xml_declaration=True)

    return staged_xml, changes


def make_header_updates(xml_bytes: bytes) -> bytes:
    register_namespaces_from_xml(xml_bytes)
    root = ET.fromstring(xml_bytes)
    for para_pr in root.iter(f"{HH}paraPr"):
        if para_pr.attrib.get("id") in {"29", "33", "34", "35", "36", "38", "40", "46", "47", "55", "56", "57"}:
            align = para_pr.find(f"{HH}align")
            if align is not None:
                align.set("horizontal", "LEFT")
    return ET.tostring(root, encoding="utf-8", xml_declaration=True)


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("input", type=Path)
    parser.add_argument("output", type=Path)
    parser.add_argument("--report", type=Path, default=None)
    args = parser.parse_args()

    with zipfile.ZipFile(args.input, "r") as zf:
        section = zf.read("Contents/section0.xml")
        header = zf.read("Contents/header.xml")

    new_section, changes = make_section_updates(section)
    new_header = make_header_updates(header)
    write_zip_with_updates(
        args.input,
        args.output,
        {"Contents/section0.xml": new_section, "Contents/header.xml": new_header},
    )

    if args.report:
        args.report.parent.mkdir(parents=True, exist_ok=True)
        args.report.write_text("\n".join(changes) + "\n", encoding="utf-8")
    print(f"Wrote normalized HWPX: {args.output}")
    print(f"Structure/style changes: {len(changes)}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
