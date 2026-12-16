"""Personal visual style library for the scientific-paper-ppt skill.

A style is a reusable set of visual tokens — canvas, colours, type scale,
header/footer components and layout motifs — plus the reference images it was
derived from.  Tokens export into a deck's spec_lock.md, so the existing
seven-step gates keep working unchanged.
"""
import argparse
import hashlib
import json
import os
import re
import shutil
from datetime import datetime
from pathlib import Path
from tempfile import NamedTemporaryFile

DATA_ROOT = Path(os.environ.get("LOCALAPPDATA") or os.environ.get("XDG_DATA_HOME")
                 or (Path.home() / ".local/share")) / "scientific-paper-ppt"
_LIB = os.environ.get("SCIENTIFIC_PPT_STYLE_HOME")
LIB = Path(_LIB).expanduser() if _LIB else DATA_ROOT / "style-library"
INDEX = LIB / "index.json"
KIND = "scientific-ppt-visual-style"
INDEX_KIND = "scientific-ppt-visual-style-library"
CORE_COLORS = ("bg", "primary", "text", "accent")
SIZE_CHAIN = ("display", "title", "heading", "body", "caption")
SIZE_ORDER = ("display", "toc_heading", "toc_item", "title", "heading", "lead",
              "body_large", "body", "caption_large", "caption", "caption_small",
              "annotation")
ROLES = {"header_nav", "page_number", "title", "divider", "panel", "badge", "band", "marker"}
SECTIONS = {"cover", "toc", "background", "methods", "results", "summary", "closing"}
HEX = re.compile(r"^#[0-9A-Fa-f]{6}$")
IDENT = re.compile(r"^SL-\d{2,3}$")
ROLE = re.compile(r"^[a-z][a-z0-9_]{1,23}$")


def need(ok, msg):
    if not ok:
        raise ValueError(msg)


def nonempty(v):
    return isinstance(v, str) and bool(v.strip())


def sha(path):
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()


def stamp():
    return datetime.now().astimezone().isoformat(timespec="seconds")


def read_json(path):
    return json.loads(Path(path).read_text(encoding="utf-8-sig"))


def write_json(path, data):
    path.parent.mkdir(parents=True, exist_ok=True)
    tmp = None
    try:
        with NamedTemporaryFile(mode="w", encoding="utf-8", dir=path.parent,
                                delete=False, prefix=".style-") as handle:
            json.dump(data, handle, ensure_ascii=False, indent=2)
            handle.write("\n")
            tmp = Path(handle.name)
        from fsutil import replace_with_retry
        replace_with_retry(tmp, path)
        tmp = None
    finally:
        if tmp is not None and tmp.exists():
            tmp.unlink()


def luminance(color):
    channel = [int(color[i:i + 2], 16) / 255 for i in (1, 3, 5)]
    lin = [c / 12.92 if c <= 0.03928 else ((c + 0.055) / 1.055) ** 2.4 for c in channel]
    return 0.2126 * lin[0] + 0.7152 * lin[1] + 0.0722 * lin[2]


def contrast(fg, bg):
    a, b = luminance(fg), luminance(bg)
    return (max(a, b) + 0.05) / (min(a, b) + 0.05)


def validate_colors(colors):
    need(isinstance(colors, dict) and colors, "缺 colors")
    for role, value in colors.items():
        need(ROLE.fullmatch(role), f"颜色角色名须小写英文：{role}")
        need(isinstance(value, str) and HEX.fullmatch(value), f"{role} 须为 #RRGGBB")
        colors[role] = value.upper()
    for role in CORE_COLORS:
        need(role in colors, f"缺核心颜色角色：{role}")
    for role, floor in (("text", 4.5), ("primary", 4.5), ("accent", 3.0), ("muted", 3.0)):
        if role in colors:
            got = contrast(colors[role], colors["bg"])
            need(got >= floor, f"{role} 对 bg 对比度 {got:.2f}:1 低于 {floor}:1，投影会发虚")
    if "band" in colors and "band_text" in colors:
        got = contrast(colors["band_text"], colors["band"])
        need(got >= 4.5, f"band_text 压在 band 上只有 {got:.2f}:1，带上文字会糊")


