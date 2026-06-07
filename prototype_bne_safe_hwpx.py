#!/usr/bin/env python3
"""Conservative HWPX styling prototype for the BNE result report.

The goal is to test a final-report workflow without touching the source file.
This pass deliberately avoids adding new style/paragraph IDs to header.xml,
because Hancom is less forgiving when the package-level style tables change.
"""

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


def write_zip_with_updates(input_hwpx: Path, output_hwpx: Path, updates: dict[str, bytes]) -> None:
    output_hwpx.parent.mkdir(parents=True, exist_ok=True)
    with zipfile.ZipFile(input_hwpx, "r") as zin, zipfile.ZipFile(output_hwpx, "w") as zout:
        for name in zin.namelist():
            info = copy.copy(zin.getinfo(name))
            data = updates.get(name, zin.read(name))
            zout.writestr(info, data)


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
) -> str:
    pattern = re.compile(rf'(<hh:paraPr\b(?=[^>]*\bid="{re.escape(para_id)}")[\s\S]*?</hh:paraPr>)')

    def repl(match: re.Match[str]) -> str:
        block = match.group(1)
        if align is not None:
            block = re.sub(r'(<hh:align\b[^>]*horizontal=")[^"]*(")', rf'\g<1>{align}\2', block, count=1)
        if keep_with_next is not None:
            value = "1" if keep_with_next else "0"
            block = re.sub(r'keepWithNext="[^"]*"', f'keepWithNext="{value}"', block, count=1)
        if prev is not None:
            block = re.sub(r'(<hc:prev value=")[^"]*(" unit="HWPUNIT"/>)', rf'\g<1>{prev}\2', block)
        if next_ is not None:
            block = re.sub(r'(<hc:next value=")[^"]*(" unit="HWPUNIT"/>)', rf'\g<1>{next_}\2', block)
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

    # Existing style IDs only: Heading 1/2/3, body, caption, inline math.
    header = update_char_pr(header, "12", {"height": "1800", "textColor": "#1F4E79"})
    header = update_char_pr(header, "14", {"height": "1500", "textColor": "#245B8F"})
    header = update_char_pr(header, "15", {"height": "1250", "textColor": "#1F4D78"})
    header = update_char_pr(header, "13", {"height": "1080", "textColor": "#111111"})
    header = update_char_pr(header, "17", {"height": "950", "textColor": "#505A64"})
    header = update_char_pr(header, "20", {"height": "1080", "textColor": "#111111"})

    # Headings use paraPr 2 in the source, so tune that shared heading rhythm.
    header = update_para_pr(header, "2", align="LEFT", prev="1500", next_="700", line_spacing="112", keep_with_next=True)
    header = update_para_pr(header, "3", align="JUSTIFY", next_="450", line_spacing="145")
    header = update_para_pr(header, "5", next_="700", line_spacing="112")

    header = update_border_fill(header, "3", border_color="#B9C5D4", face_color="#E8EEF8")
    header = update_border_fill(header, "4", border_color="#D2D8E2")
    return header.encode("utf-8")


def paragraph_text(para: ET.Element) -> str:
    parts: list[str] = []
    for elem in para.iter():
        if elem.tag == qname(HP_NS, "t") and elem.text:
            parts.append(elem.text)
        elif elem.tag == qname(HP_NS, "script") and elem.text:
            parts.append(elem.text)
    return "".join(parts)


def has_visible_control(para: ET.Element) -> bool:
    return any(
        elem.tag in {qname(HP_NS, "pic"), qname(HP_NS, "tbl"), qname(HP_NS, "equation")}
        for elem in para.iter()
    )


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


def update_page_margins(root: ET.Element) -> bool:
    margin = root.find(f".//{{{HP_NS}}}pagePr/{{{HP_NS}}}margin")
    if margin is None:
        return False
    margin.set("left", "5600")
    margin.set("right", "5600")
    margin.set("top", "3300")
    margin.set("bottom", "3600")
    margin.set("header", "3000")
    margin.set("footer", "3000")
    return True


