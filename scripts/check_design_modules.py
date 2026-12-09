"""Check the two scientific PPT design module records for a new plan."""
import argparse
import json
from pathlib import Path

ROLES = {"cover", "toc", "figure-dominant", "process-wide", "claim-led", "comparison", "discussion"}
def filled(value):
    return isinstance(value, str) and bool(value.strip())

def nonempty_list(value, minimum):
    return isinstance(value, list) and len(value) >= minimum and all(filled(v) for v in value)

def check(data):
    if not isinstance(data, dict) or not isinstance(data.get("slides"), list) or not data["slides"]:
        return ["缺逐页计划"]
    errs = []
    for i, slide in enumerate(data["slides"], 1):
        def need(test, field):
            if not test:
                errs.append(f"第 {i} 页：缺少或无效 {field}")
        if not isinstance(slide, dict):
            need(False, "页面对象")
            continue
        nature = slide.get("nature")
        if not isinstance(nature, dict):
            need(False, "Nature 视觉方案")
        else:
            role = nature.get("archetype")
            need(isinstance(role, str) and role in ROLES, "nature.archetype")
            for k in ("focal_point", "typography"):
                need(filled(nature.get(k)), "nature." + k)
            for k in ("reading_order", "render_checks"):
                need(nonempty_list(nature.get(k), 2), "nature." + k)
        master = slide.get("pptmaster")
        if not isinstance(master, dict):
            need(False, "PPT Master 构造方案")
        else:
            for k in ("basis_action", "composition"):
                need(filled(master.get(k)), "pptmaster." + k)
            compounds = master.get("compounds")
            need(isinstance(compounds, list), "pptmaster.compounds（无复合元素时填 []）")
            if compounds==[]:
                need(filled(master.get("no_compound_reason")), "pptmaster.no_compound_reason（不用复合元素的实际理由）")
            if isinstance(compounds, list):
                for j, part in enumerate(compounds, 1):
                    need(isinstance(part, dict) and all(filled(part.get(k)) for k in
                         ("function", "assembly", "editability")) and
                         nonempty_list(part.get("parts"), 2), f"第 {j} 组复合元素")
    return errs

def main():
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("plan", type=Path)
    args = cli.parse_args()
    try:
        errors = check(json.loads(args.plan.read_text(encoding="utf-8-sig")))
    except (ValueError, OSError) as exc:
        cli.exit(2, str(exc) + "\n")
    if errors:
        cli.exit(1, "\n".join(errors) + "\n")
    print("通过：两个设计模块的逐页记录齐全，仍须检查 SVG 原件和实际放映效果。")

if __name__ == "__main__":
    main()