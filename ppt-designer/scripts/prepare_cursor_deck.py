"""Make a separate PPTX for live drawing, with the selected slide objects cleared."""

import argparse
from pathlib import Path
import posixpath
from xml.dom import minidom
from xml.etree import ElementTree as ET
from zipfile import ZipFile


P = "{http://schemas.openxmlformats.org/presentationml/2006/main}"
R = "{http://schemas.openxmlformats.org/officeDocument/2006/relationships}"
SLIDE_OBJECTS = {"sp", "grpSp", "graphicFrame", "cxnSp", "pic", "contentPart", "AlternateContent"}


def prepare(source: Path, output: Path, pages: list[int]):
    with ZipFile(source) as original:
        presentation = ET.fromstring(original.read("ppt/presentation.xml"))
        relationships = ET.fromstring(original.read("ppt/_rels/presentation.xml.rels"))
        slide_targets = {
            entry.get("Id"): entry.get("Target")
            for entry in relationships
            if entry.get("Type", "").endswith("/slide") and entry.get("TargetMode") != "External"
        }
        ordered = presentation.findall(f"{P}sldIdLst/{P}sldId")
        if any(page < 1 or page > len(ordered) for page in pages):
            raise ValueError(f"Slide numbers must be within 1–{len(ordered)}.")

        replacements = {}
        for page in set(pages):
            target = slide_targets[ordered[page - 1].attrib[f"{R}id"]]
            part = target.lstrip("/") if target.startswith("/") else posixpath.normpath(posixpath.join("ppt", target))
            # Keep namespace declarations used by OOXML markup compatibility.
            slide = minidom.parseString(original.read(part))
            shapes = slide.getElementsByTagNameNS(P[1:-1], "spTree")[0]
            for child in list(shapes.childNodes):
                if child.localName in SLIDE_OBJECTS:
                    shapes.removeChild(child)
            for child in list(slide.documentElement.childNodes):
                if child.namespaceURI == P[1:-1] and child.localName == "timing":
                    slide.documentElement.removeChild(child)
            replacements[part] = slide.toxml(encoding="utf-8")

        with output.open("xb") as handle:
            try:
                with ZipFile(handle, "w") as working:
                    for entry in original.infolist():
                        data = replacements.get(entry.filename)
                        working.writestr(entry, original.read(entry) if data is None else data)
            except BaseException:
                handle.close()
                output.unlink()
                raise


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("source", type=Path)
    parser.add_argument("output", type=Path)
    parser.add_argument("--pages", type=int, nargs="+", required=True)
    args = parser.parse_args()
    if any(path.suffix.lower() != ".pptx" for path in (args.source, args.output)):
        parser.error("Both paths must use the .pptx extension.")
    try:
        prepare(args.source, args.output, args.pages)
    except (OSError, ValueError, KeyError) as error:
        parser.exit(1, f"{error}\n")
    print(args.output.resolve())


if __name__ == "__main__":
    main()
