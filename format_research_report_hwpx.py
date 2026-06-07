#!/usr/bin/env python3
"""Format a converted HWPX research report without rewriting prose."""

from __future__ import annotations

import argparse
import copy
import re
import sys
import zipfile
from pathlib import Path
import xml.etree.ElementTree as ET

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from hwpx_equation_tool import (  # noqa: E402
    EquationStyle,
    HP_NS,
    IdGenerator,
    make_equation_run,
    make_text_run,
    qname,
    register_namespaces_from_xml,
)


SCRIPT_REFS = {"headersc", "sourcesc"}
SCRIPT_PATH_PREFIX = "Scripts/"


def update_attrs(tag_xml: str, attrs: dict[str, str]) -> str:
    for key, value in attrs.items():
        tag_xml = re.sub(rf'{re.escape(key)}="[^"]*"', f'{key}="{value}"', tag_xml)
    return tag_xml


def update_char_pr(header: str, char_id: str, attrs: dict[str, str]) -> str:
    pattern = re.compile(rf'(<hh:charPr\b(?=[^>]*\bid="{re.escape(char_id)}")[\s\S]*?</hh:charPr>)')

    def repl(match: re.Match[str]) -> str:
        return update_attrs(match.group(1), attrs)

    return pattern.sub(repl, header, count=1)


def update_para_pr(
    header: str,
    para_id: str,
    *,
    align: str | None = None,
    prev: str | None = None,
    next_: str | None = None,
    line_spacing: str | None = None,
    keep_with_next: bool | None = None,
    left: str | None = None,
    right: str | None = None,
    indent: str | None = None,
) -> str:
    pattern = re.compile(rf'(<hh:paraPr\b(?=[^>]*\bid="{re.escape(para_id)}")[\s\S]*?</hh:paraPr>)')

    def repl(match: re.Match[str]) -> str:
        block = match.group(1)
        if align is not None:
            block = re.sub(r'(<hh:align\b[^>]*horizontal=")[^"]*(")', rf'\g<1>{align}\2', block, count=1)
        if keep_with_next is not None:
            value = "1" if keep_with_next else "0"
            block = re.sub(r'keepWithNext="[^"]*"', f'keepWithNext="{value}"', block, count=1)
        replacements = {
            "prev": prev,
            "next": next_,
            "left": left,
            "right": right,
            "intent": indent,
        }
        for name, value in replacements.items():
            if value is not None:
                block = re.sub(rf'(<hc:{name} value=")[^"]*(" unit="HWPUNIT"/>)', rf'\g<1>{value}\2', block)
        if line_spacing is not None:
            block = re.sub(r'(<hh:lineSpacing type="PERCENT" value=")[^"]*(" unit="HWPUNIT"/>)', rf'\g<1>{line_spacing}\2', block)
        return block

    return pattern.sub(repl, header, count=1)


def update_border_fill(header: str, fill_id: str, *, border_color: str, face_color: str | None = None) -> str:
    pattern = re.compile(rf'(<hh:borderFill\b(?=[^>]*\bid="{re.escape(fill_id)}")[\s\S]*?</hh:borderFill>)')

    def repl(match: re.Match[str]) -> str:
        block = match.group(1)
        block = re.sub(r'(<hh:(?:leftBorder|rightBorder|topBorder|bottomBorder)\b[^>]*color=")[^"]*(")', rf'\g<1>{border_color}\2', block)
        if face_color is not None:
            block = re.sub(r'(<hc:winBrush\b[^>]*faceColor=")[^"]*(")', rf'\g<1>{face_color}\2', block)
        return block

    return pattern.sub(repl, header, count=1)


