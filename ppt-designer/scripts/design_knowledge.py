"""Index the local reference corpus and search sources alongside design notes."""

from __future__ import annotations

import argparse
from collections import Counter
from contextlib import closing
from copy import deepcopy
import csv
import hashlib
import json
from pathlib import Path
import re
import sqlite3
import xml.etree.ElementTree as ET

ROOT = Path(__file__).resolve().parents[3] / "crawl_douyin"
REFERENCES = Path(__file__).resolve().parents[1] / "references"
ELEMENTS = REFERENCES.parent / "assets" / "design-elements"
STUDY_FILE = "study-all-albums.csv"
COMPONENT_TERMS = {
    "header-rule": ("标题线", "标题细线", "页眉线"),
    "header-band": ("渐变色带", "渐变带"),
    "double-chevron": ("燕尾", "双箭头"),
    "intro-band": ("过渡底带", "浅粉底", "导语条"),
    "method-outline": ("浅描边", "细框"),
    "folded-tab": ("折角", "折边", "折页", "页签"),
    "grouping-brackets": ("括线", "括号"),
    "input-tag": ("输入标签", "浅绿标签"),
    "stacked-cards": ("纵向三", "竖排三", "三小框"),
    "paired-vertical-arrows": ("上下箭头", "纵向箭头", "竖箭头"),
    "green-flow-arrows": ("绿箭头", "绿色箭头"),
    "dashed-boundary": ("虚线框", "虚线围合"),
    "pink-cards": ("浅红底", "粉色底", "浅粉色卡"),
    "plus-marker": ("加号",),
    "red-output-arrow": ("红箭头", "红色箭头"),
    "output-oval": ("椭圆节点", "椭圆"),
    "methods-band": ("浅绿底带", "浅绿底条", "薄荷色"),
    "bullet-dots": ("圆点", "小点"),
}
CATALOG = Path("layout_analysis") / "设计知识库.sqlite"
IMAGES = {".jpeg", ".jpg", ".png", ".webp", ".bmp", ".gif", ".tif", ".tiff"}
VIDEOS = {".mp4", ".mov", ".mkv", ".webm"}
SOURCES = {
    "A": ("新博主A_科研PPT制作_发布作品", "新博主图集", "图集", "发布原图"),
    "W": ("video_frames/新博主A", "新博主视频", "视频", "全程抽帧"),
    "N": ("video_frames/新博主A_改版后", "新博主视频", "视频", "改版后目录"),
    "S": ("images", "扩展素材", "扩展素材", "发布原件"),
}
GUIDES = ("second-collection-cases.md", "slide-composition.md")

SCHEMA = """
CREATE TABLE asset (
    asset_id TEXT PRIMARY KEY, work_id TEXT NOT NULL, title TEXT NOT NULL,
    source TEXT NOT NULL, phase TEXT NOT NULL, media TEXT NOT NULL,
    path TEXT NOT NULL UNIQUE, sha256 TEXT NOT NULL
);
CREATE INDEX asset_work ON asset(work_id);
CREATE INDEX asset_hash ON asset(sha256);
CREATE TABLE note (
    asset_id TEXT NOT NULL REFERENCES asset(asset_id), section TEXT NOT NULL,
    text TEXT NOT NULL, provenance TEXT NOT NULL,
    PRIMARY KEY (asset_id, section, provenance)
);
CREATE TABLE guide (
    path TEXT NOT NULL, heading TEXT NOT NULL, body TEXT NOT NULL,
    PRIMARY KEY(path, heading)
);
"""


def load_json(path):
    return json.loads(path.read_text(encoding="utf-8-sig"))


