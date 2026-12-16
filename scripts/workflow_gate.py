"""Ordered production gates for scientific slides. Run before drawing and delivery."""
import argparse
import hashlib
import json
import subprocess
import sys
import xml.etree.ElementTree as ET
import zipfile
from pathlib import Path

from check_plan import check as check_plan
from workflow_steps import require_open, manifests
from stage_contract import bind_plan, bound, need, revision
from check_design_modules import check as check_modules
from visual_gate import expected, pilot, pptx_check

HOME = Path(__file__).resolve().parent.parent
NATURE = HOME / "modules/nature-visual/upstream/audit_pptx_quality.py"

def read(path):
    return json.loads(path.read_text(encoding="utf-8-sig"))

def digest(path):
    with path.open("rb") as stream:
        h = hashlib.sha256()
        for chunk in iter(lambda: stream.read(1048576), b""):
            h.update(chunk)
        return h.hexdigest()

def file_at(base, name):
    if not isinstance(name, str) or not name.strip():
        raise ValueError("记录缺少文件路径")
    p = (base / name).resolve()
    if not p.is_file() or p.stat().st_size == 0:
        raise ValueError(f"文件缺失或为空：{p}")
    return p

def ready(plan, stages=None):
    data = read(plan)
    if not isinstance(data, dict):
        raise ValueError("计划根节点必须是对象")
    issues = check_plan(data) + check_modules(data)
    if issues:
        raise ValueError("\n".join(issues))
    if stages:
        from style_memory import attach_plan
        memory_digest,_ = attach_plan(plan,data)
        expected(plan, data)
        bases = bind_plan(data, plan, stages)
        from on_screen import text_plan, draft_texts
        reviewed = text_plan(*stages[1])
        draft_texts(*stages[3], reviewed)
        return {"schema":2, "status":"ready-to-draw", "plan_sha256":digest(plan), "bases":bases,
                "style_memory_sha256":memory_digest, "stage_sha256":{str(i):digest(stages[i][0]) for i in range(1,5)}}
    bases = []
    for i, slide in enumerate(data["slides"], 1):
        svg = file_at(plan.parent, slide["basis"]["svg"])
        if ET.parse(svg).getroot().tag not in ("svg", "{http://www.w3.org/2000/svg}svg"):
            raise ValueError(f"第 {i} 页基底不是 SVG")
        bases.append({"page":i, "file":str(svg), "sha256":digest(svg)})
    return {"schema":1, "status":"ready-to-draw", "plan_sha256":digest(plan), "bases":bases}

def validate_delivery(pptx, qa, kinds, historic=False):
    count = len(kinds)
    q = read(qa)
    if not isinstance(q, dict) or q.get("pptx_sha256") != digest(pptx):
        raise ValueError("放映验收未绑定当前 PPTX；需重新渲染并核查")
    with zipfile.ZipFile(pptx) as z:
        presentation = ET.fromstring(z.read("ppt/presentation.xml"))
        ns = {"p":"http://schemas.openxmlformats.org/presentationml/2006/main"}
        if len(presentation.findall("p:sldIdLst/p:sldId", ns)) != count:
            raise ValueError("成稿页数与计划不符")
    entries = q.get("slides")
    if not isinstance(entries, list) or len(entries) != count:
        raise ValueError("缺逐页放映验收")
    paths = set()
    for i,p in enumerate(entries,1):
        if (not isinstance(p, dict) or type(p.get("page")) is not int or p["page"] != i
            or p.get("status") != "pass" or not isinstance(p.get("review"), str) or not p["review"].strip()):
            raise ValueError(f"第 {i} 页放映验收未通过或缺核看记录")
        if kinds[i - 1] not in {"cover", "toc"}:
            blank = p.get("blank_pct")
            if type(blank) not in (int, float) or not 0 <= blank <= 100:
                raise ValueError(f"第 {i} 页缺有效正文空白率（blank_pct，0–100）")
        f = file_at(qa.parent, p.get("render"))
        with f.open("rb") as stream:
            signature = stream.read(8)
        if f in paths or not (signature == bytes.fromhex("89504e470d0a1a0a") or signature.startswith(bytes.fromhex("ffd8ff"))):
            raise ValueError(f"第 {i} 页缺独立的 PNG/JPEG 渲染文件")
        if not historic:
            need(p.get("render_sha256") == digest(f), f"第 {i} 页渲染图已变更")
            if kinds[i - 1] not in {"cover", "toc"}:
                single = p.get("max_single_image_pct")
                need(type(single) in (int,float) and 0 <= single < 50,
                     f"第 {i} 页未测最大单图，或单幅已达到半页")
                need(type(p.get("navigation")) is str and p["navigation"].strip()
                     and type(p.get("reading_order_review")) is str and p["reading_order_review"].strip(),
                     f"第 {i} 页缺统一导航或主辅读序核查")
        paths.add(f)