def validate_type(typography):
    need(isinstance(typography, dict), "缺 typography")
    fonts = typography.get("fonts")
    need(isinstance(fonts, dict), "typography 须含 fonts")
    for role in ("title", "body"):
        need(nonempty(fonts.get(role)), f"缺 {role} 字体")
        fonts[role] = fonts[role].strip()
    if fonts.get("fallback") is not None:
        need(nonempty(fonts["fallback"]), "fallback 字体不能为空")
        fonts["fallback"] = fonts["fallback"].strip()
    sizes = typography.get("sizes")
    need(isinstance(sizes, dict) and sizes, "typography 须含 sizes")
    for name, value in sizes.items():
        need(ROLE.fullmatch(name), f"字号名须小写英文：{name}")
        need(type(value) in (int, float) and 6 <= value <= 200, f"{name} 字号不合理：{value}")
    for name in ("display", "title", "body", "caption"):
        need(name in sizes, f"缺字号：{name}")
    need(sizes["body"] >= 14, f"正文字号 {sizes['body']}px 低于投影下限 14px")
    need(sizes["caption"] >= 11, f"图注字号 {sizes['caption']}px 低于 11px")
    chain = [(name, sizes[name]) for name in SIZE_CHAIN if name in sizes]
    for (a, va), (b, vb) in zip(chain, chain[1:]):
        need(va > vb, f"字级层级倒挂：{a} {va} 不大于 {b} {vb}")


def validate_components(components, canvas):
    need(isinstance(components, list) and components, "须登记复用组件（页眉、页码等）")
    width, height = canvas["width"], canvas["height"]
    for item in components:
        need(isinstance(item, dict), "组件须是对象")
        need(nonempty(item.get("name")), "组件缺名字")
        need(item.get("role") in ROLES, f"组件 role 不在词汇表：{item.get('role')}")
        box = item.get("geometry")
        need(isinstance(box, dict), f"{item['name']} 缺 geometry")
        for edge in ("x", "y", "w", "h"):
            need(type(box.get(edge)) in (int, float), f"{item['name']} 的 geometry.{edge} 须是数字")
        need(box["w"] > 0 and box["h"] > 0, f"{item['name']} 尺寸须为正")
        need(box["x"] >= 0 and box["y"] >= 0, f"{item['name']} 超出画布左上")
        need(box["x"] + box["w"] <= width + 0.5 and box["y"] + box["h"] <= height + 0.5,
             f"{item['name']} 超出画布右下")
        rules = item.get("rules")
        need(isinstance(rules, list) and rules and all(map(nonempty, rules)),
             f"{item['name']} 须写清使用规则")


def validate_style(style):
    need(style.get("schema") == 1 and style.get("kind") == KIND, "风格文件类型不符")
    need(isinstance(style.get("id"), str) and IDENT.fullmatch(style["id"]), "风格编号须形如 SL-01")
    need(nonempty(style.get("name")), "风格须有名字")
    need(type(style.get("version")) is int and style["version"] >= 1, "version 须是正整数")
    need(style.get("status") in ("draft", "approved", "retired"), "status 取值不合法")
    canvas = style.get("canvas")
    need(isinstance(canvas, dict), "缺 canvas")
    for key in ("width", "height"):
        need(type(canvas.get(key)) is int and canvas[key] > 0, f"canvas.{key} 须是正整数")
    need(isinstance(canvas.get("viewBox"), str) and
         canvas["viewBox"] == f"0 0 {canvas['width']} {canvas['height']}",
         "viewBox 须与画布尺寸一致")
    validate_colors(style.setdefault("colors", {}))
    validate_type(style.setdefault("typography", {}))
    validate_components(style.setdefault("components", []), canvas)
    motifs = style.get("motifs")
    need(isinstance(motifs, list) and motifs, "须登记版式母题；没有母题等于没有风格")
    for motif in motifs:
        need(isinstance(motif, dict) and nonempty(motif.get("name")), "母题缺名字")
        applies = motif.get("applies_to")
        need(isinstance(applies, list) and applies and set(applies) <= SECTIONS,
             f"母题 {motif['name']} 的 applies_to 须取自 {sorted(SECTIONS)}")
        order = motif.get("reading_order")
        need(isinstance(order, list) and len(order) >= 2 and all(map(nonempty, order)),
             f"母题 {motif['name']} 须写两句以上的看图顺序")
    rules = style.get("rules")
    need(isinstance(rules, list) and rules and all(map(nonempty, rules)),
         "须写本样式自己的硬约束")
    evidence = style.get("evidence")
    need(isinstance(evidence, dict), "缺 evidence")
    if style["status"] == "approved":
        need(nonempty(style.get("approved_by")), "已认可样式须记录用户确认来源")
        need((evidence.get("refs") or evidence.get("previews")),
             "已认可样式须至少一张来源图或外观预览")
        need(nonempty(evidence.get("note")), "须写明这张样式的来源")


