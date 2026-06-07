#!/usr/bin/env python3
"""Visibly polish the BNE research-report HWPX without changing prose."""

from __future__ import annotations

import argparse
import copy
import html
import re
import zipfile
from pathlib import Path


def _replace_block(xml: str, tag: str, elem_id: str, edit) -> str:
    pattern = re.compile(rf'(<hh:{tag}\b(?=[^>]*\bid="{re.escape(elem_id)}")[\s\S]*?</hh:{tag}>)')

    def repl(match: re.Match[str]) -> str:
        return edit(match.group(1))

    return pattern.sub(repl, xml, count=1)


def _set_attrs(tag_xml: str, attrs: dict[str, str]) -> str:
    for key, value in attrs.items():
        tag_xml = re.sub(rf'{re.escape(key)}="[^"]*"', f'{key}="{value}"', tag_xml)
    return tag_xml


def _ensure_bold(char_pr: str) -> str:
    if "<hh:bold" in char_pr:
        return char_pr
    insert = char_pr.find("<hh:underline")
    if insert == -1:
        insert = char_pr.rfind("</hh:charPr>")
    return char_pr[:insert] + "<hh:bold/>" + char_pr[insert:]


def _style_char(xml: str, char_id: str, *, height: str, color: str, bold: bool | None = None) -> str:
    def edit(block: str) -> str:
        block = _set_attrs(block, {"height": height, "textColor": color})
        if bold:
            block = _ensure_bold(block)
        return block

    return _replace_block(xml, "charPr", char_id, edit)


def _style_para(
    xml: str,
    para_id: str,
    *,
    align: str | None = None,
    prev: str | None = None,
    next_: str | None = None,
    line: str | None = None,
    border_fill: str | None = None,
    offsets: tuple[str, str, str, str] | None = None,
    keep: bool | None = None,
    left: str | None = None,
    right: str | None = None,
    indent: str | None = None,
) -> str:
    def edit(block: str) -> str:
        if align is not None:
            block = re.sub(r'(<hh:align\b[^>]*horizontal=")[^"]*(")', rf'\g<1>{align}\2', block, count=1)
        if keep is not None:
            block = re.sub(r'keepWithNext="[^"]*"', f'keepWithNext="{1 if keep else 0}"', block, count=1)
        for name, value in {
            "prev": prev,
            "next": next_,
            "left": left,
            "right": right,
            "intent": indent,
        }.items():
            if value is not None:
                block = re.sub(rf'(<hc:{name} value=")[^"]*(" unit="HWPUNIT"/>)', rf'\g<1>{value}\2', block)
        if line is not None:
            block = re.sub(r'(<hh:lineSpacing type="PERCENT" value=")[^"]*(" unit="HWPUNIT"/>)', rf'\g<1>{line}\2', block)
        if border_fill is not None:
            block = re.sub(r'(<hh:border\b[^>]*borderFillIDRef=")[^"]*(")', rf'\g<1>{border_fill}\2', block, count=1)
        if offsets is not None:
            left_o, right_o, top_o, bottom_o = offsets
            block = re.sub(r'offsetLeft="[^"]*"', f'offsetLeft="{left_o}"', block, count=1)
            block = re.sub(r'offsetRight="[^"]*"', f'offsetRight="{right_o}"', block, count=1)
            block = re.sub(r'offsetTop="[^"]*"', f'offsetTop="{top_o}"', block, count=1)
            block = re.sub(r'offsetBottom="[^"]*"', f'offsetBottom="{bottom_o}"', block, count=1)
        return block

    return _replace_block(xml, "paraPr", para_id, edit)