def draft_ref(obj):
    """Initial-draft delivery reference: chat message id or DSH presented turn."""
    if isinstance(obj.get("draft_turn_ref"), str) and obj["draft_turn_ref"].strip():
        return ("turn", obj["draft_turn_ref"].strip())
    if isinstance(obj.get("draft_message_id"), str) and obj["draft_message_id"].strip():
        return ("message", obj["draft_message_id"].strip())
    return (None, None)


def verify_final(path, pptx, source):
    data = read(path)
    need(data.get("pptx_sha256") == digest(pptx)
         and data.get("source") == source and data.get("approved") is True
         and isinstance(data.get("approval_ref"),str) and data["approval_ref"].strip(),
         "定稿须有用户对该版本的明确确认")
    original = bound(path.parent, data.get("draft_release"))
    draft = read(original)
    kind, ref = draft_ref(data)
    need(draft.get("source") == source and draft.get("status") == "draft-cleared"
         and data.get("draft_pptx_sha256") == draft.get("pptx_sha256")
         and data.get("preview_sha256") == draft.get("preview_sha256")
         and kind is not None,
         "缺同项目初稿回执和已发预览记录")
    review = bound(path.parent, data.get("review_log"))
    report = read(review)
    need(report.get("mode") in {"spec_review", "chat_fallback", "dsh_review"}
         and draft_ref(report) == (kind, ref)
         and report.get("draft_pptx_sha256") == draft["pptx_sha256"]
         and report.get("preview_sha256") == draft["preview_sha256"]
         and type(report.get("opened_after_delivery")) is bool and report["opened_after_delivery"]
         and isinstance(report.get("review"),str) and report["review"].strip()
         and (report["mode"] != "chat_fallback" or report.get("reason")),
         "评审必须在初稿发出后开启，并绑定同版实际预览")
    if report["mode"] == "spec_review":
        bound(review.parent, report.get("browser_record"))