def library_index():
    if not INDEX.is_file():
        return {"schema": 1, "kind": INDEX_KIND, "styles": []}
    data = read_json(INDEX)
    need(data.get("kind") == INDEX_KIND, f"{INDEX} 不是本风格库索引")
    return data


def refresh_index():
    entries = []
    if LIB.is_dir():
        for folder in sorted(LIB.glob("SL-*")):
            file = folder / "style.json"
            if not file.is_file():
                continue
            style = read_json(file)
            entries.append({"id": style["id"], "name": style["name"],
                            "status": style["status"], "version": style["version"],
                            "tags": style.get("tags", []), "updated": style.get("updated", ""),
                            "file": f"{style['id']}/style.json"})
    data = {"schema": 1, "kind": INDEX_KIND,
            "generated": stamp(), "styles": entries}
    write_json(INDEX, data)
    return data


def load_style(ident):
    need(isinstance(ident, str) and IDENT.fullmatch(ident), "风格编号须形如 SL-01")
    file = LIB / ident / "style.json"
    need(file.is_file(), f"风格库里没有 {ident}；先 list 看看有哪些")
    return read_json(file)


def copy_images(style, ident, refs=(), previews=()):
    evidence = style.setdefault("evidence", {})
    for kind, items in (("refs", refs), ("previews", previews)):
        bucket = evidence.setdefault(kind, [])
        for raw in items:
            src = Path(raw)
            need(src.is_file(), f"找不到图片：{raw}")
            dest = LIB / ident / kind / src.name
            dest.parent.mkdir(parents=True, exist_ok=True)
            if src.resolve() != dest.resolve():
                shutil.copy2(src, dest)
            entry = {"file": f"{kind}/{dest.name}", "sha256": sha(dest)}
            if entry not in bucket:
                bucket.append(entry)
    return style


def create(style, ident, name, refs=(), previews=(), tags=(), note=""):
    need(isinstance(style, dict), "风格定义须是 JSON 对象")
    ident = ident or style.get("id")
    need(isinstance(ident, str) and IDENT.fullmatch(ident), "风格编号须形如 SL-01")
    name = name or style.get("name")
    need(nonempty(name), "风格须有名字")
    need(not (LIB / ident / "style.json").exists(), f"{ident} 已存在；改版请用 revise")
    kept = {k: v for k, v in style.items()
            if k in ("canvas", "colors", "typography", "components", "motifs",
                     "rules", "evidence", "tags")}
    kept.update({"schema": 1, "kind": KIND, "id": ident, "name": name.strip(),
                 "version": 1, "status": "draft", "approved_by": "",
                 "created": stamp(), "updated": stamp(),
                 "tags": [t for t in (tags or kept.get("tags") or []) if nonempty(t)]})
    kept.setdefault("canvas", {"format": "ppt169", "width": 1280, "height": 720,
                               "viewBox": "0 0 1280 720"})
    evidence = kept.setdefault("evidence", {})
    if note and not nonempty(evidence.get("note")):
        evidence["note"] = note
    copy_images(kept, ident, refs, previews)
    validate_style(kept)
    write_json(LIB / ident / "style.json", kept)
    refresh_index()
    return kept


def revise(ident, source, refs=(), previews=(), note=""):
    current = load_style(ident)
    fresh = read_json(source) if source else {}
    need(isinstance(fresh, dict), "改版定义须是 JSON 对象")
    merged = {k: v for k, v in current.items()}
    for key in ("canvas", "colors", "typography", "components", "motifs", "rules", "evidence"):
        if key in fresh:
            merged[key] = fresh[key]
    merged["version"] = current["version"] + 1
    merged["status"] = "draft"
    merged["approved_by"] = ""
    merged["updated"] = stamp()
    if note:
        merged.setdefault("evidence", {})["note"] = note
    copy_images(merged, ident, refs, previews)
    validate_style(merged)
    write_json(LIB / ident / "style.json", merged)
    refresh_index()
    return merged


def approve(ident, by):
    style = load_style(ident)
    need(nonempty(by), "须登记用户确认来源")
    style["status"] = "approved"
    style["approved_by"] = by.strip()
    style["updated"] = stamp()
    validate_style(style)
    write_json(LIB / ident / "style.json", style)
    refresh_index()
    return style


