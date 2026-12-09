"""Compare an authored SVG roster with its pre-drawing element plan."""

import argparse
import json
from pathlib import Path
import re
import sys
from xml.etree import ElementTree as ET

SVG = "{http://www.w3.org/2000/svg}"
KINDS = {
    "image": {"image"},
    "text": {"text", "tspan"},
    "shape": {"path", "rect", "circle", "ellipse", "polygon", "polyline"},
    "connector": {"line", "path", "polyline"},
    "group": {"g"},
}
DRAWABLE = set().union(*KINDS.values()) - {"g", "tspan"}
NON_RENDERING = {
    "defs", "symbol", "clipPath", "mask", "pattern", "marker",
    "linearGradient", "radialGradient", "filter", "metadata",
}


def tag(element):
    return element.tag.removeprefix(SVG) if element.tag.startswith(SVG) else ""


def hidden(element):
    style = {}
    for prop, value in re.findall(r"([^;:]+):([^;]+)", element.get("style", "")):
        style[prop.strip()] = value.replace("!important", "").strip()
    display = style.get("display", element.get("display", ""))
    visibility = style.get("visibility", element.get("visibility", ""))
    opacity = style.get("opacity", element.get("opacity", ""))
    return (
        display == "none"
        or visibility in {"hidden", "collapse"}
        or re.fullmatch(r"0(?:\.0*)?%?|\.0+%?", opacity) is not None
    )


def rendered_nodes(root):
    """Exclude explicitly hidden nodes and reusable definitions."""
    if tag(root) in NON_RENDERING or hidden(root):
        return
    yield root
    for child in root:
        yield from rendered_nodes(child)


def renders(node):
    name = tag(node)
    if name == "image":
        return bool(node.get("href") or node.get("{http://www.w3.org/1999/xlink}href"))
    if name in {"text", "tspan"}:
        return bool("".join(node.itertext()).strip())
    if name == "g":
        return any(tag(child) in DRAWABLE and renders(child) for child in rendered_nodes(node))
    return name in DRAWABLE


def matches_kind(node, kind):
    if tag(node) in KINDS[kind]:
        return renders(node)
    if kind == "connector" and tag(node) == "g":
        return any(tag(child) in KINDS[kind] for child in rendered_nodes(node))
    return False


def index_svg(svg_file):
    root = ET.parse(svg_file).getroot()
    if tag(root) != "svg":
        raise ValueError(f"{svg_file.name} is not an SVG document")
    nodes = {}
    for node in rendered_nodes(root):
        name = node.get("id", "")
        if not name:
            continue
        if name in nodes:
            raise ValueError(f"{svg_file.name}: duplicate visible id {name!r}")
        nodes[name] = node
    return nodes


def check_slide(svg_file, plan):
    label = svg_file.name
    problems = []
    if not isinstance(plan, dict):
        return [f"{label}: page plan must be an object"]
    entries = plan.get("elements")
    if not isinstance(entries, list) or not entries:
        return [f"{label}: elements must be a nonempty list"]
    nodes = index_svg(svg_file)
    planned = {}
    for entry in entries:
        if not isinstance(entry, dict):
            problems.append(f"{label}: each element must be an object")
            continue
        name, kind, job = (entry.get(field) for field in ("id", "kind", "job"))
        if not isinstance(name, str) or not name.strip() or name in planned:
            problems.append(f"{label}: invalid or duplicate element id {name!r}")
            continue
        planned[name] = entry
        if not isinstance(job, str) or not job.strip():
            problems.append(f"{label}: {name!r} needs a nonempty job")
        if not isinstance(kind, str) or kind not in KINDS:
            problems.append(f"{label}: {name!r} has unsupported kind {kind!r}")
            continue
        node = nodes.get(name)
        if node is None:
            problems.append(f"{label}: {name!r} is missing or explicitly hidden")
        elif not matches_kind(node, kind):
            problems.append(f"{label}: {name!r} is not a rendered {kind}")
    focus = plan.get("focus")
    if not isinstance(focus, str) or focus not in planned:
        problems.append(f"{label}: focus must name a planned visible element")
    for name, entry in planned.items():
        targets = entry.get("targets", [])
        if not isinstance(targets, list) or (
            entry.get("kind") == "connector" and not targets
        ):
            problems.append(f"{label}: {name!r} needs a valid targets list")
            continue
        for target in targets:
            if not isinstance(target, str) or target == name or target not in planned:
                problems.append(f"{label}: {name!r} has unknown or invalid target {target!r}")
    return problems


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("plan", type=Path)
    parser.add_argument("svg_directory", type=Path)
    args = parser.parse_args()
    try:
        plan = json.loads(args.plan.read_text(encoding="utf-8-sig"))
        if not isinstance(plan, dict) or not plan:
            raise ValueError("Plan must be a nonempty mapping of SVG filenames to page plans")
        roster = {path.name: path for path in args.svg_directory.glob("*.svg") if path.is_file()}
        if not roster:
            raise ValueError(f"No SVG files in {args.svg_directory}")
        problems = [
            *(f"{name}: authored slide missing from plan" for name in sorted(roster.keys() - plan.keys())),
            *(f"{name}: planned SVG not found" for name in sorted(plan.keys() - roster.keys())),
        ]
        for name in sorted(plan.keys() & roster.keys()):
            problems.extend(check_slide(roster[name], plan[name]))
    except (OSError, ValueError, ET.ParseError) as error:
        print(error, file=sys.stderr)
        return 1
    if problems:
        print("\n".join(problems), file=sys.stderr)
        return 1
    print(f"Verified planned SVG elements on {len(roster)} slide(s).")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
