"""Versioned stage contracts for scientific-paper-ppt."""
import os
import hashlib
import json
import re
import posixpath
import xml.etree.ElementTree as ET
import zipfile
from collections import Counter
from pathlib import Path
from check_plan import nonempty

KINDS = {1: "evidence", 2: "references", 3: "composition", 4: "construction",
         5: "drawing", 6: "screening", 7: "delivery"}
FIELDS = {1: ("claim", "source", "reading_order"), 2: ("basis",),
          3: ("nature",), 4: ("pptmaster",)}
from doctor import resolve_config
DEFAULT_LIBRARY = str(resolve_config()[0])

def read(path):
    value = json.loads(path.read_text(encoding="utf-8-sig"))
    if not isinstance(value, dict):
        raise ValueError(f"{path.name} 必须是 JSON 对象")
    return value

def need(ok, msg):
    if not ok:
        raise ValueError(msg)

def sha(path):
    with path.open("rb") as stream:
        return hashlib.file_digest(stream, "sha256").hexdigest()

def canonical_sha(d):
    return hashlib.sha256(json.dumps(d, ensure_ascii=False, sort_keys=True,
                        separators=(",", ":")).encode()).hexdigest()

def resolve(base, name):
    need(nonempty(name), "缺产物路径")
    p = (base / name).resolve()
    need(p.is_file() and p.stat().st_size > 0, f"缺产物：{p}")
    return p

def bound(base, obj):
    need(isinstance(obj, dict), "产物须记录 file / sha256")
    p = resolve(base, obj.get("file"))
    need(obj.get("sha256") == sha(p), f"产物版本不符：{p}")
    return p

def check_manifest(stage, path):
    data = read(path)
    need(data.get("kind") == KINDS[stage] and type(data.get("schema")) is int
         and data["schema"] == 1 and nonempty(data.get("source")), f"第 {stage} 步产物类型或来源不符")
    base = path.parent
    if stage in FIELDS:
        pages = data.get("slides")
        need(isinstance(pages, list) and bool(pages), f"第 {stage} 步缺逐页记录")
        for i, page in enumerate(pages, 1):
            need(isinstance(page, dict) and type(page.get("page")) is int and page["page"] == i,
                 f"第 {stage} 步页码不连续")
            for name in FIELDS[stage]:
                v = page.get(name)
                valid = ((isinstance(v, list) and bool(v) and all(map(nonempty, v))) if name == "reading_order"
                         else bool(v) and isinstance(v, dict) if name in {"basis", "nature", "pptmaster"}
                         else nonempty(v))
                need(valid, f"第 {stage} 步第 {i} 页缺 {name}")
            if stage == 3:
                bound(base, page.get("trial_render"))
    if stage == 3:
        if data.get("trial_mode") == "svg":
            for page in data["slides"]:
                bound(base, page.get("trial_svg"))
        else:
            for key in ("trial_pptx","trial_pdf"):
                bound(base, data.get(key))
    if stage == 1:
        bound(base, data.get("paper"))
        need(data.get("mode") in {"new", "revision"}, "第 1 步缺新建/修订类型")
        if data["mode"] == "revision":
            bound(base, data.get("baseline"))
            need(type(data.get("preserve_media")) is bool, "修订需声明是否保留全套原图")
        from evidence_gate import validate_evidence
        validate_evidence(path,data)
    if stage == 2:
        browser(data, base, len(data["slides"]))
        bound(base, data.get("contact_sheet"))
        reference_assets(path,data)
    if stage == 4:
        bound(base, data.get("design_spec"))
        bound(base, data.get("spec_lock"))
    if stage == 5:
        for k in ("prepare", "pptx", "svg_report", "build_log"):
            bound(base, data.get(k))
        method = data.get("method")
        report = read(bound(base, data["svg_report"]))
        if method == "ppt-master-native":
            need(report.get("schema") == "ppt-master.svg-quality-report.v1"
                 and report.get("stage") == "final"
                 and report.get("categories", {}).get("blocking", {}).get("count") == 0,
                 "缺 PPT Master 原版最终 SVG 预检通过报告")
            log = bound(base, data["build_log"]).read_text(encoding="utf-8-sig")
            positions = [log.find(s) for s in ("compact_svg_styles.py", "svg_quality_checker.py", "svg_to_pptx.py")]
            need(positions[0] >= 0 and positions[0] < positions[1] < positions[2], "缺固定的预检与原生导出顺序")
        elif method == "native-revision":
            need(report.get("kind") == "native-revision-report"
                 and report.get("pptx_sha256") == data["pptx"]["sha256"],
                 "原生修订比对记录不是本版本")
            data["revision_scope"] = report.get("changed_pages", [])
            data["revision_baseline_sha256"] = report.get("baseline_sha256")
        else:
            raise ValueError("绘制路径未登记")
        if data.get("pilot") is not None:
            bound(base, data["pilot"])
    if stage == 6:
        for k in ("qa", "montage", "measurement"):
            bound(base, data.get(k))
    if stage == 7:
        for k in ("pptx", "preview", "release"):
            bound(base, data.get(k))
        need(nonempty(data.get("destination")), "缺真实交付位置")
        presented = data.get("presented")
        if presented is not None:
            need(isinstance(presented, dict) and nonempty(presented.get("turn_ref")),
                 "presented 需记录 turn_ref（交付发生的回合）")
            files = presented.get("files")
            need(isinstance(files, list) and bool(files), "presented.files 需列出实际交付文件")
            for ref in files:
                bound(base, ref)
        need(nonempty(data.get("message_id")) or presented is not None,
             "缺真实交付记录：message_id 或 presented{files,turn_ref}")
    return data

