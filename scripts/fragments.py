"""逐页片段：唯一真源，一次派生五份步骤清单与最终计划。

作者只写 deck.json 和 pages/pNN.json。本模块负责：
- 字段白名单校验（挡住模型编造的字段）
- 自动计算 {file, sha256} 绑定、裁图资产哈希
- 一次写出 evidence / references / composition / construction / plan

原有 schema v1 与 workflow_steps / workflow_gate 的语义不变。
"""
from __future__ import annotations

import hashlib
import json
from pathlib import Path

from fsutil import replace_with_retry

CHAPTER_FOR = {
    "background": "研究背景和意义",
    "methods": "研究方法和内容",
    "result": "研究结果",
    "discussion": "总结和讨论",
}
KINDS = ("cover", "toc", "background", "methods", "result", "discussion", "backup")
NATURE_ROLES = {
    "cover", "toc", "figure-dominant", "process-wide",
    "claim-led", "comparison", "discussion",
}
MODES = ("quote", "translation", "paraphrase")
PRIORITIES = ("primary", "support", "optional")
ALLOWED = {
    "page", "kind", "chapter", "claim", "source", "reading_order", "source_review",
    "on_screen", "figures", "groups", "layout", "basis", "nature", "pptmaster",
    "trial_svg", "trial_render", "trial_review", "focal_panels", "chapters",
}


def sha(path):
    with Path(path).open("rb") as stream:
        return hashlib.file_digest(stream, "sha256").hexdigest()


def read_json(path):
    return json.loads(Path(path).read_text(encoding="utf-8-sig"))