def main():
    cli = argparse.ArgumentParser(description=__doc__)
    sub = cli.add_subparsers(dest="stage", required=True)
    for stage in ("prepare", "release"):
        cmd = sub.add_parser(stage)
        cmd.add_argument("plan", type=Path)
        cmd.add_argument("receipt", type=Path)
        cmd.add_argument("--steps", type=Path, help="默认与计划同目录的 workflow_steps.json")
        if stage == "release":
            cmd.add_argument("pptx", type=Path)
            cmd.add_argument("qa", type=Path)
            cmd.add_argument("--output", type=Path, help="当前版本专用交付回执，必填")
            cmd.add_argument("--final-review", type=Path, help="确认稿所需的初稿、评审和用户批准记录；不传仅放行审阅稿")
            cmd.add_argument("--audit-existing", action="store_true", help="只复核历史稿，不是新稿放行")
    a = cli.parse_args()
    try:
        steps = a.steps or a.plan.parent / "workflow_steps.json"
        historic = getattr(a, "audit_existing", False)
        stages = None
        if not historic:
            state = require_open(steps, 5 if a.stage == "prepare" else 7)
            stages = manifests(state, steps, 4 if a.stage == "prepare" else 6)
            from workflow_steps import require_composition_proof
            require_composition_proof(state,stages[1][1])
        result = ready(a.plan, stages)
        if a.stage == "prepare":
            if a.receipt.resolve() == a.plan.resolve() or a.receipt.suffix.lower() != ".json":
                raise ValueError("放行记录必须与计划分开，以 .json 保存")
            a.receipt.write_text(json.dumps(result, ensure_ascii=False, indent=2)+"\n", encoding="utf-8")
            print("放行：逐页计划和 SVG 基底检查通过，可以开画。")
        else:
            if read(a.receipt) != result:
                raise ValueError("计划或 SVG 已变更；须从变更步骤重做，重新通过开画检查")
            data = read(a.plan)
            validate_delivery(a.pptx, a.qa, [s["kind"] for s in data["slides"]], historic)
            if not historic:
                draw_path, draw = stages[5]
                qa_path, screening = stages[6]
                need(all(m["source"] == data["source"] for _,m in (stages[5],stages[6])),
                     "绘制与放映记录不是当前论文")
                need(bound(draw_path.parent, draw["prepare"]) == a.receipt.resolve()
                     and bound(draw_path.parent, draw["pptx"]) == a.pptx.resolve()
                     and bound(qa_path.parent, screening["qa"]) == a.qa.resolve(),
                     "绘制与放映记录不是当前版本")
                montage = bound(qa_path.parent, screening["montage"])
                measurement = bound(qa_path.parent, screening["measurement"])
                measured = read(measurement)
                need(measured.get("kind") == "render-measurement"
                     and measured.get("pptx_sha256") == digest(a.pptx)
                     and measured.get("plan_sha256") == digest(a.plan), "视觉测量不是当前版本")
                pdf = bound(measurement.parent, measured.get("pdf"))
                marks = read(bound(measurement.parent, measured.get("markings")))
                import pymupdf
                from measure_render import measure
                visual = expected(a.plan,data)
                with pymupdf.open(pdf) as doc:
                    rows = measure(doc, [s["kind"] for s in data["slides"]], marks, visual)
                need(json.loads(json.dumps(rows)) == measured["slides"], "放映测量数值或框坐标与同版 PDF 独立复算不符")
                for i,(sr,mr,qr) in enumerate(zip(data["slides"], rows, read(a.qa)["slides"]),1):
                    if sr["kind"] not in {"cover", "toc"}:
                        need(mr.get("page") == i and all(
                            type(mr.get(k)) in (float,int) and abs(mr[k]-qr[k]) <= .1
                            for k in ("blank_pct","max_single_image_pct")),
                            f"第 {i} 页的空白率或最大单图占比未与同版实测对应")
                if draw.get("pilot"):
                    pilot(a.plan,bound(draw_path.parent,draw["pilot"]),visual)
                from final_render import bind_final_render
                bind_final_render(bound(measurement.parent, measured["pdf"]), a.qa, visual)
                pptx_check(a.pptx,visual,{n:n for n in visual},len(data["slides"]))
                from style_memory import check_release
                check_release(a.plan,data,read(a.qa))
                from on_screen import text_plan, final_texts, check_navigation
                final_texts(a.pptx, text_plan(*stages[1]))
                check_navigation(a.pptx, data)
                from layout_route import match_final_route
                match_final_route(data,stages[3][1],read(a.qa))
                revision(*stages[1], draw, a.pptx)
                need(a.output is not None and a.output.suffix.lower() == ".json" and not a.output.exists(),
                     "请用 --output 指定新的 .json 交付回执，不可覆写其他记录")
                if a.final_review:
                    verify_final(a.final_review, a.pptx, data["source"])
            subprocess.run([sys.executable, "-X", "utf8", str(NATURE), str(a.pptx), "--fail-on", "high"], check=True)
            if not historic:
                a.output.write_text(json.dumps({"status":"final-cleared" if a.final_review else "draft-cleared",
                    "source":data["source"], "pptx_sha256":digest(a.pptx), "preview_sha256":digest(montage),
                    "qa_sha256":digest(a.qa)}, ensure_ascii=False, indent=2)+"\n", encoding="utf-8")
            print("历史稿核验通过（不构成交付放行）。" if historic else "放行：结构检查、当前版本及逐页放映记录齐全，可以交付。")
    except (OSError, ValueError, ET.ParseError, zipfile.BadZipFile, KeyError, TypeError, ImportError, subprocess.CalledProcessError) as exc:
        cli.exit(1, f"不放行：{exc}\n")

if __name__ == "__main__":
    main()