def browser(data, base, count):
    confirm = data.get("confirm")
    need(isinstance(confirm, dict), "缺 PPT Master 两阶段回执")
    files = {k:bound(base, confirm.get(k)) for k in ("stage1", "selection", "stage2", "result", "session")}
    names = ["recommendations.stage1.json", "template_selection.json",
             "recommendations.stage2.json", "result.json", "session.json"]
    need([v.name for v in files.values()] == names and len({v.parent for v in files.values()}) == 1,
         "请绑定同一次 confirm_ui 的原始五份文件")
    s1, sel, s2, result, session = [read(p) for p in files.values()]
    need(result.get("status") == sel.get("status") == "confirmed" and result.get("stage") == "final"
         and s2.get("stage") == "stage2" and session.get("event") == "final-submitted"
         and session.get("result_version") == sha(files["result"])
         and session.get("template_selection_version") == sha(files["selection"])
         and session.get("recommendation_version") == sha(files["stage2"]),
         "两阶段未最终确认或回执不匹配")
    need(result.get("stage1_sha256") == canonical_sha(s1)
         and isinstance(sel.get("selection_sha256"), str)
         and re.fullmatch(r"[a-f0-9]{64}", sel["selection_sha256"])
         and sel["selection_sha256"] == s2.get("selection_sha256") == result.get("selection_sha256"),
         "两阶段回执已过期或混用")
    need(str(result.get("page_count")) == str(count) and result.get("refine_spec") is False
         and nonempty(confirm.get("confirmation_ref"))
         and confirm.get("source") == data["source"], "回执范围、页数或画前评审设置不符合当前项目")
    channel = result.get("channel") or "web"
    need(channel in {"web", "dsh"}, "画前确认通道只能是 web 或 dsh")
    if channel == "dsh":
        need(isinstance(result.get("question_ids"), list) and result["question_ids"]
             and all(map(nonempty, result["question_ids"])) and nonempty(result.get("asked_at")),
             "DSH 通道需在 result.json 记录 question_ids 与 asked_at")

def svg_inventory(root):
    """Support the current nested catalog plus original per-album Junctions."""
    files = set()
    for p in root.iterdir():
        if p.is_dir():
            files.update(f.resolve() for f in p.glob("*_elements.svg") if f.is_file())
            f = p / "elements.svg"
            if f.is_file():
                files.add(f.resolve())
    return files

def bind_plan(plan, plan_file, manifests):
    base = plan_file.parent
    n = len(plan["slides"])
    for i in range(1, 5):
        mpath, m = manifests[i]
        need(m["source"] == plan["source"] and len(m["slides"]) == n,
             f"第 {i} 步不是当前论文或页数不符")
    from draft_first import actual_boxes, bind_to_plan
    ep,evidence=manifests[1]
    cp,comp=manifests[3]
    need([s.get("kind") for s in evidence["slides"]]==[s.get("kind") for s in plan["slides"]],
         "第 1 步页面类型和最终计划不符")
    boxes = actual_boxes(cp,ep,comp,evidence)
    from layout_route import validate_visual_route
    validate_visual_route(evidence,comp,boxes)
    bind_to_plan(plan,plan_file,cp,comp,boxes)
    path, m = manifests[2]
    for i, s in enumerate(plan["slides"]):
        for stage, key in ((2,"basis"), (3,"nature"), (4,"pptmaster")):
            need(manifests[stage][1]["slides"][i][key] == s[key],
                 f"第 {i+1} 页的 {key} 与第 {stage} 步记录不一致")
        e = manifests[1][1]["slides"][i]
        need(e["reading_order"] == s.get("evidence_order") and e["claim"] == s.get("page_claim")
             and e["source"] == s.get("page_source"), f"第 {i+1} 页原文定位/读序已变更")
    return reference_assets(path,m)