def source_rows(root):
    """Use a shared work ID for full-stream frames and the corresponding later copies."""
    work_ids = {}
    for prefix, (directory, source, kind, phase) in SOURCES.items():
        folder = root / directory
        if not folder.is_dir():
            raise FileNotFoundError(folder)
        works = {}
        item_sequence = Counter()
        for path in sorted(folder.rglob("*")):
            if not path.is_file() or path.suffix.lower() not in IMAGES | VIDEOS:
                continue
            if kind == "视频" and path.parent != folder:
                title = path.parent.name
            else:
                title = re.sub(r"_+\d+$", "", path.stem)
            series = "W" if prefix == "N" else prefix
            work_key = title.split("-视频-", 1)[0] if kind == "视频" else title
            key = (series, work_key)
            local = works.setdefault(title, len(works) + 1)
            if series == prefix:
                work_ids[key] = f"{series}{local:03}"
            if key not in work_ids:
                raise ValueError(f"No full-stream work for {path}")
            item_sequence[title] += 1
            relative = path.relative_to(root).as_posix()
            with path.open("rb") as handle:
                sha = hashlib.file_digest(handle, "sha256").hexdigest()
            yield (f"{prefix}{local:03}.{item_sequence[title]:02}", work_ids[key], title,
                   source, phase, "视频文件" if path.suffix.lower() in VIDEOS else "图像",
                   relative, sha)


def add_existing_notes(db, root):
    aliases = {row["path"].casefold(): row["asset_id"]
               for row in db.execute("SELECT path, asset_id FROM asset")}
    pages = ("regions", "spatial_ratio", "info_hierarchy", "whitespace", "orientation")
    elements = ("anchors", "color_font")
    for filename in ("layouts_blogger.json", "layouts.json", "sample_list_blogger.json", "sample_list.json"):
        report = root / "layout_analysis" / filename
        if not report.is_file():
            continue
        for item in load_json(report):
            path = Path(item.get("file_path", ""))
            if not path.is_relative_to(root):
                continue
            asset = aliases.get(path.relative_to(root).as_posix().casefold())
            if not asset:
                continue
            if item.get("analyze_status") == "ok":
                for section, fields in (("页面设计", pages), ("元素设计", elements)):
                    detail = {field: item[field] for field in fields if item.get(field)}
                    if detail:
                        db.execute("INSERT OR IGNORE INTO note VALUES (?, ?, ?, ?)",
                                   (asset, section, json.dumps(detail, ensure_ascii=False), filename))
            if item.get("role"):
                db.execute("INSERT OR IGNORE INTO note VALUES (?, ?, ?, ?)",
                           (asset, "既有页型", item["role"], filename))


def add_guides(db):
    for name in GUIDES:
        path = REFERENCES / name
        content = path.read_text(encoding="utf-8-sig")
        sections = re.split(r"(?m)^#{1,3}\s+(.+?)\s*$", content)
        for heading, body in zip(sections[1::2], sections[2::2]):
            if body.strip():
                db.execute("INSERT OR IGNORE INTO guide VALUES (?, ?, ?)", (str(path), heading, body.strip()))
        if path.name == "second-collection-cases.md":
            for line in content.splitlines():
                matched = re.match(r"^\| ([AN]\d{3}\.\d{2}) · (.*?) \| (.*?) \| (.*?) \|$", line)
                if matched is None:
                    continue
                asset, _, page_design, element_design = matched.groups()
                for section, detail in (("页面设计", page_design), ("元素设计", element_design)):
                    db.execute("INSERT INTO note VALUES (?, ?, ?, ?)", (asset, section, detail, path.name))


