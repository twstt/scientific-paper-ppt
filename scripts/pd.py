"""科研 PPT 门面命令：七步流程收在几条命令里。

用法（项目目录内）：
  pd.py doctor                     环境与路径
  pd.py init --source DOI --paper paper.pdf --pages 12
  pd.py status / next              当前步骤与下一步命令
  pd.py figure ...                 按原页裁图并登记
  pd.py fragment --page 3 --stage 2  只校验单页片段
  pd.py check --step 2             自动合并片段并跑该步机器检查
  pd.py pass 2 --review "具体依据"  登记放行（未开始会自动 start）
  pd.py confirm answers.json       DSH 画前确认回执
  pd.py build / render / qa / release / deliver / final
  pd.py import                     旧项目反解成片段
"""
from __future__ import annotations

import argparse
import json
import subprocess
import sys
from pathlib import Path

SCRIPTS = Path(__file__).resolve().parent
HOME = SCRIPTS.parent
sys.path.insert(0, str(SCRIPTS))

STEPS = {
    1: ("evidence", "原文证据与读序"),
    2: ("references", "SVG 与观察计划"),
    3: ("composition", "Nature 构图"),
    4: ("construction", "PPT Master 图元与计划"),
    5: ("drawing", "放行与绘制"),
    6: ("screening", "放映复核"),
    7: ("delivery", "验收交付"),
}
MANIFEST = {1: "evidence.json", 2: "references.json", 3: "composition.json",
            4: "construction.json", 5: "drawing.json", 6: "screening.json",
            7: "delivery.json"}
STAGE_HINT = {
    1: "pages/pNN.json 写 claim/source/reading_order/source_review/on_screen/figures",
    2: "补 basis，并用 pd.py confirm 生成画前回执",
    3: "补 nature/trial_svg/trial_render/trial_review/focal_panels",
    4: "补 pptmaster/groups/layout 与 design_spec/spec_lock",
    5: "pd.py build",
    6: "pd.py render 后 pd.py qa --answers",
    7: "pd.py release 后 pd.py deliver",
}


def read_json(path):
    return json.loads(Path(path).read_text(encoding="utf-8-sig"))