def replace_exact_run_with_equation(root: ET.Element, id_gen: IdGenerator, *, text: str, script: str, style: EquationStyle) -> int:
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


def replace_inline_formula(root: ET.Element, id_gen: IdGenerator, *, target: str, script: str, style: EquationStyle) -> int:
    changed = 0
    for para in root.findall(f".//{{{HP_NS}}}p"):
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
            new_runs.append(make_equation_run(script, id_gen.next(), attrs, style=style))
            if suffix:
                new_runs.append(make_text_run(suffix, attrs))
            para.remove(run)
            for offset, new_run in enumerate(new_runs):
                para.insert(index + offset, new_run)
            changed += 1
            break
    return changed


def replace_model_formula(root: ET.Element, id_gen: IdGenerator, *, style: EquationStyle) -> int:
    script = (
        "v = 0.183 TIMES ( {D _{B}} over {D _{S}} ) ^{0.99} "
        "TIMES ( {rho _{S}} over {rho _{B}} ) ^{0.57} "
        "TIMES exp ( -0.416 TIMES H )"
    )
    targets = [
        "    v = 0.183 · (D_B/D_S)^0.99 · (ρ_S/ρ_B)^0.57 · exp(−0.416 · H)         (단위: v는 cm/s, H는 cm)",
        "    v = 0.183 · (D_B/D_S)^0.99 · (ρ_S/ρ_B)^0.57 · exp(−0.416 · H)",
    ]
    for idx, para in enumerate(list(root)):
        if para.tag != qname(HP_NS, "p"):
            continue
        if paragraph_text(para) not in targets:
            continue
        if para.find(f".//{{{HP_NS}}}equation") is not None:
            continue
        for child in list(para):
            if child.tag == qname(HP_NS, "run"):
                para.remove(child)
        para.append(make_text_run("    ", {"charPrIDRef": "13"}))
        para.append(make_equation_run(script, id_gen.next(), {"charPrIDRef": "20"}, style=style))
        if idx + 1 < len(root) and "단위:" not in paragraph_text(list(root)[idx + 1]):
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
            root.insert(idx + 1, unit_para)
        return 1
    return 0


def style_section(section_xml: bytes) -> tuple[bytes, dict[str, int | bool]]:
    register_namespaces_from_xml(section_xml)
    root = ET.fromstring(section_xml)
    id_gen = IdGenerator(root)
    style = EquationStyle(base_unit=1000, text_color="#111111", line_thickness=100)

    counts: dict[str, int | bool] = {
        "page_margins": update_page_margins(root),
        "removed_empty_paragraphs": remove_empty_top_level_paragraphs(root),
        "equations": 0,
    }
    counts["equations"] += replace_exact_run_with_equation(root, id_gen, text="v = H / t", script="v = {H} over {t}", style=style)
    counts["equations"] += replace_inline_formula(
        root,
        id_gen,
        target="ln v = ln K + α ln(D_B/D_S) + β ln(ρ_S/ρ_B) − λH",
        script="ln v = ln K + alpha ln ( {D _{B}} over {D _{S}} ) + beta ln ( {rho _{S}} over {rho _{B}} ) - lambda H",
        style=style,
    )
    counts["equations"] += replace_model_formula(root, id_gen, style=style)
    return ET.tostring(root, encoding="utf-8", xml_declaration=True), counts


def build(input_hwpx: Path, output_hwpx: Path) -> dict[str, int | bool]:
    with zipfile.ZipFile(input_hwpx, "r") as zf:
        header = zf.read("Contents/header.xml")
        section = zf.read("Contents/section0.xml")

    new_header = style_header(header)
    new_section, counts = style_section(section)
    write_zip_with_updates(
        input_hwpx,
        output_hwpx,
        {
            "Contents/header.xml": new_header,
            "Contents/section0.xml": new_section,
        },
    )
    return counts


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("input", type=Path)
    parser.add_argument("output", type=Path)
    args = parser.parse_args()
    counts = build(args.input, args.output)
    for key, value in counts.items():
        print(f"{key}: {value}")
    print(args.output)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