def style_header(header_xml: bytes) -> bytes:
    header = header_xml.decode("utf-8")

    # Headings: closer to the provided physics example, clean black hierarchy.
    for char_id, attrs in {
        "36": {"height": "1550", "textColor": "#111111"},
        "37": {"height": "1250", "textColor": "#111111"},
        "44": {"height": "1200", "textColor": "#111111"},
        "55": {"height": "1150", "textColor": "#222222"},
        "56": {"height": "1500", "textColor": "#111111"},
        "57": {"height": "1250", "textColor": "#111111"},
    }.items():
        header = update_char_pr(header, char_id, attrs)

    # Body and table text: reduce visual noise, keep readable density.
    for char_id in ["45", "49", "52", "53", "54", "61", "62", "63", "67", "68"]:
        header = update_char_pr(header, char_id, {"height": "1050", "textColor": "#111111"})
    for char_id in ["51"]:
        header = update_char_pr(header, char_id, {"height": "950", "textColor": "#333333"})

    # Paragraph rhythm.
    for para_id in ["47", "48", "49", "59", "63"]:
        header = update_para_pr(header, para_id, align="JUSTIFY", prev="0", next_="450", line_spacing="155")
    for para_id in ["34"]:
        header = update_para_pr(header, para_id, align="LEFT", prev="1600", next_="850", line_spacing="120", keep_with_next=True, indent="0", left="0")
    for para_id in ["35", "38", "46"]:
        header = update_para_pr(header, para_id, align="LEFT", prev="1100", next_="550", line_spacing="125", keep_with_next=True, indent="0", left="0")
    for para_id in ["36", "33"]:
        header = update_para_pr(header, para_id, align="JUSTIFY", prev="250", next_="250", line_spacing="155")
    for para_id in ["51"]:
        header = update_para_pr(header, para_id, align="CENTER", prev="150", next_="800", line_spacing="115")
    for para_id in ["55"]:
        header = update_para_pr(header, para_id, align="CENTER", prev="500", next_="500", line_spacing="130")

    # Softer, report-like table lines.
    for fill_id in ["3", "5", "6", "8", "10"]:
        header = update_border_fill(header, fill_id, border_color="#8E8E8E")
    header = update_border_fill(header, "9", border_color="#8E8E8E", face_color="#EDF1F7")
    return header.encode("utf-8")


def paragraph_text(para: ET.Element) -> str:
    return "".join(
        elem.text or ""
        for elem in para.iter()
        if elem.tag in {qname(HP_NS, "t"), qname(HP_NS, "script")}
    )


def has_visible_control(para: ET.Element) -> bool:
    return any(
        elem.tag in {qname(HP_NS, "pic"), qname(HP_NS, "tbl"), qname(HP_NS, "equation")}
        for elem in para.iter()
    )


def set_run_char_pr(para: ET.Element, char_id: str) -> None:
    for run in para.findall(f"./{{{HP_NS}}}run"):
        run.set("charPrIDRef", char_id)


def classify_paragraphs(root: ET.Element) -> int:
    changed = 0
    for para in root.findall(f"./{{{HP_NS}}}p"):
        text = paragraph_text(para).strip()
        if not text:
            continue
        old = dict(para.attrib)
        if re.match(r"^\d+\.\s", text):
            para.set("paraPrIDRef", "34")
            para.set("styleIDRef", "44")
            set_run_char_pr(para, "36")
        elif re.match(r"^\d+\.\d+(?:\.\d+)?\s", text):
            para.set("paraPrIDRef", "46")
            para.set("styleIDRef", "49")
            set_run_char_pr(para, "44")
        elif re.match(r"^[가-힣]\.\s*", text):
            para.set("paraPrIDRef", "35")
            para.set("styleIDRef", "45")
            set_run_char_pr(para, "37")
        elif text.startswith("Figure ") or text.startswith("표 "):
            para.set("paraPrIDRef", "51")
            para.set("styleIDRef", "0")
            set_run_char_pr(para, "51")
        if old != para.attrib:
            changed += 1
    return changed