def write_json(path, data):
    path = Path(path)
    path.write_text(json.dumps(data, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")


def sha(path):
    import hashlib
    with Path(path).open("rb") as stream:
        return hashlib.file_digest(stream, "sha256").hexdigest()


def python_exe():
    path = HOME / ".venv" / ("Scripts/python.exe" if sys.platform == "win32" else "bin/python")
    return str(path) if path.is_file() else sys.executable


def run(script, *args, cwd=None, check=True):
    command = [python_exe(), "-X", "utf8", str(SCRIPTS / script), *map(str, args)]
    result = subprocess.run(command, cwd=str(cwd) if cwd else None,
                            capture_output=True, text=True, encoding="utf-8", errors="replace")
    if result.stdout:
        print(result.stdout.rstrip())
    if result.stderr:
        print(result.stderr.rstrip(), file=sys.stderr)
    if check and result.returncode != 0:
        raise SystemExit(result.returncode)
    return result


def latest(folder, pattern):
    files = sorted(Path(folder).glob(pattern), key=lambda p: p.stat().st_mtime)
    return files[-1] if files else None


def project_state(project):
    path = project / "workflow_steps.json"
    return read_json(path) if path.is_file() else {}


def current_step(state):
    for step in range(1, 8):
        if state.get(str(step), {}).get("status") != "pass":
            return step
    return 7


def pages(project):
    return sorted((project / "pages").glob("*.json"))


def merged_files(project):
    return [project / name for name in MANIFEST.values() if (project / name).is_file()]


def fragment_issues(project, stage):
    from fragments import check, read_json as frag_read
    issues = []
    for path in pages(project):
        for item in check(frag_read(path), stage=stage, project=project):
            issues.append(f"{path.name} {item}")
    return issues


# --------------------------------------------------------------------------- init / status

def cmd_init(args):
    project = Path(args.project).resolve()
    for name in ("pages", "assets", "svg_output", "trials", "render", "output", "validation", "confirm_ui"):
        (project / name).mkdir(parents=True, exist_ok=True)
    deck_path = project / "deck.json"
    if deck_path.is_file() and not args.force:
        print(f"已存在 deck.json：{deck_path}（要覆盖加 --force）")
    else:
        deck = {
            "source": args.source or "<论文 DOI 或标题>",
            "paper": args.paper or "paper.pdf",
            "mode": "new",
            "pages": args.pages,
            "trial_mode": "svg",
            "navigation_bottom": 0.09,
            "contact_sheet": "assets/contact_sheet.png",
            "design_spec": "design_spec.md",
            "spec_lock": "spec_lock.md",
            "confirm": {"dir": "confirm_ui"},
        }
        write_json(deck_path, deck)
        print(f"已写 {deck_path}")
    print("下一步：按 steps/01-evidence.md 写 pages/p01.json 起的第一页片段，然后运行 pd.py check --step 1")


def cmd_status(args):
    project = Path(args.project).resolve()
    if not (project / "deck.json").is_file():
        print(f"项目 {project}")
        print("缺 deck.json：先运行 python -X utf8 scripts/pd.py init --source \"<DOI 或标题>\" --paper paper.pdf --pages 12")
        return
    deck = read_json(project / "deck.json")
    state = project_state(project)
    step = current_step(state)
    print(f"项目 {project}")
    print(f"论文 {deck.get('source', '（缺 deck.json）')}    片段 {len(pages(project))}/{deck.get('pages', '?')} 页")
    for number in range(1, 8):
        item = state.get(str(number), {})
        mark = {"pass": "pass", "in_progress": "doing", "hold": "hold"}.get(item.get("status"), "-")
        binary = "已生成" if (project / MANIFEST[number]).is_file() else "未生成"
        print(f"{number} {STEPS[number][1]:<18} {mark:<6} {MANIFEST[number]:<16} {binary}")
    print(f"当前第 {step} 步：{STEPS[step][1]}")
    stuck = fragment_issues(project, step) if pages(project) else []
    if deck.get("source", "").startswith("<"):
        print("提示：deck.json 的 source 还是占位符，先填论文定位。")
    for item in stuck[:8]:
        print(f"  缺/错 {item}")
    if len(stuck) > 8:
        print(f"  ……另有 {len(stuck) - 8} 条，运行 pd.py fragment --page N --stage {step} 查看")
    if not stuck and step < 7 and pages(project):
        upcoming = fragment_issues(project, step + 1)
        for item in upcoming[:3]:
            print(f"  下一步将要求 {item}")
    print(f"下一步：python -X utf8 scripts/pd.py check --step {step}")
    print(f"提示：{STAGE_HINT[step]}")


def cmd_next(args):
    project = Path(args.project).resolve()
    state = project_state(project)
    step = current_step(state)
    status = state.get(str(step), {}).get("status")
    if status == "in_progress":
        print(f"python -X utf8 scripts/pd.py pass {step} --review \"本步实际复核依据\"")
    else:
        print(f"python -X utf8 scripts/pd.py check --step {step}")


# --------------------------------------------------------------------------- fragments / figure

def cmd_fragment(args):
    from fragments import check, read_json as frag_read
    project = Path(args.project).resolve()
    path = project / "pages" / f"p{args.page:02}.json"
    if not path.is_file():
        raise SystemExit(f"缺片段：{path}")
    issues = check(frag_read(path), stage=args.stage, project=project)
    if issues:
        for item in issues:
            print(item)
        raise SystemExit(1)
    print(f"通过：P{args.page:02} 片段满足第 {args.stage} 步字段要求。")


def cmd_merge(args):
    import fragments
    project = Path(args.project).resolve()
    try:
        result = fragments.merge(project, check_gates=args.check)
    except ValueError as exc:
        raise SystemExit(f"停止：{exc}")
    print(f"已派生 {result['pages']} 页：{'、'.join(result['files'])}")
    if args.check:
        print("计划与两个设计模块结构检查通过。")


def cmd_figure(args):
    import fragments
    project = Path(args.project).resolve()
    if args.out:
        import pymupdf
        from PIL import Image  # noqa: F401  提前暴露缺依赖
        paper = Path(args.pdf or (read_json(project / "deck.json").get("paper") or "paper.pdf"))
        pdf_path = paper if paper.is_absolute() else project / paper
        with pymupdf.open(pdf_path) as doc:
            if not 1 <= args.pdf_page <= len(doc):
                raise SystemExit(f"PDF 只有 {len(doc)} 页，--pdf-page 越界")
            page = doc[args.pdf_page - 1]
            rect = pymupdf.Rect(args.box)
            if rect.is_empty or not page.rect.contains(rect):
                raise SystemExit("裁切框越出原页")
            scale = max(1, min(4, args.scale))
            pix = page.get_pixmap(matrix=pymupdf.Matrix(scale, scale), clip=rect, alpha=False)
            out = Path(args.out)
            out = out if out.is_absolute() else project / out
            out.parent.mkdir(parents=True, exist_ok=True)
            pix.save(str(out))
        asset = str(Path(args.out))
    else:
        if not args.asset:
            raise SystemExit("要么给 --out 现场裁图，要么给 --asset 登记已有图片")
        asset = args.asset
        target = Path(asset) if Path(asset).is_absolute() else project / asset
        if not target.is_file():
            raise SystemExit(f"图片不存在：{target}")
    digest = fragments.sha(Path(asset) if Path(asset).is_absolute() else project / asset)
    entry = {
        "panel": args.panel,
        "priority": args.priority,
        "asset": asset,
        "asset_sha256": digest,
        "pdf_page": args.pdf_page,
        "pdf_box": args.box,
        "crop_review": args.crop_review,
        "role": args.role,
        "comparison": args.comparison,
    }
    if args.write:
        path = project / "pages" / f"p{args.page:02}.json"
        if not path.is_file():
            raise SystemExit(f"缺片段：{path}（先写页片段，或去掉 --write 只取 JSON）")
        data = read_json(path)
        figures = [f for f in data.get("figures", []) if f.get("panel") != args.panel]
        figures.append(entry)
        data["figures"] = figures
        write_json(path, data)
        print(f"已写入 {path}：{args.panel}（sha256 {digest[:12]}…）")
    else:
        print(json.dumps(entry, ensure_ascii=False, indent=2))


# --------------------------------------------------------------------------- confirm / check / pass

def cmd_confirm(args):
    import dsh_confirm
    project = Path(args.project).resolve()
    try:
        result = dsh_confirm.build(project, args.answers, args.dir)
    except (OSError, ValueError) as exc:
        raise SystemExit(f"停止：{exc}")
    print(f"已写 DSH 回执：{result['dir']}（{result['page_count']} 页）")
    print("下一步：python -X utf8 scripts/pd.py merge，然后 pd.py check --step 2")


def cmd_contact(args):
    from PIL import Image
    project = Path(args.project).resolve()
    paths = []
    for name in args.images:
        path = Path(name)
        path = path if path.is_absolute() else project / path
        if not path.is_file():
            raise SystemExit(f"候选图不存在：{path}")
        paths.append(path)
    if not paths:
        raise SystemExit("至少给一张候选图")
    columns = max(1, args.columns)
    cell = args.cell
    rows = (len(paths) + columns - 1) // columns
    sheet = Image.new("RGB", (columns * cell, rows * cell), "white")
    for index, path in enumerate(paths):
        with Image.open(path) as image:
            image = image.convert("RGB")
            image.thumbnail((cell - 8, cell - 8))
            x = (index % columns) * cell + (cell - image.width) // 2
            y = (index // columns) * cell + (cell - image.height) // 2
            sheet.paste(image, (x, y))
    out = Path(args.out)
    out = out if out.is_absolute() else project / out
    out.parent.mkdir(parents=True, exist_ok=True)
    sheet.save(out)
    write_json(out.with_suffix(".json"), {"files": [str(p) for p in paths], "out": str(out)})
    print(f"已生成候选总览：{out}（{len(paths)} 张，{columns} 列）")
    print("把 deck.json 的 contact_sheet 指向它，再 pd.py merge。")


def cmd_trial(args):
    project = Path(args.project).resolve()
    import fragments
    if pages(project):
        try:
            fragments.merge(project)
        except ValueError as exc:
            raise SystemExit(f"片段未通过：{exc}")
    composition = project / "composition.json"
    if not composition.is_file():
        raise SystemExit("缺 composition.json；先写 trial_svg 并 pd.py merge")
    folder = project / "trials" / f"v{len(list((project / 'trials').glob('v*'))) + 1}"
    folder = folder if folder.is_absolute() else project / folder
    folder.parent.mkdir(parents=True, exist_ok=True)
    run("verify_trial_previews.py", composition, "--render-dir", folder, cwd=project)
    print(f"逐页预览：{folder}")
    rows = read_json(composition)["slides"]
    for row in rows:
        print(f"P{row['page']:02} trial_render = {folder.relative_to(project)}/slide-{row['page']:02}.png")


def cmd_check(args):
    import fragments
    project = Path(args.project).resolve()
    step = args.step
    issues = fragment_issues(project, step) if pages(project) else []
    if issues:
        for item in issues[:12]:
            print(item)
        if len(issues) > 12:
            print(f"……另有 {len(issues) - 12} 条")
        raise SystemExit(1)
    if pages(project):
        try:
            fragments.merge(project)
        except ValueError as exc:
            print(f"片段未通过：{exc}")
            raise SystemExit(1)
    manifest = project / MANIFEST[step]
    if not manifest.is_file():
        raise SystemExit(f"缺第 {step} 步清单：{manifest}；先写片段并 pd.py merge")
    try:
        from stage_contract import check_manifest
        check_manifest(step, manifest)
        if step == 3:
            from draft_first import actual_boxes
            actual_boxes(project / "composition.json", project / "evidence.json")
        if step == 6:
            pptx = Path(args.pptx) if args.pptx else latest(project / "output", "*.pptx")
            if pptx:
                from nav_check import check as nav_check
                problems = nav_check(read_json(project / "plan.json"), pptx)
                if problems:
                    raise ValueError("导航不一致：" + "；".join(problems))
    except (OSError, ValueError, KeyError, TypeError, ImportError) as exc:
        print(f"不放行：{exc}")
        raise SystemExit(1)
    print(f"第 {step} 步机器检查通过：{STEPS[step][1]}")
    print(f"下一步：python -X utf8 scripts/pd.py pass {step} --review \"本步实际复核依据\"")


def cmd_pass(args):
    import workflow_steps
    project = Path(args.project).resolve()
    state_path = project / "workflow_steps.json"
    state = project_state(project)
    if state.get(str(args.step), {}).get("status") != "in_progress":
        workflow_steps.act(state_path, "start", args.step)
        print(f"已进入第 {args.step} 步")
    artifacts = list(args.artifact or [])
    if not artifacts:
        manifest = project / MANIFEST[args.step]
        if manifest.is_file():
            artifacts = [str(manifest)]
    try:
        workflow_steps.act(state_path, "pass", args.step, artifacts, args.review)
    except (ValueError, OSError, KeyError, TypeError) as exc:
        raise SystemExit(f"不放行：{exc}")
    print(f"第 {args.step} 步「{STEPS[args.step][1]}」通过")


def cmd_hold(args):
    import workflow_steps
    project = Path(args.project).resolve()
    try:
        workflow_steps.act(project / "workflow_steps.json", "hold", args.step, (), args.review)
    except (ValueError, OSError, KeyError) as exc:
        raise SystemExit(f"停止：{exc}")
    print(f"第 {args.step} 步已标记 hold，回该步重验")


# --------------------------------------------------------------------------- build / render / qa / release

def cmd_build(args):
    project = Path(args.project).resolve()
    import workflow_steps
    plan = project / "plan.json"
    plan_ok = project / "plan_ok.json"
    if not plan.is_file():
        raise SystemExit("缺 plan.json；先 pd.py check --step 4")
    state = project_state(project)
    if state.get("5", {}).get("status") != "in_progress":
        workflow_steps.act(project / "workflow_steps.json", "start", 5)
    drawing = project / "drawing.json"
    if drawing.exists() and not args.force:
        raise SystemExit(f"已存在 {drawing.name}；换新版请加 --force 或先改名")
    number = len(list((project / "output").glob("*.pptx"))) + 1
    pptx = project / "output" / f"{project.name}-v{number}.pptx"
    from doctor import resolve_paths
    vendor = Path(args.vendor) if args.vendor else resolve_paths()["ppt_master_scripts"]
    if not (vendor / "svg_to_pptx.py").is_file():
        raise SystemExit(f"PPT Master scripts 不可用：{vendor}（先跑 pd.py doctor）")
    run("workflow_gate.py", "prepare", plan, plan_ok, cwd=project)
    run("native_build.py", project, vendor, plan, plan_ok, pptx, drawing, cwd=project)
    print(f"已导出：{pptx}")


def cmd_render(args):
    project = Path(args.project).resolve()
    pptx = Path(args.pptx) if args.pptx else latest(project / "output", "*.pptx")
    if not pptx:
        raise SystemExit("output/ 下没有 PPTX；先 pd.py build")
    folder = Path(args.out) if args.out else project / "render" / f"v{len(list((project / 'render').glob('v*'))) + 1}"
    folder = folder if folder.is_absolute() else project / folder
    run("render_powerpoint.py", pptx, folder, cwd=project)
    print(f"已渲染：{folder}")


def cmd_qa(args):
    project = Path(args.project).resolve()
    import fragments
    if pages(project):
        fragments.merge(project)
    plan = project / "plan.json"
    pptx = Path(args.pptx) if args.pptx else latest(project / "output", "*.pptx")
    if not pptx or not plan.is_file():
        raise SystemExit("缺 plan.json 或 PPTX")
    render = Path(args.render) if args.render else latest(project / "render", "v*")
    if not render:
        raise SystemExit("缺渲染目录；先 pd.py render")
    render = render if render.is_absolute() else project / render
    answers_path = Path(args.answers) if args.answers else project / "qa_answers.json"
    if not answers_path.is_file():
        raise SystemExit(f"缺 {answers_path.name}：按 pages 写 review/navigation/reading_order_review/status")
    answers = {row["page"]: row for row in read_json(answers_path).get("slides", [])}
    pdf = render / "deck.pdf"
    if not pdf.is_file():
        raise SystemExit(f"缺同版 PDF：{pdf}")
    markings = render / "markings.json"
    if not markings.is_file():
        write_json(markings, {})
    measurement = render / "measurement.json"
    run("measure_render.py", plan, pptx, pdf, markings, measurement, cwd=project)
    measured = {row["page"]: row for row in read_json(measurement)["slides"]}
    deck = read_json(plan)
    rows = []
    for index, slide in enumerate(deck["slides"], 1):
        answer = answers.get(index)
        if not answer:
            raise SystemExit(f"qa_answers.json 缺第 {index} 页")
        shot = render / f"slide-{index:02}.png"
        if not shot.is_file():
            raise SystemExit(f"缺逐页渲染：{shot}")
        row = {"page": index, "render": shot.name, "render_sha256": sha(shot),
               "status": answer.get("status", "pass"), "review": answer.get("review", "")}
        if slide["kind"] not in ("cover", "toc"):
            row["blank_pct"] = measured[index]["blank_pct"]
            row["max_single_image_pct"] = measured[index]["max_single_image_pct"]
            row["navigation"] = answer.get("navigation", "")
            row["reading_order_review"] = answer.get("reading_order_review", "")
        rows.append(row)
    qa = {"pptx_sha256": sha(pptx), "slides": rows}
    qa_path = render / "qa.json"
    write_json(qa_path, qa)
    montage = render / "montage.png"
    if not montage.is_file():
        raise SystemExit(f"缺总览图：{montage}")
    screening = {"schema": 1, "kind": "screening", "source": deck["source"],
                 "qa": {"file": str(qa_path.relative_to(project)), "sha256": sha(qa_path)},
                 "montage": {"file": str(montage.relative_to(project)), "sha256": sha(montage)},
                 "measurement": {"file": str(measurement.relative_to(project)), "sha256": sha(measurement)}}
    write_json(project / "screening.json", screening)
    print(f"已写 {qa_path.name} 与 screening.json；下一步 pd.py check --step 6")


def cmd_release(args):
    project = Path(args.project).resolve()
    pptx = Path(args.pptx) if args.pptx else latest(project / "output", "*.pptx")
    qa = Path(args.qa) if args.qa else latest(project / "render", "v*/qa.json")
    if not pptx or not qa:
        raise SystemExit("缺 PPTX 或 qa.json")
    qa = qa if qa.is_absolute() else project / qa
    out = Path(args.output) if args.output else project / "output" / f"release-{len(list((project / 'output').glob('release-*.json'))) + 1}.json"
    extra = []
    if args.final_review:
        final = Path(args.final_review)
        final = final if final.is_absolute() else project / final
        extra = ["--final-review", str(final)]
    run("workflow_gate.py", "release", project / "plan.json", project / "plan_ok.json",
        pptx, qa, "--output", out, *extra, cwd=project)
    print(f"交付回执：{out}")


def cmd_final(args):
    """写评审记录与定稿记录（用户已对同一版本明确确认）。"""
    project = Path(args.project).resolve()
    release = Path(args.release) if args.release else latest(project / "output", "release-*.json")
    if not release:
        raise SystemExit("缺 release-*.json；先 pd.py release")
    release = release if release.is_absolute() else project / release
    receipt = read_json(release)
    pptx = latest(project / "output", "*.pptx")
    montage = latest(project / "render", "v*/montage.png")
    if not pptx or not montage:
        raise SystemExit("缺 PPTX 或总览图")
    review_log = {"mode": args.mode, "draft_turn_ref": args.turn_ref,
                  "draft_pptx_sha256": receipt["pptx_sha256"],
                  "preview_sha256": receipt["preview_sha256"],
                  "opened_after_delivery": True, "review": args.review}
    if args.mode == "chat_fallback":
        review_log["reason"] = args.reason or "复核时无法运行评审网页"
    log_path = project / "review_log.json"
    write_json(log_path, review_log)
    final = {"source": receipt["source"],
             "pptx_sha256": sha(pptx),
             "approved": True,
             "approval_ref": args.approval,
             "draft_release": {"file": str(release.relative_to(project)), "sha256": sha(release)},
             "draft_turn_ref": args.turn_ref,
             "draft_pptx_sha256": receipt["pptx_sha256"],
             "preview_sha256": receipt["preview_sha256"],
             "review_log": {"file": log_path.name, "sha256": sha(log_path)}}
    write_json(project / "final-review.json", final)
    print("已写 final-review.json；下一步：pd.py release --final-review final-review.json")


def cmd_deliver(args):
    project = Path(args.project).resolve()
    release = Path(args.release) if args.release else latest(project / "output", "release-*.json")
    pptx = Path(args.pptx) if args.pptx else latest(project / "output", "*.pptx")
    screening = project / "screening.json"
    if not release or not pptx or not screening.is_file():
        raise SystemExit("缺 release、PPTX 或 screening.json")
    release = release if release.is_absolute() else project / release
    data = read_json(screening)
    montage = project / data["montage"]["file"]
    pdf = latest(project / "render", "v*/deck.pdf")
    files = [pptx, montage] + ([pdf] if pdf else [])
    delivery = {
        "schema": 1, "kind": "delivery", "source": read_json(project / "plan.json")["source"],
        "pptx": {"file": str(pptx.relative_to(project)), "sha256": sha(pptx)},
        "preview": {"file": str(montage.relative_to(project)), "sha256": sha(montage)},
        "release": {"file": str(release.relative_to(project)), "sha256": sha(release)},
        "destination": args.destination,
        "presented": {"turn_ref": args.turn_ref,
                      "files": [{"file": str(path.relative_to(project)), "sha256": sha(path)} for path in files]},
    }
    write_json(project / "delivery.json", delivery)
    print("已写 delivery.json；下一步：pd.py pass 7 --review \"交付回执与用户确认位置\"")
    print("定稿另需：pd.py final --approval \"用户确认原文\" --turn-ref 同一回合")


# --------------------------------------------------------------------------- misc

def cmd_import(args):
    import fragments
    project = Path(args.project).resolve()
    try:
        result = fragments.import_project(project)
    except (OSError, ValueError, KeyError) as exc:
        raise SystemExit(f"停止：{exc}")
    print(f"已反解 {result['pages']} 页到 pages/ 与 deck.json；核对后再 pd.py merge")


def cmd_doctor(args):
    import doctor
    data = doctor.payload()
    if args.plain:
        for key, ok in data["checks"].items():
            print(f"{'OK' if ok else 'MISSING'}  {key}")
        return
    print(json.dumps(data, ensure_ascii=False, indent=2))


def cmd_nav(args):
    from nav_check import check
    project = Path(args.project).resolve()
    pptx = Path(args.pptx) if args.pptx else latest(project / "output", "*.pptx")
    issues = check(read_json(project / "plan.json"), pptx)
    if issues:
        for item in issues:
            print(item)
        raise SystemExit(1)
    print("通过：正文导航一致。")


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--project", "-p", default=".", help="项目目录，默认当前目录")
    sub = parser.add_subparsers(dest="command", required=True)

    def add(name, function, help_text):
        cmd = sub.add_parser(name, help=help_text)
        cmd.add_argument("--project", "-p", default=argparse.SUPPRESS, help="项目目录，默认当前目录")
        cmd.set_defaults(function=function)
        return cmd

    cmd = add("init", cmd_init, "建立项目骨架与 deck.json")
    cmd.add_argument("--source", default="")
    cmd.add_argument("--paper", default="paper.pdf")
    cmd.add_argument("--pages", type=int, default=None)
    cmd.add_argument("--force", action="store_true")

    add("status", cmd_status, "七步状态与缺项（≤30 行）")
    add("next", cmd_next, "只输出下一步命令")

    cmd = add("figure", cmd_figure, "按原页裁图并登记为证据图")
    cmd.add_argument("--page", type=int, required=True)
    cmd.add_argument("--panel", required=True)
    cmd.add_argument("--pdf", default=None)
    cmd.add_argument("--pdf-page", type=int, required=True)
    cmd.add_argument("--box", type=float, nargs=4, required=True, metavar=("X0", "Y0", "X1", "Y1"))
    cmd.add_argument("--out", default=None, help="裁图输出路径（相对项目）；不给则用 --asset 登记已有图片")
    cmd.add_argument("--asset", default=None)
    cmd.add_argument("--scale", type=int, default=3)
    cmd.add_argument("--priority", default="primary", choices=("primary", "support", "optional"))
    cmd.add_argument("--role", default="主证据")
    cmd.add_argument("--comparison", default="组间对照")
    cmd.add_argument("--crop-review", default="原页裁图；组名、图例、坐标与统计标记完整")
    cmd.add_argument("--write", action="store_true", help="写入 pages/pNN.json")

    cmd = add("fragment", cmd_fragment, "只校验一页片段")
    cmd.add_argument("--page", type=int, required=True)
    cmd.add_argument("--stage", type=int, default=7, choices=range(1, 8))

    cmd = add("merge", cmd_merge, "片段派生五份清单与 plan.json")
    cmd.add_argument("--check", action="store_true")

    cmd = add("confirm", cmd_confirm, "DSH 画前确认回执")
    cmd.add_argument("answers", type=Path)
    cmd.add_argument("--dir", default="confirm_ui")

    cmd = add("contact", cmd_contact, "候选版式总览图")
    cmd.add_argument("images", nargs="+")
    cmd.add_argument("--out", default="assets/contact_sheet.png")
    cmd.add_argument("--columns", type=int, default=4)
    cmd.add_argument("--cell", type=int, default=320)

    add("trial", cmd_trial, "把逐页 SVG 渲染成预览 PNG")

    cmd = add("check", cmd_check, "合并并跑该步机器检查")
    cmd.add_argument("--step", type=int, required=True, choices=range(1, 8))
    cmd.add_argument("--pptx", default=None)

    cmd = add("pass", cmd_pass, "登记某步放行")
    cmd.add_argument("step", type=int, choices=range(1, 8))
    cmd.add_argument("--review", required=True)
    cmd.add_argument("--artifact", action="append", default=[])

    cmd = add("hold", cmd_hold, "标记某步返工")
    cmd.add_argument("step", type=int, choices=range(1, 8))
    cmd.add_argument("--review", required=True)

    cmd = add("build", cmd_build, "prepare + 原生导出 PPTX")
    cmd.add_argument("--vendor", default=None)
    cmd.add_argument("--force", action="store_true")

    cmd = add("render", cmd_render, "导出 PDF、逐页 PNG 与总览")
    cmd.add_argument("--pptx", default=None)
    cmd.add_argument("--out", default=None)

    cmd = add("qa", cmd_qa, "合并实测数值并生成 qa.json / screening.json")
    cmd.add_argument("--answers", default=None)
    cmd.add_argument("--pptx", default=None)
    cmd.add_argument("--render", default=None)

    cmd = add("release", cmd_release, "交付检查与回执")
    cmd.add_argument("--pptx", default=None)
    cmd.add_argument("--qa", default=None)
    cmd.add_argument("--output", default=None)
    cmd.add_argument("--final-review", default=None)

    cmd = add("final", cmd_final, "写评审与定稿记录")
    cmd.add_argument("--release", default=None)
    cmd.add_argument("--approval", required=True)
    cmd.add_argument("--review", required=True)
    cmd.add_argument("--turn-ref", required=True)
    cmd.add_argument("--mode", default="dsh_review", choices=("dsh_review", "chat_fallback"))
    cmd.add_argument("--reason", default="")

    cmd = add("deliver", cmd_deliver, "写交付记录（presented）")
    cmd.add_argument("--release", default=None)
    cmd.add_argument("--pptx", default=None)
    cmd.add_argument("--turn-ref", required=True)
    cmd.add_argument("--destination", default="DSH 文件卡（present）")

    add("import", cmd_import, "旧项目反解成片段")
    cmd = add("doctor", cmd_doctor, "依赖与路径")
    cmd.add_argument("--plain", action="store_true")

    cmd = add("nav", cmd_nav, "导航一致性早检")
    cmd.add_argument("--pptx", default=None)

    args = parser.parse_args(argv)
    try:
        args.function(args)
    except SystemExit:
        raise
    except (OSError, ValueError, KeyError, TypeError, RuntimeError) as exc:
        parser.exit(1, f"停止：{exc}\n")


if __name__ == "__main__":
    main()
