#!/usr/bin/env python3
import json
import re
import sys
import zipfile
from pathlib import Path
from xml.etree import ElementTree as ET


REQUIRED = [
    "mimetype",
    "Contents/header.xml",
    "Contents/section0.xml",
    "Contents/content.hpf",
    "META-INF/container.xml",
    "Preview/PrvText.txt",
]

MARKERS = [
    "반드시 기재",
    "수업때 제출했던",
    "결론에는 실험 목적",
    "STYLE",
    "[object Object]",
    "{{",
]


def read_text(zf, name):
    try:
        return zf.read(name).decode("utf-8", "replace")
    except KeyError:
        return ""


def xml_text(xml):
    try:
        root = ET.fromstring(xml)
    except ET.ParseError:
        return ""
    chunks = []
    for node in root.iter():
        if node.text:
            chunks.append(node.text)
    return "\n".join(chunks)


def bindata_manifest_items(zf):
    content = read_text(zf, "Contents/content.hpf")
    if not content:
        return []
    try:
        root = ET.fromstring(content)
    except ET.ParseError:
        return []
    names = set(zf.namelist())
    items = []
    for node in root.iter():
        if not node.tag.endswith("}item"):
            continue
        href = node.attrib.get("href", "")
        if not href.startswith("BinData/"):
            continue
        items.append({
            "id": node.attrib.get("id", ""),
            "href": href,
            "mediaType": node.attrib.get("media-type", ""),
            "isEmbeded": node.attrib.get("isEmbeded", ""),
            "existsInZip": href in names,
        })
    return items


def inspect_hwpx(path):
    p = Path(path).expanduser().resolve()
    with zipfile.ZipFile(p) as zf:
        names = zf.namelist()
        section = read_text(zf, "Contents/section0.xml")
        header = read_text(zf, "Contents/header.xml")
        preview = read_text(zf, "Preview/PrvText.txt")
        body_text = xml_text(section)
        manifest_items = bindata_manifest_items(zf)
        section_binary_refs = sorted(set(re.findall(r'binaryItemIDRef="([^"]+)"', section)))
        return {
            "path": str(p),
            "sizeBytes": p.stat().st_size,
            "entryCount": len(names),
            "missingRequired": [name for name in REQUIRED if name not in names],
            "mimetype": read_text(zf, "mimetype").strip(),
            "binData": [name for name in names if name.startswith("BinData/")],
            "binDataManifest": manifest_items,
            "sectionBinaryRefs": section_binary_refs,
            "missingEmbedFlag": [
                item["id"] for item in manifest_items if item["isEmbeded"] != "1"
            ],
            "missingBinDataFiles": [
                item["href"] for item in manifest_items if not item["existsInZip"]
            ],
            "missingManifestRefs": [
                ref for ref in section_binary_refs
                if ref not in {item["id"] for item in manifest_items}
            ],
            "previewTextChars": len(preview),
            "previewTextHead": preview[:1200],
            "bodyTextChars": len(body_text),
            "bodyTextHead": body_text[:1200],
            "hasPageNumberControl": "<hp:pageNum" in section,
            "hasPhysicsFooterText": "고 2,3 일반물리학실험" in section,
            "hasTableControl": "<hp:tbl" in section,
            "hasPictureControl": "<hp:pic" in section,
            "hasOriginalTemplateImage": "BinData/image1.jpg" in names,
            "fontHints": {
                "malgunGothic": "Malgun Gothic" in header,
                "gulim": "굴림" in header,
                "batang": "바탕" in header,
            },
            "markerCounts": {marker: section.count(marker) + preview.count(marker) for marker in MARKERS},
            "figureLabelCount": len(re.findall(r"\[그림\s*\d+\]", body_text)),
            "tableLabelCount": len(re.findall(r"\[표\s*\d+\]", body_text)),
        }


def validate_hwpx(path):
    p = Path(path).expanduser().resolve()
    issues = []
    try:
        with zipfile.ZipFile(p) as zf:
            names = zf.namelist()
            for name in REQUIRED:
                if name not in names:
                    issues.append(f"missing required entry: {name}")
            for name in ["Contents/header.xml", "Contents/section0.xml", "Contents/content.hpf"]:
                if name in names:
                    try:
                        ET.fromstring(zf.read(name))
                    except ET.ParseError as exc:
                        issues.append(f"xml parse error in {name}: {exc}")
            mimetype = read_text(zf, "mimetype").strip()
            if mimetype != "application/hwp+zip":
                issues.append(f"unexpected mimetype: {mimetype!r}")
            manifest_items = bindata_manifest_items(zf)
            manifest_ids = {item["id"] for item in manifest_items}
            for item in manifest_items:
                if item["isEmbeded"] != "1":
                    issues.append(f"BinData manifest item is not embedded: {item['id']}")
                if not item["existsInZip"]:
                    issues.append(f"BinData manifest file is missing: {item['href']}")
            section = read_text(zf, "Contents/section0.xml")
            for ref in sorted(set(re.findall(r'binaryItemIDRef="([^"]+)"', section))):
                if ref not in manifest_ids:
                    issues.append(f"picture binaryItemIDRef missing from content.hpf: {ref}")
    except zipfile.BadZipFile:
        issues.append("not a valid zip package")
    return {"path": str(p), "ok": not issues, "issues": issues}


def main():
    if len(sys.argv) < 3:
        raise SystemExit("usage: hwpx_tools.py inspect|validate PATH")
    command = sys.argv[1]
    path = sys.argv[2]
    if command == "inspect":
        result = inspect_hwpx(path)
    elif command == "validate":
        result = validate_hwpx(path)
    else:
        raise SystemExit(f"unknown command: {command}")
    print(json.dumps(result, ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()