def _add_visible_border_fills(xml: str) -> str:
    if '<hh:borderFill id="12"' in xml:
        return xml

    fills = """
<hh:borderFill id="12" threeD="0" shadow="0" centerLine="NONE" breakCellSeparateLine="0"><hh:slash type="NONE" Crooked="0" isCounter="0"/><hh:backSlash type="NONE" Crooked="0" isCounter="0"/><hh:leftBorder type="SOLID" width="0.5 mm" color="#1F4E79"/><hh:rightBorder type="NONE" width="0.1 mm" color="#C9D6E2"/><hh:topBorder type="SOLID" width="0.12 mm" color="#C9D6E2"/><hh:bottomBorder type="SOLID" width="0.12 mm" color="#C9D6E2"/><hh:diagonal type="SOLID" width="0.1 mm" color="#000000"/><hc:fillBrush><hc:winBrush faceColor="#EEF5FA" hatchColor="#000000" alpha="0"/></hc:fillBrush></hh:borderFill>
<hh:borderFill id="13" threeD="0" shadow="0" centerLine="NONE" breakCellSeparateLine="0"><hh:slash type="NONE" Crooked="0" isCounter="0"/><hh:backSlash type="NONE" Crooked="0" isCounter="0"/><hh:leftBorder type="SOLID" width="0.22 mm" color="#6C8EA4"/><hh:rightBorder type="NONE" width="0.1 mm" color="#D9E2EA"/><hh:topBorder type="NONE" width="0.1 mm" color="#D9E2EA"/><hh:bottomBorder type="SOLID" width="0.1 mm" color="#D9E2EA"/><hh:diagonal type="SOLID" width="0.1 mm" color="#000000"/><hc:fillBrush><hc:winBrush faceColor="#F8FBFD" hatchColor="#000000" alpha="0"/></hc:fillBrush></hh:borderFill>
<hh:borderFill id="14" threeD="0" shadow="0" centerLine="NONE" breakCellSeparateLine="0"><hh:slash type="NONE" Crooked="0" isCounter="0"/><hh:backSlash type="NONE" Crooked="0" isCounter="0"/><hh:leftBorder type="SOLID" width="0.1 mm" color="#C6CDD5"/><hh:rightBorder type="SOLID" width="0.1 mm" color="#C6CDD5"/><hh:topBorder type="SOLID" width="0.1 mm" color="#C6CDD5"/><hh:bottomBorder type="SOLID" width="0.1 mm" color="#C6CDD5"/><hh:diagonal type="SOLID" width="0.1 mm" color="#C6CDD5"/><hc:fillBrush><hc:winBrush faceColor="#FFFFFF" hatchColor="#000000" alpha="0"/></hc:fillBrush></hh:borderFill>"""
    xml = xml.replace("</hh:borderFills>", fills + "</hh:borderFills>", 1)
    xml = re.sub(
        r'(<hh:borderFills\b[^>]*itemCnt=")(\d+)(")',
        lambda m: f"{m.group(1)}{int(m.group(2)) + 3}{m.group(3)}",
        xml,
        count=1,
    )
    return xml


def _style_border_fill(xml: str, fill_id: str, *, border: str | None = None, face: str | None = None) -> str:
    def edit(block: str) -> str:
        if border is not None:
            block = re.sub(r'(<hh:(?:leftBorder|rightBorder|topBorder|bottomBorder)\b[^>]*color=")[^"]*(")', rf'\g<1>{border}\2', block)
        if face is not None:
            block = re.sub(r'(<hc:winBrush\b[^>]*faceColor=")[^"]*(")', rf'\g<1>{face}\2', block)
        return block

    return _replace_block(xml, "borderFill", fill_id, edit)