def add_album_notes(db):
    indexed = dict(db.execute("SELECT asset_id, path FROM asset WHERE media = '图像'"))
    rows = []
    with (REFERENCES / STUDY_FILE).open(encoding="utf-8-sig", newline="") as handle:
        for line in csv.DictReader(handle):
            asset = line["素材"]
            if indexed.get(asset) != line["原图相对路径"]:
                raise ValueError(f"Source link mismatch in {STUDY_FILE}: {asset}")
            for topic, column in (("页面设计", "页面与阅读顺序"),
                                  ("元素设计", "图外元素的构造与用法")):
                detail = line[column].strip()
                if not detail:
                    raise ValueError(f"Empty observation in {STUDY_FILE}: {asset}, {column}")
                rows.append((asset, topic, detail, STUDY_FILE))
            for topic in ("文字配色", "字色对应SVG", "字色核对状态"):
                if detail := line.get(topic, "").strip():
                    rows.append((asset, topic, detail, STUDY_FILE))
    db.execute("DELETE FROM note WHERE provenance = ?", (STUDY_FILE,))
    db.executemany("INSERT INTO note VALUES (?, ?, ?, ?) "
                   "ON CONFLICT(asset_id, section, provenance) DO UPDATE SET text=excluded.text", rows)


def element_samples():
    return {sample["id"]: (file.parent, sample)
            for file in sorted(ELEMENTS.glob("*/elements.json"))
            for sample in [load_json(file)]}


def reusable_element(samples, sample_id, element_id):
    folder, sample = samples[sample_id]
    element = next((item for item in sample["elements"] if item["id"] == element_id), None)
    if element is None:
        raise ValueError(f"没有这个元素：{element_id}")
    canonical = element.get("reuse")
    if canonical is None:
        return folder, sample, element_id
    folder, sample = samples[canonical["sample"]]
    return folder, sample, canonical["element"]


def export_component(folder, design, element_id, destination):
    element = next((item for item in design["elements"] if item["id"] == element_id), None)
    if element is None:
        raise ValueError(f"没有这个元素：{element_id}")
    namespace = "{http://www.w3.org/2000/svg}"
    ET.register_namespace("", namespace[1:-1])
    source = ET.parse(folder / design["asset"]).getroot()
    group = next(group for group in source.findall(f"{namespace}g") if group.get("id") == element_id)
    x, y, width, height = element["bounds"]
    margin = max(2, element.get("line_width", 0))
    view_box = (x - margin, y - margin, width + 2 * margin, height + 2 * margin)
    svg = ET.Element(f"{namespace}svg", viewBox=" ".join(map(str, view_box)),
                     width=str(view_box[2]), height=str(view_box[3]))
    definitions = source.find(f"{namespace}defs")
    if definitions is not None:
        svg.append(deepcopy(definitions))
    svg.append(deepcopy(group))
    with destination.open("xb") as handle:
        ET.ElementTree(svg).write(handle, encoding="utf-8", xml_declaration=True)


def export_skeleton(folder, design, destination):
    namespace = "{http://www.w3.org/2000/svg}"
    ET.register_namespace("", namespace[1:-1])
    svg = ET.parse(folder / design["asset"]).getroot()
    placeholders = ET.SubElement(svg, f"{namespace}g", id="picture-placeholders",
                                 fill="none", stroke="#819194", attrib={"stroke-width": "1"})
    for slot in design["slots"]:
        if slot.get("kind") == "picture" or "figure" in slot["id"]:
            x, y, width, height = slot["bounds"]
            ET.SubElement(placeholders, f"{namespace}rect", x=str(x), y=str(y),
                          width=str(width), height=str(height))
    if not len(placeholders) and design.get("has_picture_slots") is not False:
        raise ValueError("这个样本还没有登记图位。")
    with destination.open("xb") as handle:
        ET.ElementTree(svg).write(handle, encoding="utf-8", xml_declaration=True)


def component_candidates(db, root, element_id):
    terms = COMPONENT_TERMS.get(element_id)
    if not terms:
        raise ValueError(f"没有该元素的检索词：{element_id}")
    matches = []
    for asset_id, path, observation in db.execute(
        "SELECT asset_id, path, text FROM asset JOIN note USING(asset_id) "
        "WHERE section='元素设计' AND provenance = ? ORDER BY asset_id",
        (STUDY_FILE,),
    ):
        keywords = [term for term in terms if term in observation]
        if keywords:
            matches.append({"原图编号": asset_id, "原图": str(root / path),
                            "观察": observation, "检索词": keywords})
    return {"元素": element_id, "待对照原图": matches}


