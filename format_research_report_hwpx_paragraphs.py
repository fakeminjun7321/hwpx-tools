#!/usr/bin/env python3
"""Clean paragraph breaks in the BNE research-report HWPX without rewriting prose."""

from __future__ import annotations

import argparse
import copy
import html
import re
import zipfile
from pathlib import Path


CONTROL_MARKERS = (
    "<hp:tbl",
    "<hp:pic",
    "<hp:equation",
    "<hp:rect",
    "<hp:ctrl",
    "<hp:container",
)

TRANSITIONS = (
    "그러나",
    "구체적으로",
    "따라서",
    "또한",
    "특히",
    "이를 통해",
    "이를 해석",
    "이 외에도",
    "이러한",
    "이 과정",
    "그 결과",
    "본 연구",
    "본 연구에서는",
    "여기서",
    "즉,",
    "한편",
)


def find_matching_paragraph(section: str, start: int) -> int:
    token_re = re.compile(r"<hp:p\b[^>]*>|</hp:p>")
    depth = 0
    for match in token_re.finditer(section, start):
        token = match.group(0)
        if token.startswith("<hp:p"):
            depth += 1
        else:
            depth -= 1
            if depth == 0:
                return match.end()
    raise ValueError("unclosed hp:p block")


def top_level_paragraph_blocks(section: str) -> list[tuple[int, int]]:
    root_start = section.find(">")
    root_end = section.rfind("</hs:sec>")
    if root_start == -1 or root_end == -1:
        raise ValueError("section root not found")

    ranges: list[tuple[int, int]] = []
    pos = root_start + 1
    while pos < root_end:
        next_p = section.find("<hp:p", pos, root_end)
        if next_p == -1:
            break
        end = find_matching_paragraph(section, next_p)
        ranges.append((next_p, end))
        pos = end
    return ranges


def plain_text(block: str) -> str:
    text = re.sub(r"<hp:script[\s\S]*?</hp:script>", " ", block)
    text = re.sub(r"<[^>]+>", "", text)
    return html.unescape(text)


def is_empty_text_paragraph(block: str) -> bool:
    if any(marker in block for marker in CONTROL_MARKERS):
        return False
    return not plain_text(block).strip()


def split_sentences(text: str) -> list[str]:
    cuts: list[int] = []
    for match in re.finditer(r"[.!?]", text):
        i = match.start()
        prev_char = text[i - 1] if i > 0 else ""
        if prev_char.isdigit():
            continue
        j = i + 1
        while j < len(text) and text[j].isspace():
            j += 1
        if j >= len(text):
            continue
        next_char = text[j]
        if not (next_char.isalpha() or "\uac00" <= next_char <= "\ud7a3"):
            continue
        cuts.append(i + 1)

    if not cuts:
        return [text.strip()]

    sentences: list[str] = []
    start = 0
    for cut in cuts:
        piece = text[start:cut].strip()
        if piece:
            sentences.append(piece)
        start = cut
        while start < len(text) and text[start].isspace():
            start += 1
    tail = text[start:].strip()
    if tail:
        sentences.append(tail)
    return sentences


def should_start_new_paragraph(current: str, sentence: str) -> bool:
    if not current:
        return False
    if len(current) + len(sentence) + 1 > 230:
        return True
    if len(current) >= 100 and sentence.startswith(TRANSITIONS):
        return True
    return False


def paragraph_groups(text: str) -> list[str]:
    stripped = " ".join(text.split())
    has_stuck_sentence = re.search(r"[가-힣]\.(?=[가-힣])", stripped) is not None
    if len(stripped) < 220 and not has_stuck_sentence:
        return [stripped]
    if re.match(r"^\d+(?:\.\d+)*\s+", stripped) and len(stripped) < 280:
        return [stripped]

    sentences = split_sentences(stripped)
    if len(sentences) <= 1:
        return [stripped]

    groups: list[str] = []
    current = ""
    for sentence in sentences:
        if should_start_new_paragraph(current, sentence):
            groups.append(current)
            current = sentence
        elif current:
            current = f"{current} {sentence}"
        else:
            current = sentence
    if current:
        groups.append(current)

    return groups if len(groups) > 1 else [stripped]


def split_simple_text_paragraph(block: str) -> list[str]:
    if any(marker in block for marker in CONTROL_MARKERS):
        return [block]

    p_open = re.match(r"(<hp:p\b[^>]*>)", block)
    if not p_open:
        return [block]

    text = plain_text(block)
    groups = paragraph_groups(text)
    if len(groups) <= 1:
        return [block]

    char_ids = re.findall(r'<hp:run\b[^>]*charPrIDRef="([^"]+)"[\s\S]*?<hp:t>(?!</hp:t>)[\s\S]*?</hp:t>', block)
    char_id = char_ids[0] if char_ids else "61"

    blocks: list[str] = []
    for group in groups:
        escaped = html.escape(group, quote=False)
        blocks.append(f'{p_open.group(1)}<hp:run charPrIDRef="{char_id}"><hp:t>{escaped}</hp:t></hp:run></hp:p>')
    return blocks


def clean_section(section_xml: bytes) -> tuple[bytes, dict[str, int]]:
    section = section_xml.decode("utf-8")
    ranges = top_level_paragraph_blocks(section)

    counts = {"split_paragraphs": 0, "created_paragraphs": 0, "removed_empty_paragraphs": 0}
    out: list[str] = []
    cursor = 0
    body_started = False

    for start, end in ranges:
        out.append(section[cursor:start])
        block = section[start:end]
        text = " ".join(plain_text(block).split())
        if "1. 연구동기 및 목적" in text:
            body_started = True

        if body_started and is_empty_text_paragraph(block):
            counts["removed_empty_paragraphs"] += 1
            cursor = end
            continue

        split_blocks = split_simple_text_paragraph(block)
        if len(split_blocks) > 1:
            counts["split_paragraphs"] += 1
            counts["created_paragraphs"] += len(split_blocks) - 1
        out.append("".join(split_blocks))
        cursor = end

    out.append(section[cursor:])
    return "".join(out).encode("utf-8"), counts


def build(input_hwpx: Path, output_hwpx: Path) -> dict[str, int]:
    with zipfile.ZipFile(input_hwpx, "r") as zf:
        section = zf.read("Contents/section0.xml")

    new_section, counts = clean_section(section)

    output_hwpx.parent.mkdir(parents=True, exist_ok=True)
    with zipfile.ZipFile(input_hwpx, "r") as zin, zipfile.ZipFile(output_hwpx, "w") as zout:
        for name in zin.namelist():
            info = copy.copy(zin.getinfo(name))
            data = new_section if name == "Contents/section0.xml" else zin.read(name)
            zout.writestr(info, data)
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
