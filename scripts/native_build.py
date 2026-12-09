"""Run the fixed original PPT Master native export for a prepared project."""
import argparse
import json
import subprocess
import sys
from pathlib import Path
from stage_contract import need, read, sha
from visual_gate import expected, pilot, svg_check, pptx_check
import xml.etree.ElementTree as ET

def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("project", type=Path)
    parser.add_argument("vendor_scripts", type=Path)
    parser.add_argument("plan", type=Path)
    parser.add_argument("prepare", type=Path)
    parser.add_argument("pptx", type=Path)
    parser.add_argument("manifest", type=Path)
    parser.add_argument("--pilot", type=Path, help="可选；特殊页需额外验证时才使用")
    a = parser.parse_args()
    try:
        from workflow_steps import require_open, manifests
        from workflow_gate import ready
        steps = a.plan.parent / "workflow_steps.json"
        state = require_open(steps, 5)
        staged=manifests(state, steps, 4)
        need(read(a.prepare) == ready(a.plan, staged),
             "请先重新运行本版开画检查")
        work = a.project.resolve()
        svg = work / "svg_output"
        vendor = a.vendor_scripts.resolve()
        report = work / "validation" / "svg_quality_report.json"
        log = a.manifest.resolve().with_suffix(".build.log")
        need(a.pptx.suffix.lower() == ".pptx" and a.manifest.suffix.lower() == ".json"
             and all(not x.exists() for x in (a.pptx, a.manifest, log, report)),
             "请为本轮输出选新文件名，勿覆盖旧版")
        commands = [
            ("compact_svg_styles.py", str(svg), "--inplace"),
            ("svg_quality_checker.py", str(work), "--canonical-authoring", "--stage", "final",
             "--json-output", str(report)),
            ("svg_to_pptx.py", str(work), "--pptx-structure", "flat", "--primary-language",
             "zh-CN", "--no-image-optimize", "--with-notes", "-o", str(a.pptx.resolve())),
        ]
        need(svg.is_dir() and any(svg.glob("*.svg")), "先按放行计划绘制源 SVG")
        data = read(a.plan)
        result = expected(a.plan, data)
        if a.pilot:
            pilot(a.plan, a.pilot, result, svg)
        if data_comp := staged.get(3):
            comp_path, comp = data_comp
            if comp.get("trial_mode") == "svg":
                from stage_contract import bound
                files=sorted(svg.glob("*.svg"))
                need(len(files)==len(comp["slides"]), "工作 SVG 页数与已核真图稿不符")
                for f,row in zip(files,comp["slides"]):
                    original=bound(comp_path.parent,row["trial_svg"])
                    need(original.resolve()!=f.resolve() and sha(original)==sha(f),
                         f"P{row['page']:02} 正式制作须沿用已看过的同一 SVG（复制到工作目录，不要就地改原稿）")
        svg_check(a.plan, svg, result)
        report.parent.mkdir(parents=True, exist_ok=True)
        with log.open("x", encoding="utf-8") as out:
            for script,*args in commands:
                command = [sys.executable,"-X","utf8", str(vendor/script), *args]
                out.write(json.dumps(command, ensure_ascii=False)+"\n")
                out.flush()
                subprocess.run(command, stdout=out, stderr=subprocess.STDOUT,
                               cwd=work, check=True, env={**__import__("os").environ,"PYTHONIOENCODING":"utf-8"})
        pptx_check(a.pptx, result, {n:n for n in result}, len(data["slides"]))
        artifact = lambda p: {"file":str(p.resolve()),"sha256":sha(p)}
        payload = {"schema":1,"kind":"drawing","source":read(a.plan)["source"],
                   "method":"ppt-master-native","prepare":artifact(a.prepare),
                   "svg_report":artifact(report),"build_log":artifact(log),"pptx":artifact(a.pptx)}
        if a.pilot:
            payload["pilot"]=artifact(a.pilot)
        a.manifest.write_text(json.dumps(payload,ensure_ascii=False,indent=2)+"\n",encoding="utf-8")
    except (OSError, ValueError, KeyError, TypeError, ImportError, ET.ParseError, subprocess.CalledProcessError) as err:
        parser.exit(1, f"停止：{err}\n")

if __name__ == "__main__":
    main()