def trim_duplicate_empty_paragraphs(root: ET.Element, *, preserve_first: int = 12) -> int:
    removed = 0
    previous_empty = False
    for index, para in list(enumerate(list(root))):
        if para.tag != qname(HP_NS, "p"):
            previous_empty = False
            continue
        if index < preserve_first:
            previous_empty = False
            continue
        empty = not paragraph_text(para).strip() and not has_visible_control(para)
        if empty and previous_empty and para.attrib.get("pageBreak") != "1" and para.attrib.get("columnBreak") != "1":
            root.remove(para)
            removed += 1
            continue
        previous_empty = empty
    return removed


def update_page_margins(root: ET.Element) -> bool:
    margin = root.find(f".//{{{HP_NS}}}pagePr/{{{HP_NS}}}margin")
    if margin is None:
        return False
    # Keep the report-like side margins, slightly relax top/bottom like the references.
    margin.set("left", "5669")
    margin.set("right", "5669")
    margin.set("top", "4251")
    margin.set("bottom", "4251")
    margin.set("header", "2834")
    margin.set("footer", "2834")
    return True


def replace_inline_formula(
    para: ET.Element,
    id_gen: IdGenerator,
    *,
    target: str,
    script: str,
    style: EquationStyle,
    char_id: str = "45",
) -> int:
    for index, run in enumerate(list(para)):
        if run.tag != qname(HP_NS, "run"):
            continue
        text_elems = [child for child in list(run) if child.tag == qname(HP_NS, "t")]
        if len(text_elems) != 1:
            continue
        text = text_elems[0].text or ""
        if target not in text:
            continue
        prefix, suffix = text.split(target, 1)
        attrs = dict(run.attrib)
        new_runs: list[ET.Element] = []
        if prefix:
            new_runs.append(make_text_run(prefix, attrs))
        new_runs.append(make_equation_run(script, id_gen.next(), {"charPrIDRef": char_id}, style=style))
        if suffix:
            new_runs.append(make_text_run(suffix, attrs))
        para.remove(run)
        for offset, new_run in enumerate(new_runs):
            para.insert(index + offset, new_run)
        return 1
    return 0


def replace_para_with_equation(para: ET.Element, id_gen: IdGenerator, *, script: str, style: EquationStyle) -> None:
    for child in list(para):
        if child.tag == qname(HP_NS, "run"):
            para.remove(child)
    para.set("paraPrIDRef", "55")
    para.set("styleIDRef", "0")
    para.append(make_equation_run(script, id_gen.next(), {"charPrIDRef": "54"}, style=style))


def replace_gamma_paragraph(root: ET.Element, id_gen: IdGenerator, *, style: EquationStyle) -> int:
    target = "Γ=aω2g\\Gamma = \\frac{a\\omega^2}{g}Γ=gaω2\u200b"
    for index, para in enumerate(list(root)):
        text = paragraph_text(para)
        if target not in text:
            continue
        before, after = text.split(target, 1)
        split_marker = "본 연구에서는 "
        first_after = after
        second_text = ""
        if split_marker in after:
            first_after, rest = after.split(split_marker, 1)
            second_text = split_marker + rest

        for child in list(para):
            if child.tag == qname(HP_NS, "run"):
                para.remove(child)
        para.set("paraPrIDRef", "49")
        para.set("styleIDRef", "0")
        para.append(make_text_run(before, {"charPrIDRef": "45"}))
        para.append(make_equation_run("Gamma = {a omega ^{2}} over {g}", id_gen.next(), {"charPrIDRef": "54"}, style=style))
        if first_after:
            para.append(make_text_run(first_after, {"charPrIDRef": "45"}))

        if second_text:
            second_para = ET.Element(qname(HP_NS, "p"), dict(para.attrib))
            second_para.set("id", id_gen.next())
            second_para.append(make_text_run(second_text, {"charPrIDRef": "45"}))
            root.insert(index + 1, second_para)
        return 1
    return 0