def vector_coverage(db):
    samples_by_source = {}
    for sample_id, (_, sample) in element_samples().items():
        if source_id := sample.get("source_asset"):
            samples_by_source.setdefault(source_id, []).append(sample_id)
    images = {}
    for asset_id, checksum in db.execute(
        "SELECT DISTINCT asset_id, sha256 FROM asset JOIN note USING(asset_id) "
        "WHERE provenance = ? ORDER BY asset_id", (STUDY_FILE,),
    ):
        images.setdefault(checksum, []).append(asset_id)
    linked = []
    pending = []
    for asset_ids in images.values():
        sample_ids = [sample for asset in asset_ids for sample in samples_by_source.get(asset, [])]
        if sample_ids:
            linked.append({"原图编号": asset_ids, "局部或整页样本": sample_ids})
        else:
            pending.append(asset_ids[0])
    return {"去重原图": len(images), "有矢量样本的原图": linked, "暂无对应矢量样本": pending}


def design_prompt(db, identifier, element_id):
    directions = [
        "画一张白底的 PPT 设计骨架。照片、插图和图表的图位用空心矩形框，保留各自的长宽比。文字与数据使用中性占位。",
        "按描述保留图位、版式比例、阅读顺序和设计元素之间的连接、对齐与叠放关系。",
    ]
    samples = element_samples()
    if identifier in samples:
        folder, design = samples[identifier]
        if element_id:
            folder, design, element_id = reusable_element(samples, identifier, element_id)
            element = next((row for row in design["elements"] if row["id"] == element_id), None)
            if element is None:
                raise ValueError(f"没有这个元素：{element_id}")
            namespace = "{http://www.w3.org/2000/svg}"
            ET.register_namespace("", namespace[1:-1])
            source = ET.parse(folder / design["asset"]).getroot()
            geometry = next(group for group in source.findall(f"{namespace}g")
                            if group.get("id") == element_id)
            definitions = source.find(f"{namespace}defs")
            return "\n".join([
                "在透明背景上绘制一个可复用的 PPT 矢量设计元素。仅按下方描述绘制该元素，保持形状和线条比例。",
                "参考画布以像素计，边界顺序为 x、y、宽、高。单独输出时保留宽高比。",
                json.dumps(element, ensure_ascii=False, indent=2),
                "沿用下方矢量轮廓与填充。",
                ET.tostring(geometry, encoding="unicode").strip(),
                *(["渐变定义：", ET.tostring(definitions, encoding="unicode").strip()]
                  if definitions is not None else []),
            ])
        lines = [
            *directions,
            "使用下面的参考画布与坐标。占位块留在给定内容区，图形颜色按字段分配。",
            json.dumps({key: design[key] for key in ("canvas", "bounds_order", "slots", "elements",
                                                      "composition", "visual_balance")},
                       ensure_ascii=False, indent=2),
        ]
        sources = [source for source in [design.get("source_asset"), *design.get("also_seen_in", [])] if source]
        aliases = [alias for source in sources for alias in identical_assets(db, source)]
        for source in dict.fromkeys([*sources, *aliases]):
            notes = dict(db.execute(
                "SELECT section, text FROM note WHERE asset_id=? AND provenance=?",
                (source, STUDY_FILE)))
            samples = notes.get("字色对应SVG", "").split(" | ")
            if identifier in samples and (color := notes.get("文字配色")):
                review = notes.get("字色核对状态", "原图取样")
                lines.append(f"素材 {source} 的字色参考（{review}）：{color}")
        return "\n".join(lines)
    if element_id:
        raise ValueError("按元素 ID 提取提示词需要已描绘的矢量样本。")
    notes = {topic: detail for topic, detail in db.execute(
        "SELECT section, text FROM note WHERE asset_id=? AND provenance = ?",
        (identifier, STUDY_FILE))}
    if not notes:
        raise ValueError(f"没有可提取提示词的图集观察：{identifier}")
    lines = [*directions, "位置与比例采用文字中能确定的范围。",
             f"页面布局与阅读顺序：{notes['页面设计']}",
             f"图外元素及其用途：{notes['元素设计']}"]
    if color := notes.get("文字配色"):
        lines.append(f"原图文字配色（近似取样，随当前主题调整）：{color}")
    if samples := notes.get("字色对应SVG"):
        lines.append(f"同素材的 SVG 骨架参考：{samples}")
    if review := notes.get("字色核对状态"):
        lines.append(f"字色与 SVG 的核对情况：{review}")
    return "\n".join(lines)


