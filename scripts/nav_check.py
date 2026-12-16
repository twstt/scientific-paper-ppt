"""导航一致性早检：第 6 步就能查出章导航几何/样式不一致。

权威判定仍在放映交付检查里（on_screen.check_navigation），这里只是把它
提前到逐页渲染阶段可运行，并输出可直接读的原因。
"""
from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))

from on_screen import check_navigation  # noqa: E402


def read_json(path):
    return json.loads(Path(path).read_text(encoding="utf-8-sig"))


def check(plan, pptx):
    """返回问题字符串列表；空列表表示导航一致。"""
    data = dict(plan)
    try:
        check_navigation(Path(pptx), data)
    except ValueError as exc:
        return [str(exc)]
    return []


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("plan", type=Path)
    parser.add_argument("pptx", type=Path)
    args = parser.parse_args(argv)
    try:
        issues = check(read_json(args.plan), args.pptx)
    except (OSError, ValueError, KeyError) as exc:
        parser.exit(2, f"无法检查：{exc}\n")
    if issues:
        for item in issues:
            print(item)
        parser.exit(1, "导航不一致：先改同一导航构件，再重新渲染。\n")
    print("通过：正文导航的位置、形状与样式一致（章名与页码按计划变化）。")


if __name__ == "__main__":
    main()
