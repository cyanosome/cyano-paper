"""scripts/postprocess_docx.py - OpenXML post-processing for IPSJ 2-column layout.

This script configures continuous section breaks separating:
- Section 1: 1-column layout for Title, Author, Abstract, and Keywords
- Section 2: 2-column layout for Body, Figures, Tables, and References
"""

from __future__ import annotations

import sys
import xml.etree.ElementTree as ET
import zipfile
from pathlib import Path


def postprocess_docx(docx_path: str = "dist/paper_draft.docx") -> None:
    target = Path(docx_path).resolve()
    if not target.exists():
        print(f"[postprocess_docx] File not found: {target}")
        return

    ns = {"w": "http://schemas.openxmlformats.org/wordprocessingml/2006/main"}
    ET.register_namespace("w", ns["w"])

    def w_tag(tag: str) -> str:
        return f"{{{ns['w']}}}{tag}"

    with zipfile.ZipFile(target, "r") as zin:
        files = {n: zin.read(n) for n in zin.namelist()}

    tree = ET.fromstring(files["word/document.xml"])
    body = tree.find("w:body", ns)
    if body is None:
        print("[postprocess_docx] Could not find w:body in document.xml")
        return

    # 1. Section 1 (Title, Abstract, Keywords in 1-column)
    # Find the paragraph immediately preceding the first Heading 1
    h1_idx = None
    for idx, child in enumerate(body):
        if child.tag.endswith("p"):
            pStyle = child.find(".//w:pStyle", ns)
            if pStyle is not None:
                val = pStyle.attrib.get(w_tag("val"))
                if val in ["1", "Heading1", "見出し1"]:
                    h1_idx = idx
                    break

    if h1_idx is not None and h1_idx > 0:
        p_to_attach = None
        for k in range(h1_idx - 1, -1, -1):
            if body[k].tag.endswith("p"):
                p_to_attach = body[k]
                break

        if p_to_attach is not None:
            pPr = p_to_attach.find("w:pPr", ns)
            if pPr is None:
                pPr = ET.Element(w_tag("pPr"))
                p_to_attach.insert(0, pPr)

            sect1 = pPr.find("w:sectPr", ns)
            if sect1 is None:
                sect1 = ET.SubElement(pPr, w_tag("sectPr"))

            sect1.clear()
            # Order: type, pgSz, pgMar, cols, docGrid
            t1 = ET.SubElement(sect1, w_tag("type"))
            t1.attrib[w_tag("val")] = "continuous"

            pgSz1 = ET.SubElement(sect1, w_tag("pgSz"))
            pgSz1.attrib[w_tag("w")] = "11906"
            pgSz1.attrib[w_tag("h")] = "16838"

            pgMar1 = ET.SubElement(sect1, w_tag("pgMar"))
            pgMar1.attrib[w_tag("top")] = "1247"
            pgMar1.attrib[w_tag("bottom")] = "1417"
            pgMar1.attrib[w_tag("left")] = "964"
            pgMar1.attrib[w_tag("right")] = "964"
            pgMar1.attrib[w_tag("header")] = "720"
            pgMar1.attrib[w_tag("footer")] = "720"
            pgMar1.attrib[w_tag("gutter")] = "0"

            cols1 = ET.SubElement(sect1, w_tag("cols"))
            cols1.attrib[w_tag("space")] = "720"

            grid1 = ET.SubElement(sect1, w_tag("docGrid"))
            grid1.attrib[w_tag("linePitch")] = "326"

    # 2. Section 2 (Body in 2-column)
    # The final sectPr under w:body
    body_sect = body.find("w:sectPr", ns)
    if body_sect is not None:
        t2 = body_sect.find("w:type", ns)
        if t2 is None:
            t2 = ET.Element(w_tag("type"))
            fn = body_sect.find("w:footnotePr", ns)
            if fn is not None:
                fn_idx = list(body_sect).index(fn)
                body_sect.insert(fn_idx + 1, t2)
            else:
                body_sect.insert(0, t2)
        t2.attrib[w_tag("val")] = "continuous"

        cols2 = body_sect.find("w:cols", ns)
        if cols2 is None:
            cols2 = ET.SubElement(body_sect, w_tag("cols"))
        cols2.attrib[w_tag("num")] = "2"
        cols2.attrib[w_tag("space")] = "468"

    files["word/document.xml"] = ET.tostring(tree, encoding="utf-8")

    with zipfile.ZipFile(target, "w") as zout:
        for n, d in files.items():
            zout.writestr(n, d)

    print(f"[postprocess_docx] Configured continuous 2-column section break in {target.name}")


if __name__ == "__main__":
    p = sys.argv[1] if len(sys.argv) > 1 else "dist/paper_draft.docx"
    postprocess_docx(p)