def parse_lock(path):
    path = Path(path)
    need(path.is_file(), f"找不到 spec_lock：{path}")
    colors, typography, section = {}, {}, None
    for raw in path.read_text(encoding="utf-8-sig").splitlines():
        line = raw.strip()
        if line.startswith("## "):
            section = line[3:].strip().lower()
            continue
        if not line.startswith("- "):
            continue
        key, _, value = line[2:].partition(":")
        key, value = key.strip(), value.strip()
        if not value:
            continue
        if section == "colors":
            colors[key] = value.upper()
        elif section == "typography":
            typography[key] = value
    return colors, typography


def tokens_markdown(style):
    lines = [f"<!-- visual-style: {style['id']} {style['name']} v{style['version']} -->",
             "## colors"]
    for role, value in style["colors"].items():
        lines.append(f"- {role}: {value}")
    lines.append("## typography")
    fonts = style["typography"]["fonts"]
    lines.append(f"- font_family: {fonts['body']}")
    lines.append(f"- title_family: {fonts['title']}")
    lines.append(f"- body_family: {fonts['body']}")
    sizes = style["typography"]["sizes"]
    ordered = [n for n in SIZE_ORDER if n in sizes] + [n for n in sizes if n not in SIZE_ORDER]
    for name in ordered:
        lines.append(f"- {name}: {sizes[name]}")
    lines.append("## icons")
    decoration = "、".join(c["name"] for c in style["components"])
    lines.append(f"- decoration: {decoration}")
    return "\n".join(lines) + "\n"


def export(ident, out=None):
    style = load_style(ident)
    text = tokens_markdown(style)
    if out is None:
        print(text, end="")
        return style, None
    folder = Path(out)
    folder.mkdir(parents=True, exist_ok=True)
    md, js = folder / "style.tokens.md", folder / "style.tokens.json"
    md.write_text(text, encoding="utf-8")
    write_json(js, {"style_id": style["id"], "name": style["name"],
                    "version": style["version"], "status": style["status"],
                    "canvas": style["canvas"], "colors": style["colors"],
                    "typography": style["typography"],
                    "components": style["components"], "motifs": style["motifs"],
                    "rules": style["rules"], "source_sha256": sha(LIB / ident / "style.json")})
    return style, (md, js)


def check(ident, spec_lock):
    style = load_style(ident)
    colors, typography = parse_lock(spec_lock)
    need(colors, f"{spec_lock} 没有可读的 ## colors 段")
    problems = []
    for role, value in style["colors"].items():
        if role not in colors:
            problems.append(f"spec_lock 缺颜色 {role}（{style['id']} 规定 {value}）")
        elif colors[role] != value:
            problems.append(f"{role} 是 {colors[role]}，{style['id']} 是 {value}")
    sizes = style["typography"]["sizes"]
    for name, value in sizes.items():
        if name not in typography:
            problems.append(f"spec_lock 缺字号 {name}（{value}）")
            continue
        try:
            if abs(float(typography[name]) - float(value)) > 1e-6:
                problems.append(f"字号 {name} 是 {typography[name]}，{style['id']} 是 {value}")
        except ValueError:
            problems.append(f"字号 {name} 无法解析：{typography[name]}")
    need(not problems, "与本稿声明样式不符：" + "；".join(problems))
    return len(problems)


def import_lock(path, ident, name=None, tags=(), note=""):
    colors, typography = parse_lock(path)
    need(colors, f"{path} 没有可读的 ## colors 段")
    sizes = {}
    for key, value in typography.items():
        if key.endswith("_family"):
            continue
        try:
            sizes[key] = float(value) if "." in value else int(value)
        except ValueError:
            continue
    fonts = {"title": typography.get("title_family") or typography.get("font_family") or "",
             "body": typography.get("body_family") or typography.get("font_family") or "",
             "fallback": "Arial"}
    need(nonempty(fonts["title"]) and nonempty(fonts["body"]), "该 spec_lock 没写字体族")
    style = {"colors": colors,
             "typography": {"fonts": fonts, "sizes": sizes},
             "canvas": {"format": "ppt169", "width": 1280, "height": 720,
                        "viewBox": "0 0 1280 720"},
             "components": [{"name": "页眉带", "role": "header_nav",
                             "geometry": {"x": 0, "y": 0, "w": 1280, "h": 60},
                             "rules": ["从原稿 spec_lock 导入，几何待按实稿复核"]},
                            {"name": "圆形页码", "role": "page_number",
                             "geometry": {"x": 1200, "y": 674, "w": 28, "h": 28},
                             "rules": ["从原稿 spec_lock 导入，几何待按实稿复核"]}],
             "motifs": [{"name": "待补", "applies_to": ["results"],
                         "reading_order": ["待补", "待补"],
                         "notes": "导入只带令牌；母题须按实稿补齐"}],
             "rules": ["由 spec_lock 导入，母题与组件几何须人工复核后才算可用"],
             "evidence": {"note": note or f"从 {Path(path).name} 导入"}}
    return create(style, ident, name, tags=tags, note=note)