def style_header(header_xml: bytes) -> bytes:
    xml = header_xml.decode("utf-8")
    xml = _add_visible_border_fills(xml)

    for char_id, height, color, bold in [
        ("36", "1650", "#153F5C", True),
        ("37", "1320", "#1F4E79", True),
        ("44", "1240", "#1F4E79", True),
        ("45", "1060", "#111111", None),
        ("49", "1020", "#111111", None),
        ("52", "980", "#111111", None),
        ("53", "980", "#111111", None),
        ("54", "980", "#111111", None),
        ("60", "1060", "#111111", None),
        ("61", "1060", "#111111", None),
        ("62", "1060", "#111111", None),
        ("63", "1060", "#111111", None),
        ("67", "1060", "#111111", None),
        ("68", "1060", "#111111", None),
        ("69", "1000", "#153F5C", True),
    ]:
        xml = _style_char(xml, char_id, height=height, color=color, bold=bold)

    xml = _style_para(xml, "34", align="LEFT", prev="1900", next_="900", line="120", border_fill="12", offsets=("650", "650", "260", "260"), keep=True, left="0", indent="0")
    for pid in ["35", "38", "46"]:
        xml = _style_para(xml, pid, align="LEFT", prev="1200", next_="650", line="128", border_fill="13", offsets=("520", "450", "170", "170"), keep=True, left="0", indent="0")
    for pid in ["47", "48", "49", "59", "63"]:
        xml = _style_para(xml, pid, align="JUSTIFY", prev="0", next_="520", line="160", keep=False, left="0", right="0", indent="0")
    for pid in ["52", "53", "60", "61"]:
        xml = _style_para(xml, pid, line="128", border_fill="14", offsets=("180", "180", "80", "80"))
    for pid in ["51", "55"]:
        xml = _style_para(xml, pid, align="CENTER", prev="300", next_="850", line="118")

    for fill_id in ["3", "5", "6", "8", "10"]:
        xml = _style_border_fill(xml, fill_id, border="#AEB7C2")
    xml = _style_border_fill(xml, "9", border="#AEB7C2", face="#EAF1F7")
    return xml.encode("utf-8")


def _plain_text(para_xml: str) -> str:
    text = re.sub(r"<hp:script[\s\S]*?</hp:script>", " ", para_xml)
    text = re.sub(r"<[^>]+>", "", text)
    return html.unescape(" ".join(text.split()))


def _set_para_refs(para: str, para_id: str, style_id: str, char_id: str) -> str:
    para = re.sub(r'paraPrIDRef="[^"]*"', f'paraPrIDRef="{para_id}"', para, count=1)
    para = re.sub(r'styleIDRef="[^"]*"', f'styleIDRef="{style_id}"', para, count=1)
    para = re.sub(r'<hp:run charPrIDRef="[^"]*"', f'<hp:run charPrIDRef="{char_id}"', para)
    return para


def _style_paragraphs(section: str) -> tuple[str, int]:
    count = 0

    def edit(match: re.Match[str]) -> str:
        nonlocal count
        para = match.group(0)
        text = _plain_text(para)
        if re.match(r"^\d+\.\d+(?:\.\d+)?\s+", text):
            count += 1
            return _set_para_refs(para, "46", "49", "44")
        if re.match(r"^\d+\.\s+", text):
            count += 1
            return _set_para_refs(para, "34", "44", "36")
        if re.match(r"^[가-힣]\.\s*", text):
            count += 1
            return _set_para_refs(para, "35", "45", "37")
        return para

    return re.sub(r"<hp:p\b[\s\S]*?</hp:p>", edit, section), count


def _safe_ids(section: str, count: int, start: int = 1000000) -> list[str]:
    used = set(re.findall(r'\bid="(\d+)"', section))
    ids: list[str] = []
    current = start
    while len(ids) < count:
        value = str(current)
        if value not in used:
            ids.append(value)
            used.add(value)
        current += 1
    return ids