def equation_pass(root: ET.Element) -> int:
    id_gen = IdGenerator(root)
    style = EquationStyle(base_unit=1050, text_color="#111111", line_thickness=100)
    changed = 0

    changed += replace_gamma_paragraph(root, id_gen, style=style)

    for para in root.findall(f"./{{{HP_NS}}}p"):
        text = paragraph_text(para).strip()
        if text == "v=Htarrivalv = \\frac{H}{t_{\\text{arrival}}}v=tarrival\u200bH\u200b":
            replace_para_with_equation(para, id_gen, script="v = {H} over {t _{arrival}}", style=style)
            changed += 1
        elif text == "v = 0.183 · (D_B/D_S)^0.99 · (ρ_S/ρ_B)^0.57 · exp(−0.416 · H)":
            replace_para_with_equation(
                para,
                id_gen,
                script="v = 0.183 TIMES ( {D _{B}} over {D _{S}} ) ^{0.99} TIMES ( {rho _{S}} over {rho _{B}} ) ^{0.57} TIMES exp ( -0.416 TIMES H )",
                style=style,
            )
            changed += 1
        else:
            changed += replace_inline_formula(para, id_gen, target="v = H / t", script="v = {H} over {t}", style=style)
            changed += replace_inline_formula(
                para,
                id_gen,
                target="ln v = ln K + α ln(D_B/D_S) + β ln(ρ_S/ρ_B) − λH",
                script="ln v = ln K + alpha ln ( {D _{B}} over {D _{S}} ) + beta ln ( {rho _{S}} over {rho _{B}} ) - lambda H",
                style=style,
            )
    return changed


def strip_script_refs(content_hpf: bytes) -> bytes:
    text = content_hpf.decode("utf-8")
    text = re.sub(r'<opf:item\b(?=[^>]*href="Scripts/[^"]+")[^>]*/>', "", text)
    for ref in SCRIPT_REFS:
        text = re.sub(rf'<opf:itemref\b(?=[^>]*idref="{ref}")[^>]*/>', "", text)
    return text.encode("utf-8")


def style_section(section_xml: bytes) -> tuple[bytes, dict[str, int | bool]]:
    register_namespaces_from_xml(section_xml)
    root = ET.fromstring(section_xml)
    counts: dict[str, int | bool] = {}
    counts["page_margins"] = update_page_margins(root)
    counts["classified_paragraphs"] = classify_paragraphs(root)
    counts["removed_empty_paragraphs"] = trim_duplicate_empty_paragraphs(root)
    counts["equations"] = equation_pass(root)
    return ET.tostring(root, encoding="utf-8", xml_declaration=True), counts


def build(input_hwpx: Path, output_hwpx: Path, *, remove_scripts: bool = True) -> dict[str, int | bool]:
    with zipfile.ZipFile(input_hwpx, "r") as zf:
        header = zf.read("Contents/header.xml")
        section = zf.read("Contents/section0.xml")
        content_hpf = zf.read("Contents/content.hpf")

    new_header = style_header(header)
    new_section, counts = style_section(section)
    new_content_hpf = strip_script_refs(content_hpf) if remove_scripts else content_hpf

    updates = {
        "Contents/header.xml": new_header,
        "Contents/section0.xml": new_section,
        "Contents/content.hpf": new_content_hpf,
    }

    output_hwpx.parent.mkdir(parents=True, exist_ok=True)
    with zipfile.ZipFile(input_hwpx, "r") as zin, zipfile.ZipFile(output_hwpx, "w") as zout:
        for name in zin.namelist():
            if remove_scripts and name.startswith(SCRIPT_PATH_PREFIX):
                continue
            info = copy.copy(zin.getinfo(name))
            data = updates.get(name, zin.read(name))
            zout.writestr(info, data)

    counts["removed_scripts"] = remove_scripts
    return counts


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("input", type=Path)
    parser.add_argument("output", type=Path)
    parser.add_argument("--keep-scripts", action="store_true")
    args = parser.parse_args()
    counts = build(args.input, args.output, remove_scripts=not args.keep_scripts)
    for key, value in counts.items():
        print(f"{key}: {value}")
    print(args.output)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
