#!/usr/bin/env python3
from __future__ import annotations

import argparse
import sys
import xml.etree.ElementTree as ET
import zipfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from hwpx_equation_tool import register_namespaces_from_xml, write_zip_with_updates  # noqa: E402

HP_NS = "http://www.hancom.co.kr/hwpml/2011/paragraph"
HH_NS = "http://www.hancom.co.kr/hwpml/2011/head"
HP = f"{{{HP_NS}}}"
HH = f"{{{HH_NS}}}"


VISIBLE_TABLE_IDS = {
    # 4.2 materials tables and 4.7 experiment-condition table.
    "1084031645",
    "1084031646",
    "1084031654",
}

# These paragraph styles came from imported/AI text blocks and visually produce
# over-expanded spacing in Hancom.  Switch only alignment, not text content.
BODY_PARAGRAPH_STYLE_IDS = {"33", "36", "46", "47", "55", "56", "57"}


def all_text(xml_bytes: bytes) -> str:
    root = ET.fromstring(xml_bytes)
    return "".join(text.text or "" for text in root.iter(f"{HP}t"))


def make_section_updates(xml_bytes: bytes) -> bytes:
    register_namespaces_from_xml(xml_bytes)
    root = ET.fromstring(xml_bytes)

    for table in root.iter(f"{HP}tbl"):
        table_id = table.attrib.get("id")
        if table_id not in VISIBLE_TABLE_IDS:
            continue
        table.set("borderFillIDRef", "8")
        for row_index, row in enumerate(table.findall(f"{HP}tr")):
            border_id = "9" if row_index == 0 else "10"
            for cell in row.findall(f"{HP}tc"):
                cell.set("borderFillIDRef", border_id)

    # One body paragraph had a bold character style accidentally applied.
    # Repoint it to the same-size non-bold body style.
    for run in root.iter(f"{HP}run"):
        if run.attrib.get("charPrIDRef") == "65":
            run.set("charPrIDRef", "63")

    return ET.tostring(root, encoding="utf-8", xml_declaration=True)


def make_header_updates(xml_bytes: bytes) -> bytes:
    register_namespaces_from_xml(xml_bytes)
    root = ET.fromstring(xml_bytes)

    for para_pr in root.iter(f"{HH}paraPr"):
        if para_pr.attrib.get("id") not in BODY_PARAGRAPH_STYLE_IDS:
            continue
        align = para_pr.find(f"{HH}align")
        if align is not None:
            align.set("horizontal", "LEFT")

    return ET.tostring(root, encoding="utf-8", xml_declaration=True)


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("input", type=Path)
    parser.add_argument("output", type=Path)
    args = parser.parse_args()

    with zipfile.ZipFile(args.input, "r") as zf:
        section = zf.read("Contents/section0.xml")
        header = zf.read("Contents/header.xml")

    new_section = make_section_updates(section)
    new_header = make_header_updates(header)

    if all_text(section) != all_text(new_section):
        raise RuntimeError("Text content changed while formatting the section.")

    write_zip_with_updates(
        args.input,
        args.output,
        {
            "Contents/section0.xml": new_section,
            "Contents/header.xml": new_header,
        },
    )
    print(f"Wrote formatted HWPX: {args.output}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
