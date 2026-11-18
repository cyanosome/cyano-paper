import zipfile
import xml.etree.ElementTree as ET
from pathlib import Path

def update_template(docx_path: str = "templates/ipsj_sig.docx") -> None:
    ns = {"w": "http://schemas.openxmlformats.org/wordprocessingml/2006/main"}
    ET.register_namespace("w", ns["w"])

    with zipfile.ZipFile(docx_path, "r") as zin:
        files = {n: zin.read(n) for n in zin.namelist()}

    tree = ET.fromstring(files["word/document.xml"])
    sect = tree.find(".//w:sectPr", ns)

    w_tag = lambda t: f"{{{ns['w']}}}{t}"

    pgSz = sect.find("w:pgSz", ns)
    if pgSz is None:
        pgSz = ET.SubElement(sect, w_tag("pgSz"))
    pgSz.attrib[w_tag("w")] = "11906"
    pgSz.attrib[w_tag("h")] = "16838"

    pgMar = sect.find("w:pgMar", ns)
    if pgMar is None:
        pgMar = ET.SubElement(sect, w_tag("pgMar"))
    pgMar.attrib[w_tag("top")] = "1247"
    pgMar.attrib[w_tag("bottom")] = "1417"
    pgMar.attrib[w_tag("left")] = "964"
    pgMar.attrib[w_tag("right")] = "964"

    cols = sect.find("w:cols", ns)
    if cols is None:
        cols = ET.SubElement(sect, w_tag("cols"))
    cols.attrib[w_tag("num")] = "2"
    cols.attrib[w_tag("space")] = "468"

    grid = sect.find("w:docGrid", ns)
    if grid is None:
        grid = ET.SubElement(sect, w_tag("docGrid"))
    grid.attrib[w_tag("linePitch")] = "326"

    files["word/document.xml"] = ET.tostring(tree, encoding="utf-8")

    with zipfile.ZipFile(docx_path, "w") as zout:
        for n, d in files.items():
            zout.writestr(n, d)

    print(f"Updated {docx_path} to A4 2-column format.")

if __name__ == "__main__":
    update_template()