def reference_assets(path, data):
    """Check actual library SVGs and observation rows at stage 2, before drafting."""
    base=path.parent
    configured=data.get("library_root") or DEFAULT_LIBRARY
    requires_library=any(x["basis"].get("mode")!="custom" for x in data["slides"])
    folder=(base / configured).resolve() if configured else None
    need(not requires_library or (folder is not None and folder.is_dir()), "请配置实际 SVG 参考库或使用有据的自主设计")
    inventory=svg_inventory(folder) if requires_library else set()
    signatures=[]
    raw_rows={}
    for s in data["slides"]:
        b = s["basis"]
        i = s["page"] - 1
        if b.get("mode") == "custom":
            need(nonempty(b.get("reason")) and nonempty(b.get("structure"))
                 and isinstance(b.get("candidates"), list) and bool(b["candidates"])
                 and all(map(nonempty, b["candidates"])), f"第 {i+1} 页自设计缺已查候选、理由或构图关系")
            signatures.append({"page":i+1,"mode":"custom"})
            continue
        need(nonempty(b.get("structure")), f"第 {i+1} 页缺采用 SVG 的具体结构")
        svg = resolve(base, b.get("svg"))
        obs = resolve(base, b.get("observation_file"))
        need(svg in inventory, f"第 {i+1} 页 SVG 未来自已返工库")
        need(ET.parse(svg).getroot().tag in ("svg", "{http://www.w3.org/2000/svg}svg"),
             f"第 {i+1} 页基底不是 SVG")
        line = b.get("observation_line")
        if obs not in raw_rows:
            raw_rows[obs] = obs.read_text(encoding="utf-8-sig").splitlines()
        rows = raw_rows[obs]
        if type(line) is int and 1 < line <= len(rows):
            import csv
            header = next(csv.reader([rows[0]]))
            record = dict(zip(header, next(csv.reader([rows[line-1]]))))
        else:
            record = {}
        sample = svg.parent.name if svg.name == "elements.svg" else re.sub(
            r"^\d+_", "", svg.stem.removesuffix("_elements"))
        observed = record.get("字色对应SVG", "")
        need(record.get("素材") == b.get("id") and nonempty(record.get("页面与阅读顺序"))
             and sample in [x.strip() for x in observed.split("|")],
             f"第 {i+1} 页观察行与素材/实际 SVG 不匹配")
        signatures.append({"page":i+1,"file":str(svg),"sha256":sha(svg),
                           "observation":str(obs),"observation_sha256":sha(obs),"line":line})
    return signatures

def revision(intake_path, intake, drawing, pptx):
    if intake["mode"] == "new":
        need(drawing["method"] == "ppt-master-native", "新作必须走 PPT Master 原生导出")
        return
    old = bound(intake_path.parent, intake["baseline"])
    allowed = intake.get("changed_pages")
    need(isinstance(allowed, list) and bool(allowed) and all(type(i) is int and i > 0 for i in allowed),
         "修订须登记获准修改页码")
    if drawing["method"] == "native-revision":
        need(sorted(drawing["revision_scope"]) == sorted(allowed), "修订日志与获准页码不一致")
        need(drawing["revision_baseline_sha256"] == sha(old), "修订比对基线不符")
    with zipfile.ZipFile(old) as a, zipfile.ZipFile(pptx) as b:
        sa, sb = [set(z.namelist()) for z in (a,b)]
        pages = lambda names: {int(m.group(1)) for n in names
                               if (m := re.fullmatch(r"ppt/slides/slide(\d+)\.xml", n))}
        need(pages(sa) == pages(sb) and set(allowed) <= pages(sa), "局部修订不得增删或越界")
        bytestreams = lambda z, names: Counter(hashlib.sha256(z.read(n)).hexdigest()
                                   for n in names if n.startswith("ppt/media/"))
        if intake["preserve_media"]:
            need(bytestreams(a,sa) == bytestreams(b,sb), "只改版式时原图件不能变")
        added_media = {n for n in sb - sa if n.startswith("ppt/media/")}
        if added_media:
            need(not intake["preserve_media"], "只改版式时不得新增图件")
            evidence = {s["page"]: {f["asset_sha256"] for f in s.get("figures", [])}
                        for s in intake.get("slides", []) if s["page"] in allowed}
            uses = {n: set() for n in added_media}
            for page in pages(sb):
                rel = f"ppt/slides/_rels/slide{page}.xml.rels"
                if rel not in sb:
                    continue
                for link in ET.fromstring(b.read(rel)):
                    target = link.get("Target", "")
                    if link.get("TargetMode") == "External":
                        continue
                    name = (posixpath.normpath(target.lstrip("/")) if target.startswith("/")
                            else posixpath.normpath(posixpath.join("ppt/slides", target)))
                    if name in uses:
                        need(link.get("Type", "").endswith("/image"), f"新增图件关系类型不符：{name}")
                        uses[name].add(page)
            for n, owners in uses.items():
                h = hashlib.sha256(b.read(n)).hexdigest()
                need(owners and all(h in evidence.get(p, set()) for p in owners),
                     f"新增图件未被获准页面引用，或与该页原图证据不符：{n}")
        # Preserve dependencies of every unchanged page, not just its displayed text.
        if pages(sa) - set(allowed):
            shared = lambda n: n.startswith(("ppt/slideMasters/","ppt/slideLayouts/","ppt/theme/")) or (n in sa and n.startswith("ppt/media/"))
            for n in sorted(sa | sb):
                m = re.fullmatch(r"ppt/(?:slides|notesSlides)/(?:_rels/)?(?:slide|notesSlide)(\d+)\.xml(?:\.rels)?", n)
                if shared(n) or (m and int(m.group(1)) not in allowed):
                    need(n in sa and n in sb and a.read(n) == b.read(n), f"越出局部修改范围：{n}")