def init():
    LIB.mkdir(parents=True, exist_ok=True)
    data = refresh_index()
    return data


def list_styles():
    data = library_index()
    if not data["styles"]:
        print(f"风格库还是空的：{LIB}")
        return data
    for item in data["styles"]:
        tags = ",".join(item.get("tags") or [])
        print(f"{item['id']}  v{item['version']:<3}{item['status']:<9}"
              f"{item['name']}  {tags}".rstrip())
    return data


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    sub = parser.add_subparsers(dest="command", required=True)
    sub.add_parser("init", help="建立空库与索引")
    sub.add_parser("list", help="列出全部样式")
    sub.add_parser("index", help="按现有 style.json 重建索引")
    show = sub.add_parser("show", help="打印一条样式的完整定义")
    show.add_argument("id")
    add = sub.add_parser("add", help="登记一条新样式")
    add.add_argument("--id", required=True)
    add.add_argument("--name", required=True)
    add.add_argument("--from", dest="source", help="风格定义 JSON")
    add.add_argument("--ref", action="append", default=[], help="参考图，可重复")
    add.add_argument("--preview", action="append", default=[], help="外观预览图，可重复")
    add.add_argument("--tag", action="append", default=[])
    add.add_argument("--note", default="")
    imp = sub.add_parser("import", help="从已有 spec_lock.md 反推一条样式")
    imp.add_argument("--id", required=True)
    imp.add_argument("--name", required=True)
    imp.add_argument("spec_lock")
    imp.add_argument("--tag", action="append", default=[])
    imp.add_argument("--note", default="")
    rev = sub.add_parser("revise", help="改版并升 version，状态退回 draft")
    rev.add_argument("id")
    rev.add_argument("--from", dest="source")
    rev.add_argument("--ref", action="append", default=[])
    rev.add_argument("--preview", action="append", default=[])
    rev.add_argument("--note", default="")
    app = sub.add_parser("approve", help="标记为用户已认可的样式")
    app.add_argument("id")
    app.add_argument("--by", required=True, help="用户确认来源")
    exp = sub.add_parser("export", help="导出 spec_lock 令牌")
    exp.add_argument("id")
    exp.add_argument("--out", type=Path)
    chk = sub.add_parser("check", help="核对某稿 spec_lock 是否仍符合声明样式")
    chk.add_argument("id")
    chk.add_argument("spec_lock")
    try:
        args = parser.parse_args()
        if args.command == "init":
            data = init()
            print(f"风格库已就绪：{LIB}")
            print(f"现有样式 {len(data['styles'])} 条")
        elif args.command == "list":
            list_styles()
        elif args.command == "index":
            print(f"索引已重建：{len(refresh_index()['styles'])} 条")
        elif args.command == "show":
            print(json.dumps(load_style(args.id), ensure_ascii=False, indent=2))
        elif args.command == "add":
            style = create(read_json(args.source) if args.source else {},
                           args.id, args.name, args.ref, args.preview,
                           args.tag, args.note)
            print(f"已登记 {style['id']} v{style['version']}（{style['status']}）：{LIB / style['id']}")
        elif args.command == "import":
            style = import_lock(args.spec_lock, args.id, args.name, args.tag, args.note)
            print(f"已从 spec_lock 导入 {style['id']} v1；母题与组件几何仍待人工复核")
        elif args.command == "revise":
            style = revise(args.id, args.source, args.ref, args.preview, args.note)
            print(f"{style['id']} 已升到 v{style['version']}，状态退回 draft")
        elif args.command == "approve":
            style = approve(args.id, args.by)
            print(f"{style['id']} 已标记为用户认可样式（来源：{style['approved_by']}）")
        elif args.command == "export":
            style, files = export(args.id, args.out)
            if files:
                print(f"{style['id']} 令牌已导出：{files[0]}")
        else:
            check(args.id, args.spec_lock)
            print(f"{args.spec_lock} 与 {args.id} 一致")
    except (ValueError, OSError, KeyError, json.JSONDecodeError) as exc:
        parser.exit(1, f"停止：{exc}\n")


if __name__ == "__main__":
    main()