def write_json(path, data):
    path = Path(path)
    tmp = path.with_suffix(path.suffix + ".tmp")
    tmp.write_text(json.dumps(data, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    replace_with_retry(tmp, path)


def nonempty(value):
    return isinstance(value, str) and bool(value.strip())


def issue(code, message):
    return f"[{code}] {message}"


def valid_box(box):
    return (
        isinstance(box, list) and len(box) == 4
        and all(type(v) in (int, float) and 0 <= v <= 1 for v in box)
        and box[2] > 0 and box[3] > 0
        and box[0] + box[2] <= 1 + 1e-9 and box[1] + box[3] <= 1 + 1e-9
    )


def target(project, name):
    path = Path(name)
    return path if path.is_absolute() else Path(project) / path


def bind(project, ref, label):
    """把路径变成 {file, sha256}；手写的旧哈希会被拒绝。"""
    if isinstance(ref, str):
        ref = {"file": ref}
    if not isinstance(ref, dict) or not nonempty(ref.get("file")):
        raise ValueError(f"{label} 需写成路径字符串或 {{'file': 路径}}")
    path = target(project, ref["file"])
    if not path.is_file() or path.stat().st_size == 0:
        raise ValueError(f"{label} 文件不存在或为空：{ref['file']}")
    digest = sha(path)
    if nonempty(ref.get("sha256")) and ref["sha256"].lower() != digest:
        raise ValueError(f"{label} 记录的 sha256 与当前文件不符；删除该字段让程序重算：{ref['file']}")
    return {"file": str(ref["file"]), "sha256": digest}


def optional_bind(project, ref, label):
    """Bind a file only when it already exists; later steps add it."""
    if isinstance(ref, str):
        ref = {"file": ref}
    if not isinstance(ref, dict) or not nonempty(ref.get("file")):
        return None
    path = target(project, ref["file"])
    if not path.is_file() or path.stat().st_size == 0:
        return None
    return bind(project, ref, label)


def _check_basis(page, basis, errors):
    if not isinstance(basis, dict):
        errors.append(issue(f"P{page:02}.basis", "缺版式基底：写成 {'mode':'custom',...} 或库内 SVG 记录"))
        return
    if basis.get("mode") == "custom":
        for key in ("reason", "structure"):
            if not nonempty(basis.get(key)):
                errors.append(issue(f"P{page:02}.basis.{key}", "自主设计必须写明理由与构图关系"))
        candidates = basis.get("candidates")
        if not isinstance(candidates, list) or not candidates or not all(nonempty(x) for x in candidates):
            errors.append(issue(f"P{page:02}.basis.candidates", "至少列一项实际查过的候选（字符串列表）"))
        return
    for key in ("id", "svg", "observation", "observation_file", "structure"):
        if not nonempty(basis.get(key)):
            errors.append(issue(f"P{page:02}.basis.{key}", "库内基底需 id/svg/observation/observation_file/structure"))
    for key in ("observation_line",):
        if type(basis.get(key)) is not int or basis[key] < 2:
            errors.append(issue(f"P{page:02}.basis.{key}", "观察行号是整数且含表头（从 2 起）"))
    if nonempty(basis.get("svg")) and not str(basis["svg"]).lower().endswith(".svg"):
        errors.append(issue(f"P{page:02}.basis.svg", "基底必须是 .svg"))


def _check_nature(page, nature, errors):
    if not isinstance(nature, dict):
        errors.append(issue(f"P{page:02}.nature", "缺 Nature 视觉方案（archetype/focal_point/typography/reading_order/render_checks）"))
        return
    if nature.get("archetype") not in NATURE_ROLES:
        errors.append(issue(f"P{page:02}.nature.archetype", f"取值需为 {'/'.join(sorted(NATURE_ROLES))}"))
    for key in ("focal_point", "typography"):
        if not nonempty(nature.get(key)):
            errors.append(issue(f"P{page:02}.nature.{key}", "缺具体视觉决定"))
    for key in ("reading_order", "render_checks"):
        value = nature.get(key)
        if not isinstance(value, list) or len(value) < 2 or not all(nonempty(x) for x in value):
            errors.append(issue(f"P{page:02}.nature.{key}", "至少两项，且都是非空字符串"))


def _check_pptmaster(page, master, errors):
    if not isinstance(master, dict):
        errors.append(issue(f"P{page:02}.pptmaster", "缺可编辑图元方案（basis_action/composition/compounds）"))
        return
    for key in ("basis_action", "composition"):
        if not nonempty(master.get(key)):
            errors.append(issue(f"P{page:02}.pptmaster.{key}", "缺具体图元决定"))
    compounds = master.get("compounds")
    if not isinstance(compounds, list):
        errors.append(issue(f"P{page:02}.pptmaster.compounds", "无复合元素时写 []"))
        return
    if compounds == []:
        if not nonempty(master.get("no_compound_reason")):
            errors.append(issue(f"P{page:02}.pptmaster.no_compound_reason", "不用复合元素要写实际理由"))
        return
    for index, part in enumerate(compounds, 1):
        if not isinstance(part, dict):
            errors.append(issue(f"P{page:02}.pptmaster.compounds[{index}]", "复合元素必须是对象"))
            continue
        for key in ("function", "assembly", "editability"):
            if not nonempty(part.get(key)):
                errors.append(issue(f"P{page:02}.pptmaster.compounds[{index}].{key}", "缺用途/装配/可编辑性"))
        parts = part.get("parts")
        if not isinstance(parts, list) or len(parts) < 2 or not all(nonempty(x) for x in parts):
            errors.append(issue(f"P{page:02}.pptmaster.compounds[{index}].parts", "至少两个部件"))


def _check_layout(page, layout, groups, kind, errors):
    if not isinstance(layout, dict):
        errors.append(issue(f"P{page:02}.layout", "正文页缺逐页排版计划 layout"))
        return
    for key in ("focal", "relationship", "skeleton", "adaptation", "if_sparse", "if_crowded", "spacing"):
        if not nonempty(layout.get(key)):
            errors.append(issue(f"P{page:02}.layout.{key}", "缺具体排版决定"))
    order = layout.get("reading_order")
    if not isinstance(order, list) or not order or not all(nonempty(x) for x in order):
        errors.append(issue(f"P{page:02}.layout.reading_order", "缺可跟随的阅读顺序（字符串列表）"))
    else:
        ids = [g.get("id") for g in groups if isinstance(g, dict)]
        missing = [gid for gid in ids if gid not in order]
        if missing:
            errors.append(issue(f"P{page:02}.layout.reading_order", f"必须包含证据组：{missing}"))
    regions = layout.get("regions")
    if not isinstance(regions, list) or not regions:
        errors.append(issue(f"P{page:02}.layout.regions", "缺正文区块与占位尺寸"))
    else:
        for index, region in enumerate(regions, 1):
            if not isinstance(region, dict) or not nonempty(region.get("purpose")) or not valid_box(region.get("box")):
                errors.append(issue(f"P{page:02}.layout.regions[{index}]", "需 purpose 与非越界 [x,y,w,h]"))
    if kind == "result":
        focal = layout.get("focal_panels")
        primaries = {f.get("panel") for g in groups for f in g.get("figures", []) if isinstance(f, dict) and f.get("priority") == "primary"}
        if not isinstance(focal, list) or not focal or not all(isinstance(x, str) for x in focal):
            errors.append(issue(f"P{page:02}.layout.focal_panels", "结果页须列出主证据面板"))
        elif set(focal) - primaries:
            errors.append(issue(f"P{page:02}.layout.focal_panels", f"只能选 primary 面板，当前多出 {sorted(set(focal) - primaries)}"))


def _check_groups(page, groups, kind, errors):
    if not isinstance(groups, list):
        errors.append(issue(f"P{page:02}.groups", "证据组必须是列表"))
        return
    if kind == "result" and not groups:
        errors.append(issue(f"P{page:02}.groups", "结果页至少一组证据"))
    seen = set()
    for index, group in enumerate(groups, 1):
        code = f"P{page:02}.groups[{index}]"
        if not isinstance(group, dict):
            errors.append(issue(code, "证据组必须是对象"))
            continue
        gid = group.get("id")
        if not nonempty(gid) or gid in seen:
            errors.append(issue(f"{code}.id", "组 id 缺失或重复"))
        seen.add(gid)
        if not nonempty(group.get("boundary")):
            errors.append(issue(f"{code}.boundary", "缺样本、条件或比较范围"))
        for key in ("claim", "source"):
            if not nonempty(group.get(key)):
                errors.append(issue(f"{code}.{key}", "缺组级投影文字或原文定位"))
        if group.get("mode") not in MODES:
            errors.append(issue(f"{code}.mode", "取值需为 quote/translation/paraphrase"))
        figures = group.get("figures", [])
        if not isinstance(figures, list):
            errors.append(issue(f"{code}.figures", "必须是列表"))
            continue
        if kind == "result" and not figures:
            errors.append(issue(f"{code}.figures", "结果组缺原始图"))
        panels = set()
        for f_index, figure in enumerate(figures, 1):
            fcode = f"{code}.figures[{f_index}]"
            if not isinstance(figure, dict):
                errors.append(issue(fcode, "面板必须是对象"))
                continue
            panel = figure.get("panel")
            if not nonempty(panel) or panel in panels:
                errors.append(issue(f"{fcode}.panel", "面板编号缺失或重复"))
            panels.add(panel)
            if figure.get("priority") not in PRIORITIES:
                errors.append(issue(f"{fcode}.priority", "取值需为 primary/support/optional"))
            for key in ("role", "comparison", "contribution", "must_read", "source"):
                if not nonempty(figure.get(key)):
                    errors.append(issue(f"{fcode}.{key}", "缺原图作用、比较对象、独立贡献或必读信息"))
            if not valid_box(figure.get("box")):
                errors.append(issue(f"{fcode}.box", "需归一化 [x,y,w,h]，不可越界"))
            elif 2 * figure["box"][2] * figure["box"][3] >= 1 - 1e-9:
                errors.append(issue(f"{fcode}.box", "单幅图达到或超过半页"))


def _check_evidence(page, data, kind, errors):
    if kind not in ("cover", "toc"):
        note = data.get("source_review")
        if not isinstance(note, dict) or note.get("status") != "pass":
            errors.append(issue(f"P{page:02}.source_review", "需 {status:'pass',pdf_page,source_fragment,supports,comparison}"))
        else:
            if type(note.get("pdf_page")) is not int or note["pdf_page"] < 1:
                errors.append(issue(f"P{page:02}.source_review.pdf_page", "原文页码从 1 起的整数"))
            if not nonempty(note.get("source_fragment")) or len("".join(note["source_fragment"].split())) < 12:
                errors.append(issue(f"P{page:02}.source_review.source_fragment", "至少 12 个非空字符，能在 PDF 原页检索到"))
            for key in ("supports", "comparison"):
                if not nonempty(note.get(key)):
                    errors.append(issue(f"P{page:02}.source_review.{key}", "缺证据对应或对照说明"))
    figures = data.get("figures", [])
    if not isinstance(figures, list):
        errors.append(issue(f"P{page:02}.figures", "必须是列表"))
        return
    if kind == "result" and not any(isinstance(f, dict) and f.get("priority") == "primary" for f in figures):
        errors.append(issue(f"P{page:02}.figures", "结果页缺主原图（priority=primary）"))
    seen = set()
    for index, figure in enumerate(figures, 1):
        code = f"P{page:02}.figures[{index}]"
        if not isinstance(figure, dict):
            errors.append(issue(code, "图件必须是对象"))
            continue
        panel = figure.get("panel")
        if not nonempty(panel) or panel in seen:
            errors.append(issue(f"{code}.panel", "面板编号缺失或重复"))
        seen.add(panel)
        if figure.get("priority") not in PRIORITIES:
            errors.append(issue(f"{code}.priority", "取值需为 primary/support/optional"))
        for key in ("asset", "crop_review", "role", "comparison"):
            if not nonempty(figure.get(key)):
                errors.append(issue(f"{code}.{key}", "缺裁图路径、裁图核查、作用或比较对象"))
        if type(figure.get("pdf_page")) is not int or figure["pdf_page"] < 1:
            errors.append(issue(f"{code}.pdf_page", "原页页码从 1 起"))
        if not valid_box_pdf(figure.get("pdf_box")):
            errors.append(issue(f"{code}.pdf_box", "原页点坐标 [x0,y0,x1,y1]，x1>x0、y1>y0"))
    on_screen = data.get("on_screen")
    if kind not in ("cover", "toc"):
        if not isinstance(on_screen, list) or not on_screen:
            errors.append(issue(f"P{page:02}.on_screen", "逐条登记实际上屏文字与出处"))
            return
        for index, record in enumerate(on_screen, 1):
            code = f"P{page:02}.on_screen[{index}]"
            if not isinstance(record, dict) or not nonempty(record.get("text")):
                errors.append(issue(code, "缺确切上屏文字"))
                continue
            mode = record.get("mode")
            if mode == "label":
                continue
            if mode not in MODES:
                errors.append(issue(f"{code}.mode", "取值需为 label/quote/translation/paraphrase"))
                continue
            if record.get("review") != "pass":
                errors.append(issue(f"{code}.review", "语义复核后填 pass"))
            if type(record.get("pdf_page")) is not int or record["pdf_page"] < 1:
                errors.append(issue(f"{code}.pdf_page", "原文页码从 1 起"))
            fragment = record.get("source_fragment")
            if not nonempty(fragment) or len("".join(fragment.split())) < 12:
                errors.append(issue(f"{code}.source_fragment", "至少 12 个非空字符"))
    elif on_screen is not None and not isinstance(on_screen, list):
        errors.append(issue(f"P{page:02}.on_screen", "必须是列表（封面/目录可为 []）"))


def valid_box_pdf(box):
    return (
        isinstance(box, list) and len(box) == 4
        and all(type(v) in (int, float) for v in box)
        and box[2] > box[0] and box[3] > box[1]
    )


def check(data, stage=7, project=None):
    """按步骤返回问题清单；stage 越大要求越全。"""
    errors = []
    if not isinstance(data, dict):
        return [issue("fragment", "片段根节点必须是对象")]
    page = data.get("page")
    if type(page) is not int or page < 1:
        return [issue("page", "页码必须是从 1 起的整数")]
    unknown = sorted(set(data) - ALLOWED)
    if unknown:
        errors.append(issue(f"P{page:02}", f"不认识的字段：{unknown}（只用白名单字段）"))
    kind = data.get("kind")
    if kind not in KINDS:
        errors.append(issue(f"P{page:02}.kind", f"取值需为 {'/'.join(KINDS)}"))
    for key in ("claim", "source"):
        if not nonempty(data.get(key)):
            errors.append(issue(f"P{page:02}.{key}", "缺页级结论或原文定位"))
    order = data.get("reading_order")
    if not isinstance(order, list) or not order or not all(nonempty(x) for x in order):
        errors.append(issue(f"P{page:02}.reading_order", "缺可跟随的阅读顺序（字符串列表）"))
    if kind in CHAPTER_FOR:
        if data.get("chapter") != CHAPTER_FOR[kind]:
            errors.append(issue(f"P{page:02}.chapter", f"当前章节名应为「{CHAPTER_FOR[kind]}」"))
    elif nonempty(data.get("chapter")):
        errors.append(issue(f"P{page:02}.chapter", "封面/目录/附录不填章节名"))
    if kind == "toc":
        chapters = data.get("chapters")
        if chapters != list(CHAPTER_FOR.values()):
            errors.append(issue(
                f"P{page:02}.chapters",
                "目录页须登记 chapters = ['研究背景和意义','研究方法和内容','研究结果','总结和讨论']",
            ))
    if stage >= 1:
        _check_evidence(page, data, kind, errors)
    if stage >= 2:
        _check_basis(page, data.get("basis"), errors)
    if stage >= 3:
        _check_nature(page, data.get("nature"), errors)
        for key in ("trial_svg", "trial_render"):
            if not nonempty(data.get(key)):
                errors.append(issue(f"P{page:02}.{key}", "缺同版 SVG 或逐页渲染图路径"))
        review = data.get("trial_review")
        if not isinstance(review, dict) or review.get("status") != "pass":
            errors.append(issue(f"P{page:02}.trial_review", "需 {status:'pass',reading_path,spacing,legibility}"))
        else:
            for key in ("reading_path", "spacing", "legibility"):
                if not nonempty(review.get(key)):
                    errors.append(issue(f"P{page:02}.trial_review.{key}", "缺实际核看结论"))
            if kind == "result" and not nonempty(review.get("figure_read")):
                errors.append(issue(f"P{page:02}.trial_review.figure_read", "结果页须核读关键数据或标签"))
    if stage >= 4:
        _check_pptmaster(page, data.get("pptmaster"), errors)
        groups = data.get("groups", [])
        _check_groups(page, groups, kind, errors)
        if kind in CHAPTER_FOR:
            _check_layout(page, data.get("layout"), groups if isinstance(groups, list) else [], kind, errors)
    if stage >= 5:
        panels = {f.get("panel") for f in data.get("figures", []) if isinstance(f, dict)}
        focal = data.get("focal_panels")
        if kind == "result":
            if not isinstance(focal, list) or not focal:
                errors.append(issue(f"P{page:02}.focal_panels", "结果页须列出主证据面板（与第 3 步试排一致）"))
            elif set(focal) - panels:
                errors.append(issue(f"P{page:02}.focal_panels", f"只能选本页已登记面板，多出 {sorted(set(focal) - panels)}"))
    if project is not None:
        for index, figure in enumerate(data.get("figures", []), 1):
            if isinstance(figure, dict) and nonempty(figure.get("asset")):
                try:
                    bind(project, figure.get("asset"), f"P{page:02} figures[{index}].asset")
                except (OSError, ValueError) as exc:
                    errors.append(issue(f"P{page:02}.figures[{index}].asset", str(exc)))
    return errors


def merge(project, check_gates=False):
    """读取 deck.json + pages/*.json，写出五份清单和 plan.json。"""
    project = Path(project).resolve()
    deck_path = project / "deck.json"
    if not deck_path.is_file():
        raise ValueError(f"缺 {deck_path}；先运行 pd.py init 或手写 deck.json")
    deck = read_json(deck_path)
    if not nonempty(deck.get("source")):
        raise ValueError("deck.json 缺 source（论文 DOI/标题定位）")
    source = deck["source"]
    pages = []
    for path in sorted((project / "pages").glob("*.json")):
        data = read_json(path)
        errors = check(data, stage=1, project=project)
        if errors:
            raise ValueError(f"{path.name} 未通过片段校验：\n" + "\n".join(errors))
        pages.append((path, data))
    if not pages:
        raise ValueError("pages/ 下没有片段；先写 pages/p01.json")
    pages.sort(key=lambda item: item[1]["page"])
    numbers = [data["page"] for _, data in pages]
    if numbers != list(range(1, len(pages) + 1)):
        raise ValueError(f"片段页码必须从 1 连续：当前 {numbers}")
    expected = deck.get("pages")
    if expected is not None and expected != len(pages):
        raise ValueError(f"deck.json 记 {expected} 页，片段只有 {len(pages)} 页")
    dataset = [data for _, data in pages]

    paper = bind(project, deck.get("paper"), "deck.paper") if deck.get("paper") else None
    if deck.get("mode") not in ("new", "revision"):
        raise ValueError("deck.json 的 mode 需为 new 或 revision")
    evidence = {"schema": 1, "kind": "evidence", "source": source, "mode": deck["mode"]}
    if paper:
        evidence["paper"] = paper
    if deck["mode"] == "revision":
        evidence["baseline"] = bind(project, deck.get("baseline"), "deck.baseline")
        changed = deck.get("changed_pages")
        if not isinstance(changed, list) or not changed or not all(type(x) is int and x > 0 for x in changed):
            raise ValueError("修订项目需在 deck.json 记 changed_pages（从 1 起的整数列表）")
        evidence["changed_pages"] = changed
        if type(deck.get("preserve_media")) is not bool:
            raise ValueError("修订项目需在 deck.json 写 preserve_media(true/false)")
        evidence["preserve_media"] = deck["preserve_media"]
    rows = []
    for data in dataset:
        figures = []
        for figure in data.get("figures", []):
            item = dict(figure)
            item["asset_sha256"] = bind(project, figure["asset"], f"P{data['page']:02} {figure.get('panel')} 裁图")["sha256"]
            figures.append(item)
        rows.append({"page": data["page"], "kind": data["kind"], "claim": data["claim"],
                     "source": data["source"], "reading_order": data["reading_order"],
                     "on_screen": data.get("on_screen", []), "figures": figures,
                     "source_review": data.get("source_review")})
    evidence["slides"] = rows
    evidence_path = project / "evidence.json"
    write_json(evidence_path, evidence)

    confirm = deck.get("confirm")
    if isinstance(confirm, dict) and confirm.get("dir") and not confirm.get("result"):
        folder_name = confirm["dir"]
        folder = target(project, folder_name)
        names = {
            "stage1": "recommendations.stage1.json",
            "selection": "template_selection.json",
            "stage2": "recommendations.stage2.json",
            "result": "result.json",
            "session": "session.json",
        }
        confirm = {"confirmation_ref": confirm.get("confirmation_ref") or f"{folder_name}/{Path(folder_name).name}",
                   "source": source}
        for key, name in names.items():
            path = folder / name
            if path.is_file():
                confirm[key] = {"file": str(Path(folder_name) / name), "sha256": sha(path)}
    references = {"schema": 1, "kind": "references", "source": source,
                  "slides": [{"page": data["page"], "basis": data.get("basis")} for data in dataset]}
    if isinstance(confirm, dict):
        references["confirm"] = confirm
    if deck.get("contact_sheet"):
        bound_sheet = optional_bind(project, deck["contact_sheet"], "deck.contact_sheet")
        if bound_sheet:
            references["contact_sheet"] = bound_sheet
    if deck.get("library_root"):
        references["library_root"] = deck["library_root"]
    references_path = project / "references.json"
    write_json(references_path, references)

    composition = {"schema": 1, "kind": "composition", "source": source,
                   "trial_mode": deck.get("trial_mode", "svg"),
                   "evidence_sha256": sha(evidence_path),
                   "references_sha256": sha(references_path)}
    comp_rows = []
    for data in dataset:
        row = {"page": data["page"], "nature": data.get("nature"),
               "trial_review": data.get("trial_review")}
        for key in ("trial_svg", "trial_render"):
            if data.get(key):
                row[key] = bind(project, data[key], f"P{data['page']:02} {key}")
        if data.get("focal_panels") is not None:
            row["focal_panels"] = data["focal_panels"]
        comp_rows.append(row)
    composition["slides"] = comp_rows
    composition_path = project / "composition.json"
    write_json(composition_path, composition)

    construction = {"schema": 1, "kind": "construction", "source": source,
                    "slides": [{"page": data["page"], "pptmaster": data.get("pptmaster")} for data in dataset]}
    if deck.get("design_spec"):
        bound_spec = optional_bind(project, deck["design_spec"], "deck.design_spec")
        if bound_spec:
            construction["design_spec"] = bound_spec
    if deck.get("spec_lock"):
        bound_lock = optional_bind(project, deck["spec_lock"], "deck.spec_lock")
        if bound_lock:
            construction["spec_lock"] = bound_lock
    construction_path = project / "construction.json"
    write_json(construction_path, construction)

    plan = {"source": source, "slides": []}
    if deck.get("navigation_bottom") is not None:
        plan["navigation_bottom"] = deck["navigation_bottom"]
    if deck.get("expected_result_pages") is not None:
        plan["expected_result_pages"] = deck["expected_result_pages"]
    if isinstance(deck.get("style_memory"), dict):
        plan["style_memory"] = deck["style_memory"]
    for data in dataset:
        slide = {
            "page": data["page"], "kind": data["kind"], "basis": data.get("basis"),
            "groups": data.get("groups", []), "layout": data.get("layout"),
            "nature": data.get("nature"), "pptmaster": data.get("pptmaster"),
            "page_claim": data["claim"], "page_source": data["source"],
            "evidence_order": data["reading_order"],
        }
        if data["kind"] in CHAPTER_FOR:
            slide["chapter"] = CHAPTER_FOR[data["kind"]]
        if data["kind"] == "toc" and data.get("chapters") is not None:
            slide["chapters"] = data["chapters"]
        plan["slides"].append(slide)
    plan_path = project / "plan.json"
    write_json(plan_path, plan)

    result = {"pages": len(dataset), "files": [str(evidence_path.name), str(references_path.name),
                                               str(composition_path.name), str(construction_path.name),
                                               str(plan_path.name)]}
    if check_gates:
        from check_plan import check as plan_check
        from check_design_modules import check as module_check
        issues = plan_check(plan) + module_check(plan)
        if issues:
            raise ValueError("计划结构未通过：\n" + "\n".join(issues))
        result["gates"] = "plan/modules ok"
    return result


def import_project(project):
    """把已有的五份清单反解成片段，便于迁移旧项目。"""
    project = Path(project).resolve()
    plan = read_json(project / "plan.json")
    evidence = read_json(project / "evidence.json")
    references = read_json(project / "references.json")
    composition = read_json(project / "composition.json")
    construction = read_json(project / "construction.json")
    deck = {"source": plan["source"], "mode": evidence.get("mode", "new"),
            "paper": evidence.get("paper"), "contact_sheet": references.get("contact_sheet"),
            "design_spec": construction.get("design_spec"), "spec_lock": construction.get("spec_lock"),
            "pages": len(plan["slides"])}
    if plan.get("navigation_bottom") is not None:
        deck["navigation_bottom"] = plan["navigation_bottom"]
    if evidence.get("baseline"):
        deck["baseline"] = evidence["baseline"]
        deck["changed_pages"] = evidence.get("changed_pages", [])
        deck["preserve_media"] = evidence.get("preserve_media", False)
    confirm = references.get("confirm")
    if isinstance(confirm, dict) and confirm.get("result"):
        folder = Path(confirm["result"]["file"]).parent
        deck["confirm"] = {"dir": str(folder), "confirmation_ref": confirm.get("confirmation_ref")}
    write_json(project / "deck.json", deck)
    pages = project / "pages"
    pages.mkdir(exist_ok=True)
    for index, slide in enumerate(plan["slides"], 1):
        ev = evidence["slides"][index - 1]
        ref = references["slides"][index - 1]
        comp = composition["slides"][index - 1]
        con = construction["slides"][index - 1]
        figures = []
        for figure in ev.get("figures", []):
            item = {k: v for k, v in figure.items() if k != "asset_sha256"}
            figures.append(item)
        fragment = {
            "page": slide["page"], "kind": slide["kind"], "claim": ev["claim"],
            "source": ev["source"], "reading_order": ev["reading_order"],
            "source_review": ev.get("source_review"), "on_screen": ev.get("on_screen", []),
            "figures": figures, "groups": slide.get("groups", []), "layout": slide.get("layout"),
            "basis": ref["basis"], "nature": comp.get("nature"), "pptmaster": con.get("pptmaster"),
            "trial_review": comp.get("trial_review"),
        }
        if slide["kind"] in CHAPTER_FOR:
            fragment["chapter"] = CHAPTER_FOR[slide["kind"]]
        for key in ("trial_svg", "trial_render"):
            if comp.get(key):
                fragment[key] = comp[key]["file"] if isinstance(comp[key], dict) else comp[key]
        if comp.get("focal_panels") is not None:
            fragment["focal_panels"] = comp["focal_panels"]
        write_json(pages / f"p{index:02}.json", fragment)
    return {"pages": len(plan["slides"])}
