#!/usr/bin/env python3
"""String-preserving safe formatter for the BNE research report HWPX."""

from __future__ import annotations

import argparse
import copy
import html
import re
import sys
import zipfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from format_research_report_hwpx import style_header  # noqa: E402


def next_safe_ids(section: str, count: int, start: int = 1000000) -> list[str]:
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


def equation_xml(equation_id: str, script: str, *, base_unit: int = 1050, char_id: str = "54") -> str:
    script = html.escape(script.strip(), quote=False)
    width = max(2000, min(18000, len(script) * 160))
    height = max(2200, int(base_unit * 2.75))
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
        f'<hp:shapeComment>수식입니다.</hp:shapeComment>'
        f'<hp:script>{script}</hp:script>'
        f'</hp:equation><hp:t/></hp:run>'
    )


def style_section_strings(section_xml: bytes, *, equations: bool, equation_limit: int | None = None) -> tuple[bytes, dict[str, int]]:
    section = section_xml.decode("utf-8")
    counts = {"page_margins": 0, "equations": 0, "paragraph_styles": 0}

    section, n = re.subn(
        r'(<hp:pagePr\b[^>]*><hp:margin\b[^>]*?)header="[^"]*" footer="[^"]*"([^>]*/></hp:pagePr>)',
        r'\1header="2834" footer="2834"\2',
        section,
        count=1,
    )
    counts["page_margins"] += n

    # Safe, local paragraph style changes for obvious headings only.
    def style_heading(match: re.Match[str]) -> str:
        para = match.group(0)
        text = re.sub(r"<[^>]+>", "", para)
        if re.match(r"\d+\.\s", text):
            para = re.sub(r'paraPrIDRef="[^"]*"', 'paraPrIDRef="34"', para, count=1)
            para = re.sub(r'styleIDRef="[^"]*"', 'styleIDRef="44"', para, count=1)
            para = re.sub(r'<hp:run charPrIDRef="[^"]*"', '<hp:run charPrIDRef="36"', para)
        elif re.match(r"\d+\.\d+(?:\.\d+)?\s", text):
            para = re.sub(r'paraPrIDRef="[^"]*"', 'paraPrIDRef="46"', para, count=1)
            para = re.sub(r'styleIDRef="[^"]*"', 'styleIDRef="49"', para, count=1)
            para = re.sub(r'<hp:run charPrIDRef="[^"]*"', '<hp:run charPrIDRef="44"', para)
        elif re.match(r"[가-힣]\.\s*", text):
            para = re.sub(r'paraPrIDRef="[^"]*"', 'paraPrIDRef="35"', para, count=1)
            para = re.sub(r'styleIDRef="[^"]*"', 'styleIDRef="45"', para, count=1)
            para = re.sub(r'<hp:run charPrIDRef="[^"]*"', '<hp:run charPrIDRef="37"', para)
        return para

    section, counts["paragraph_styles"] = re.subn(r'<hp:p\b[\s\S]*?</hp:p>', style_heading, section)

    if equations:
        def allow_more() -> bool:
            return equation_limit is None or counts["equations"] < equation_limit

        ids = iter(next_safe_ids(section, 5))
        replacements = [
            (
                '<hp:run charPrIDRef="68"><hp:t>v=Htarrivalv = \\frac{H}{t_{\\text{arrival}}}v=tarrival\u200bH\u200b</hp:t></hp:run>',
                equation_xml(next(ids), "v = {H} over {t _{arrival}}"),
            ),
            (
                '<hp:run charPrIDRef="52"><hp:t>v = H / t</hp:t></hp:run>',
                equation_xml(next(ids), "v = {H} over {t}", char_id="52"),
            ),
        ]
        for old, new in replacements:
            if allow_more() and old in section:
                section = section.replace(old, new, 1)
                counts["equations"] += 1

        gamma = "Γ=aω2g\\Gamma = \\frac{a\\omega^2}{g}Γ=gaω2\u200b"
        if allow_more() and gamma in section:
            section = section.replace(gamma, "</hp:t></hp:run>" + equation_xml(next(ids), "Gamma = {a omega ^{2}} over {g}") + '<hp:run charPrIDRef="62"><hp:t>', 1)
            counts["equations"] += 1

        log_formula = "ln v = ln K + α ln(D_B/D_S) + β ln(ρ_S/ρ_B) − λH"
        if allow_more() and log_formula in section:
            section = section.replace(log_formula, "</hp:t></hp:run>" + equation_xml(next(ids), "ln v = ln K + alpha ln ( {D _{B}} over {D _{S}} ) + beta ln ( {rho _{S}} over {rho _{B}} ) - lambda H") + '<hp:run charPrIDRef="45"><hp:t>', 1)
            counts["equations"] += 1

        model_formula = "v = 0.183 · (D_B/D_S)^0.99 · (ρ_S/ρ_B)^0.57 · exp(−0.416 · H)"
        if allow_more() and model_formula in section:
            section = section.replace(model_formula, "</hp:t></hp:run>" + equation_xml(next(ids), "v = 0.183 TIMES ( {D _{B}} over {D _{S}} ) ^{0.99} TIMES ( {rho _{S}} over {rho _{B}} ) ^{0.57} TIMES exp ( -0.416 TIMES H )") + '<hp:run charPrIDRef="45"><hp:t>', 1)
            counts["equations"] += 1

    return section.encode("utf-8"), counts


def build(input_hwpx: Path, output_hwpx: Path, *, equations: bool, equation_limit: int | None = None) -> dict[str, int]:
    with zipfile.ZipFile(input_hwpx, "r") as zf:
        header = zf.read("Contents/header.xml")
        section = zf.read("Contents/section0.xml")
    new_header = style_header(header)
    new_section, counts = style_section_strings(section, equations=equations, equation_limit=equation_limit)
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
    parser.add_argument("--no-equations", action="store_true")
    parser.add_argument("--equation-limit", type=int)
    args = parser.parse_args()
    counts = build(args.input, args.output, equations=not args.no_equations, equation_limit=args.equation_limit)
    for key, value in counts.items():
        print(f"{key}: {value}")
    print(args.output)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
