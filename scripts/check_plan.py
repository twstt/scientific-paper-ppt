"""Validate research-slide plan metadata; does not validate the paper itself."""
import argparse
import json
from pathlib import Path

CHAPTERS = ("研究背景和意义", "研究方法和内容", "研究结果", "总结和讨论")
KINDS = {"cover", "toc", "background", "methods", "result", "discussion", "backup"}
CHAPTER_FOR = dict(zip(("background", "methods", "result", "discussion"), CHAPTERS))



def check_layout(slide):
    """Structural gate only; coordinates and relationships are author declarations."""
    issues = []
    layout = slide.get("layout")
    if not isinstance(layout, dict):
        return ["缺逐页排版计划 layout"]
    for key in ("focal", "relationship", "skeleton", "adaptation", "if_sparse", "if_crowded", "spacing"):
        if not nonempty(layout.get(key)):
            issues.append(f"layout.{key} 缺具体排版决定")
    ids = []
    for group in slide.get("groups", []):
        if not isinstance(group, dict):
            continue
        gid = group.get("id")
        if not nonempty(gid) or gid in ids:
            issues.append("证据组 id 缺失或重复")
            continue
        ids.append(gid)
        if not nonempty(group.get("boundary")):
            issues.append(f"{gid} 缺模型、样本、条件或比较范围")
        figs = group.get("figures", [])
        if not isinstance(figs, list):
            continue
        if figs and not sum(isinstance(f, dict) and f.get("priority") == "primary" for f in figs):
            issues.append(f"{gid} 缺主证据")
        seen = set()
        for f in figs:
            if not isinstance(f, dict):
                continue
            panel = f.get("panel")
            if not nonempty(panel) or panel in seen:
                issues.append(f"{gid} 面板编号缺失或重复")
                continue
            seen.add(panel)
            if f.get("priority") not in ("primary", "support", "optional"):
                issues.append(f"{gid}/{panel} 缺有效证据优先级")
            if not nonempty(f.get("contribution")) or not nonempty(f.get("must_read")):
                issues.append(f"{gid}/{panel} 缺独立贡献或放映时必读信息")
            box = f.get("box")
            if not valid_box(box):
                issues.append(f"{gid}/{panel} 需记录归一化 [x,y,w,h]，不可越界")
            elif 2 * box[2] * box[3] >= 1 - 1e-9:
                issues.append(f"{gid}/{panel} 单幅图达到或超过半页")
    order = layout.get("reading_order")
    if not isinstance(order, list) or not order or not all(nonempty(x) for x in order):
        issues.append("layout.reading_order 缺可跟随的阅读顺序")
    elif any(gid not in order for gid in ids):
        issues.append("reading_order 必须含每一个证据组 ID")
    regions = layout.get("regions")
    if not isinstance(regions, list) or not regions:
        issues.append("缺正文区块与占位尺寸")
    else:
        for i, region in enumerate(regions, 1):
            if not isinstance(region, dict) or not nonempty(region.get("purpose")) or not valid_box(region.get("box")):
                issues.append(f"第 {i} 个区块缺用途或有效 [x,y,w,h]")
    return issues


def nonempty(value):
    return isinstance(value, str) and bool(value.strip())


def valid_box(box):
    return (
        isinstance(box, list) and len(box) == 4
        and all(type(v) in (float, int) and 0 <= v <= 1 for v in box)
        and box[2] > 0 and box[3] > 0
        and box[0] + box[2] <= 1 + 1e-9 and box[1] + box[3] <= 1 + 1e-9
    )


def check(data, legacy=False):
    errors = []
    if not isinstance(data, dict):
        return ["顶层必须是对象"]
    if not str(data.get("source", "") or "").strip():
        errors.append("缺少论文 DOI、路径或用户材料定位")
    slides = data.get("slides")
    if not isinstance(slides, list) or not slides:
        return errors + ["slides 必须是非空列表"]
    for i, slide in enumerate(slides, 1):
        def require(condition, explanation):
            if not condition:
                errors.append(f"P{i:02}: {explanation}")
        if not isinstance(slide, dict):
            require(False, "页面必须是对象")
            continue
        kind = slide.get("kind")
        require(slide.get("page") == i, "页码必须连续且与顺序一致")
        require(isinstance(kind, str) and kind in KINDS, "页面类型无效")
        if isinstance(kind, str) and kind in CHAPTER_FOR:
            require(slide.get("chapter") == CHAPTER_FOR[kind], "当前章节名不符")
        require(not slide.get("second_header"), "正文不得有第二页顶标题")
        if kind == "toc":
            require(slide.get("chapters") == list(CHAPTERS), "目录四章名称或顺序不符")
        basis = slide.get("basis")
        if isinstance(basis, dict) and basis.get("mode") == "custom":
            require(nonempty(basis.get("reason")) and nonempty(basis.get("structure"))
                    and isinstance(basis.get("candidates"), list) and bool(basis["candidates"])
                    and all(map(nonempty, basis["candidates"])), "自主构图须记录已查候选、理由和构图关系")
        else:
            require(isinstance(basis, dict) and all(str(basis.get(k) or "").strip() for k in ("id", "svg", "observation", "structure")), "缺整页 SVG、观察记录或继承关系")
            if isinstance(basis, dict):
                require(str(basis.get("svg", "")).lower().endswith(".svg"), "版式参考应为 SVG")
        groups = slide.get("groups", [])
        require(isinstance(groups, list), "groups 必须是列表")
        if not isinstance(groups, list):
            continue
        if kind == "result":
            require(bool(groups), "结果页至少一组证据")
        for gi, group in enumerate(groups, 1):
            if not isinstance(group, dict):
                require(False, f"证据组 {gi} 不是对象")
                continue
            require(bool(str(group.get("claim") or "").strip()), f"组 {gi} 缺投影文字")
            require(bool(str(group.get("source") or "").strip()), f"组 {gi} 缺原文定位")
            require(group.get("mode") in ("quote", "translation", "paraphrase"), f"组 {gi} 文案类型无效")
            figures = group.get("figures", [])
            require(isinstance(figures, list), f"组 {gi} figures 必须是列表")
            if not isinstance(figures, list):
                continue
            if kind == "result":
                require(bool(figures), f"结果组 {gi} 缺原始图")
            for fi, fig in enumerate(figures, 1):
                require(isinstance(fig, dict) and fig.get("original") is True and all(str(fig.get(k) or "").strip() for k in ("panel", "source", "role", "comparison")), f"组 {gi} 面板 {fi} 缺原图标记、定位、作用或比较对象")
        if not legacy and isinstance(kind, str) and kind in CHAPTER_FOR:
            for issue in check_layout(slide):
                require(False, issue)
    limit = data.get("expected_result_pages")
    if limit is not None and sum(isinstance(s, dict) and s.get("kind") == "result" for s in slides) != limit:
        errors.append(f"结果页数与指定值 {limit} 不符")
    return errors


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("plan", type=Path)
    parser.add_argument("--legacy", action="store_true", help="仅为历史计划查结构；不能用于新计划放行")
    args = parser.parse_args()
    try:
        errors = check(json.loads(args.plan.read_text(encoding="utf-8-sig")), legacy=args.legacy)
    except (OSError, ValueError) as exc:
        parser.exit(2, str(exc) + "\n")
    if errors:
        for issue in errors:
            print(issue)
        raise SystemExit(1)
    print(("历史结构检查完成，不作为交付放行。" if args.legacy else "通过：证据与逐页排版计划结构合格。") + "仍需核对原文、SVG 和实际渲染。")


if __name__ == "__main__":
    main()