def _equation_xml(equation_id: str, script: str, *, char_id: str = "54", base_unit: int = 1050) -> str:
    script = html.escape(script.strip(), quote=False)
    width = max(2600, min(18000, len(script) * 165))
    height = max(2300, int(base_unit * 2.8))
    baseline = int(base_unit * 0.06)
    return (
        f'<hp:run charPrIDRef="{char_id}">'
        f'<hp:equation id="{equation_id}" zOrder="10" numberingType="EQUATION" textWrap="TOP_AND_BOTTOM" '
        f'textFlow="BOTH_SIDES" lock="0" dropcapstyle="None" version="Equation Version 60" '
        f'textColor="#111111" baseUnit="{base_unit}" lineMode="CHAR" font="HancomEQN" '
        f'letterSpacing="0" lineThickness="100" baseLine="{baseline}">'
        f'<hp:sz width="{width}" widthRelTo="ABSOLUTE" height="{height}" heightRelTo="ABSOLUTE" protect="0"/>'
        f'<hp:pos treatAsChar="1" affectLSpacing="0" flowWithText="1" allowOverlap="0" holdAnchorAndSO="0" '
        f'vertRelTo="PARA" horzRelTo="PARA" vertAlign="TOP" horzAlign="LEFT" vertOffset="0" horzOffset="0"/>'
        f'<hp:outMargin left="56" right="56" top="0" bottom="0"/>'
        f'<hp:shapeComment>Equation</hp:shapeComment>'
        f'<hp:script>{script}</hp:script>'
        f'</hp:equation><hp:t/></hp:run>'
    )


def style_section(section_xml: bytes, *, equation_limit: int) -> tuple[bytes, dict[str, int]]:
    section = section_xml.decode("utf-8")
    counts = {"page_margins": 0, "heading_paragraphs": 0, "equations": 0}

    def margin_repl(match: re.Match[str]) -> str:
        return _set_attrs(
            match.group(0),
            {
                "left": "5200",
                "right": "5200",
                "top": "3400",
                "bottom": "3600",
                "header": "2600",
                "footer": "2600",
            },
        )

    section, n = re.subn(r"<hp:pagePr\b[^>]*><hp:margin\b[^>]*/></hp:pagePr>", margin_repl, section, count=1)
    counts["page_margins"] = n

    section, counts["heading_paragraphs"] = _style_paragraphs(section)

    ids = iter(_safe_ids(section, 3))
    replacements = [
        (
            '<hp:run charPrIDRef="68"><hp:t>v=Htarrivalv = \\frac{H}{t_{\\text{arrival}}}v=tarrival\u200bH\u200b</hp:t></hp:run>',
            _equation_xml(next(ids), "v = {H} over {t _{arrival}}", char_id="54"),
        ),
        (
            '<hp:run charPrIDRef="52"><hp:t>v = H / t</hp:t></hp:run>',
            _equation_xml(next(ids), "v = {H} over {t}", char_id="52"),
        ),
    ]
    for old, new in replacements:
        if counts["equations"] >= equation_limit:
            break
        if old in section:
            section = section.replace(old, new, 1)
            counts["equations"] += 1

    return section.encode("utf-8"), counts


def build(input_hwpx: Path, output_hwpx: Path, *, equation_limit: int) -> dict[str, int]:
    with zipfile.ZipFile(input_hwpx, "r") as zf:
        header = zf.read("Contents/header.xml")
        section = zf.read("Contents/section0.xml")

    new_header = style_header(header)
    new_section, counts = style_section(section, equation_limit=equation_limit)

    output_hwpx.parent.mkdir(parents=True, exist_ok=True)
    with zipfile.ZipFile(input_hwpx, "r") as zin, zipfile.ZipFile(output_hwpx, "w") as zout:
        for name in zin.namelist():
            info = copy.copy(zin.getinfo(name))
            if name == "Contents/header.xml":
                data = new_header
            elif name == "Contents/section0.xml":
                data = new_section
            else:
                data = zin.read(name)
            zout.writestr(info, data)
    return counts


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("input", type=Path)
    parser.add_argument("output", type=Path)
    parser.add_argument("--equation-limit", type=int, default=2)
    args = parser.parse_args()
    counts = build(args.input, args.output, equation_limit=args.equation_limit)
    for key, value in counts.items():
        print(f"{key}: {value}")
    print(args.output)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