def build(root, catalog):
    fresh = catalog.with_suffix(".building")
    fresh.unlink(missing_ok=True)
    with closing(sqlite3.connect(fresh)) as db, db:
        db.row_factory = sqlite3.Row
        db.execute("PRAGMA foreign_keys=ON")
        db.executescript(SCHEMA)
        db.executemany("INSERT INTO asset VALUES (?, ?, ?, ?, ?, ?, ?, ?)", source_rows(root))
        add_existing_notes(db, root)
        add_guides(db)
        add_album_notes(db)
    fresh.replace(catalog)


def report(db):
    result = {}
    for row in db.execute("SELECT source, phase, COUNT(*) AS assets, COUNT(DISTINCT work_id) AS works "
                          "FROM asset GROUP BY source, phase ORDER BY source, phase"):
        result.setdefault(row["source"], {})[row["phase"]] = {"素材": row["assets"], "作品": row["works"]}
    result["总记录"] = db.execute("SELECT COUNT(*) FROM asset").fetchone()[0]
    result["不同文件内容"] = db.execute("SELECT COUNT(DISTINCT sha256) FROM asset").fetchone()[0]
    result["已有页面或元素拆解的素材"] = db.execute(
        "SELECT COUNT(DISTINCT asset_id) FROM note WHERE section IN ('页面设计','元素设计')").fetchone()[0]
    result["图集的逐图记录"] = dict(db.execute(
        "SELECT provenance, COUNT(DISTINCT asset_id) FROM note WHERE provenance = ? GROUP BY provenance",
        (STUDY_FILE,)))
    result["已描绘的矢量样本"] = len(element_samples())
    result["设计资料章节"] = db.execute("SELECT COUNT(*) FROM guide").fetchone()[0]
    return result


def asset_json(db, root, row):
    item = dict(row)
    item.pop("sha256", None)
    item["path"] = str(root / item["path"])
    item["notes"] = [dict(note) for note in db.execute(
        "SELECT section, text, provenance FROM note WHERE asset_id=? ORDER BY section", (row["asset_id"],))]
    return item


def identical_assets(db, identifier):
    return [row[0] for row in db.execute(
        "SELECT alias.asset_id FROM asset AS alias JOIN asset AS source ON source.sha256=alias.sha256 "
        "WHERE source.asset_id=? AND alias.asset_id<>source.asset_id ORDER BY alias.asset_id", (identifier,))]


def show(db, root, ident):
    rows = db.execute("SELECT * FROM asset WHERE asset_id=? OR work_id=? ORDER BY phase, asset_id", (ident, ident))
    result = [asset_json(db, root, row) for row in rows]
    if len(result) == 1:
        result[0]["same_file_content"] = identical_assets(db, ident)
        source_ids = {ident, *result[0]["same_file_content"]}
        result[0]["vector_samples"] = [
            {"id": sample_id, "svg": str(folder / sample["asset"])}
            for sample_id, (folder, sample) in element_samples().items()
            if source_ids.intersection([sample.get("source_asset"), *sample.get("also_seen_in", [])])
        ]
        shared = [
            {"sample": sample_id, "element": element["id"], "name": element["name"]}
            for sample_id, (_, sample) in element_samples().items()
            for element in sample["elements"]
            if source_ids.intersection(element.get("shared_sources", ()))
        ]
        if shared:
            result[0]["shared_components"] = shared
    return result


