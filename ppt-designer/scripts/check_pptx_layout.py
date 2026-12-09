"""Measure text and layout in an exported PPTX using desktop PowerPoint."""

import argparse
import json
import shutil
import sys
import tempfile
from dataclasses import dataclass
from pathlib import Path


@dataclass(frozen=True)
class Box:
    left: float
    top: float
    width: float
    height: float

    @property
    def right(self):
        return self.left + self.width

    @property
    def bottom(self):
        return self.top + self.height


def outside(inner, outer):
    return max(0, outer.left - inner.left, inner.right - outer.right,
               outer.top - inner.top, inner.bottom - outer.bottom)


def shape_box(shape):
    return Box(shape.Left, shape.Top, shape.Width, shape.Height)


def add_issue(issues, code, shape, value, unit, action):
    issues.append({"code": code, "shape": shape, "value": round(value, 1),
                   "unit": unit, "action": action})


def check_text(shape, issues, skipped, error_type):
    if not shape.Visible:
        return
    if shape.Type == 6:  # msoGroup
        for child in shape.GroupItems:
            check_text(child, issues, skipped, error_type)
        return
    if not shape.HasTextFrame or not shape.TextFrame.HasText:
        return
    try:
        frame = shape.TextFrame2
        if abs(shape.Rotation % 360) > 0.1 or frame.Orientation != 1:
            skipped.append({"shape": shape.Name, "reason": "旋转或竖排文字需核对渲染"})
            return
        box = shape_box(shape)
        usable_width = box.width - frame.MarginLeft - frame.MarginRight
        usable_height = box.height - frame.MarginTop - frame.MarginBottom
        bounds = frame.TextRange
        # Extents remain comparable even if a group changes the origin.
        for code, extent, capacity in (
            ("text_width", bounds.BoundWidth, usable_width),
            ("text_height", bounds.BoundHeight, usable_height),
        ):
            if extent > capacity + 2:
                add_issue(issues, code, shape.Name, extent - capacity, "pt",
                          "检查文字是否溢出或触边，优先放宽文本框或精简文字")
    except error_type:
        skipped.append({"shape": shape.Name, "reason": "PowerPoint 未返回文字边界"})


def check_slide(slide, page, error_type):
    issues = []
    skipped = []
    content = []
    titles = [shape.Name for shape in slide.Shapes if shape.Name.startswith("标题:")]
    if not titles and slide.Shapes.HasTitle:
        titles = [slide.Shapes.Title.Name]

    for shape in slide.Shapes:
        check_text(shape, issues, skipped, error_type)
        if not shape.Visible or shape.Name.startswith("装饰:"):
            continue
        box = shape_box(shape)
        kind = shape.Type
        if (kind in (1, 11, 13) and box.width >= 0.98 * page.width
                and box.height >= 0.98 * page.height
                and not (shape.HasTextFrame and shape.TextFrame.HasText)
                and not shape.Name.startswith("主图:")):
            continue
        if abs(shape.Rotation % 360) <= 0.1:
            excess = outside(box, page)
            if excess > 2:
                add_issue(issues, "outside_slide", shape.Name, excess, "pt",
                          "核对裁切，必要时将对象移回画布")
        if box.width > 2 and box.height > 2:
            content.append((shape.Name, box, kind))

    body = [(name, box, kind) for name, box, kind in content if name not in titles]
    if body:
        lowest = max(body, key=lambda item: item[1].bottom)
        bottom_gap = (page.bottom - lowest[1].bottom) / page.height
        if bottom_gap > 0.20:
            add_issue(issues, "bottom_space", lowest[0], 100 * bottom_gap, "%",
                      "检查底部留白是否有意保留，可考虑放大或下移主体")
        title_boxes = [box for name, box, _ in content if name in titles]
        if title_boxes:
            title_bottom = max(box.bottom for box in title_boxes)
            nearest = min(body, key=lambda item: item[1].top)
            title_gap = (nearest[1].top - title_bottom) / page.height
            if title_gap > 0.10:
                add_issue(issues, "title_gap", nearest[0], 100 * title_gap, "%",
                          "核对标题和内容是否脱节，可上移图组或扩展主图")
        figures = [(name, box) for name, box, _ in body if name.startswith("主图:")]
        if not figures:
            figures = [(name, box) for name, box, kind in body if kind in (3, 11, 13)]
            if figures:
                figures = [max(figures, key=lambda item: item[1].width * item[1].height)]
        if figures:
            # A named figure can span multiple evidence panels.
            area = sum(box.width * box.height for _, box in figures) / (page.width * page.height)
            if area < 0.12:
                add_issue(issues, "small_figure", "、".join(name for name, _ in figures),
                          100 * area, "%", "核对主证据的投影可读性，可放大图位或减少相邻内容")
    return {"slide": slide.SlideIndex, "issues": issues, "skipped_text": skipped}


def inspect_deck(path, pages):
    from pywintypes import com_error
    from win32com.client import Dispatch

    with tempfile.TemporaryDirectory(prefix="pptx-layout-") as directory:
        copy = Path(directory) / "layout-check.pptx"
        shutil.copyfile(path, copy)
        app = Dispatch("PowerPoint.Application")
        deck = app.Presentations.Open(str(copy), -1, 0, 0)
        try:
            if pages and max(pages) > deck.Slides.Count:
                raise ValueError(f"页码超出文件范围（共 {deck.Slides.Count} 页）")
            page = Box(0, 0, deck.PageSetup.SlideWidth, deck.PageSetup.SlideHeight)
            return [check_slide(slide, page, com_error) for slide in deck.Slides
                    if not pages or slide.SlideIndex in pages]
        finally:
            deck.Close()


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("pptx", type=Path)
    parser.add_argument("--slides", type=int, nargs="+", metavar="PAGE",
                        help="Measure specific 1-based slides, e.g. --slides 3 4 5")
    args = parser.parse_args()
    if args.pptx.suffix.lower() != ".pptx" or not args.pptx.is_file():
        parser.error("请传入已有的 .pptx 文件")
    if args.slides and min(args.slides) < 1:
        parser.error("页码从 1 开始")
    try:
        report = inspect_deck(args.pptx, set(args.slides or ()))
    except ImportError:
        print("版面测量需要 Windows 桌面版 PowerPoint 和 pywin32。", file=sys.stderr)
        return 1
    except Exception as error:
        print(f"版面测量无法完成。{error}", file=sys.stderr)
        return 1
    print(json.dumps(report, ensure_ascii=False, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