def search(db, root, phrase, limit):
    pattern = f"%{phrase}%"
    notes = db.execute("SELECT DISTINCT asset.* FROM asset JOIN note USING(asset_id) "
                       "WHERE note.text LIKE ? OR note.section LIKE ? ORDER BY asset.asset_id LIMIT ?",
                       (pattern, pattern, limit))
    guides = db.execute("SELECT path, heading, "
                        "SUBSTR(body, MAX(1,INSTR(body,?)-55),220) AS excerpt FROM guide "
                        "WHERE heading LIKE ? OR body LIKE ? ORDER BY path, heading LIMIT ?",
                        (phrase, pattern, pattern, limit))
    titles = db.execute("SELECT work_id, title, source, COUNT(*) AS files FROM asset "
                        "WHERE title LIKE ? GROUP BY work_id ORDER BY work_id LIMIT ?", (pattern, limit))
    return {"页面与元素拆解": [asset_json(db, root, row) for row in notes],
            "设计资料": [dict(row) for row in guides], "作品": [dict(row) for row in titles]}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--root", type=Path, default=ROOT)
    commands = parser.add_subparsers(dest="command", required=True)
    commands.add_parser("build")
    commands.add_parser("sync-study")
    commands.add_parser("stats")
    lookup = commands.add_parser("show")
    lookup.add_argument("identifier")
    find = commands.add_parser("search")
    find.add_argument("phrase")
    find.add_argument("--limit", type=int, default=12)
    prompt = commands.add_parser("prompt")
    prompt.add_argument("identifier")
    prompt.add_argument("--element")
    commands.add_parser("elements")
    commands.add_parser("vector-coverage")
    export = commands.add_parser("export-element")
    export.add_argument("sample")
    export.add_argument("element")
    export.add_argument("output", type=Path)
    skeleton = commands.add_parser("export-skeleton")
    skeleton.add_argument("sample")
    skeleton.add_argument("output", type=Path)
    candidates = commands.add_parser("element-candidates")
    candidates.add_argument("element")
    args = parser.parse_args()
    root = args.root.resolve()
    catalog = root / CATALOG
    if args.command in ("export-element", "export-skeleton"):
        try:
            samples = element_samples()
            if args.command == "export-element":
                folder, design, element_id = reusable_element(samples, args.sample, args.element)
                export_component(folder, design, element_id, args.output)
            else:
                folder, design = samples[args.sample]
                export_skeleton(folder, design, args.output)
        except (KeyError, ValueError, OSError) as error:
            parser.exit(1, f"{error}\n")
        return
    if args.command == "elements":
        print(json.dumps([{"id": identity, "path": str(folder / "elements.json"),
                           "elements": len(sample["elements"])}
                          for identity, (folder, sample) in element_samples().items()],
                         ensure_ascii=False, indent=2))
        return
    if args.command == "build":
        build(root, catalog)
    if not catalog.is_file():
        parser.exit(1, "Design catalog is missing. Run the build command.\n")
    with closing(sqlite3.connect(catalog)) as db:
        db.row_factory = sqlite3.Row
        if args.command == "search":
            result = search(db, root, args.phrase, args.limit)
        elif args.command == "show":
            result = show(db, root, args.identifier)
        elif args.command == "vector-coverage":
            result = vector_coverage(db)
        elif args.command == "element-candidates":
            try:
                result = component_candidates(db, root, args.element)
            except ValueError as error:
                parser.exit(1, f"{error}\n")
        elif args.command == "prompt":
            try:
                print(design_prompt(db, args.identifier, args.element))
            except ValueError as error:
                parser.exit(1, f"{error}\n")
            return
        else:
            if args.command == "sync-study":
                with db:
                    add_album_notes(db)
            result = report(db)
        print(json.dumps(result, ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()


