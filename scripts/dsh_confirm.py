"""DSH 通道的画前确认：把 ask_user_question 的答案写成 PPT Master 兼容回执。

不启动浏览器。五件文件与 confirm_ui 同名同结构，额外记录 channel=dsh、
question_ids 与 asked_at；stage_contract.browser 会照旧校验整条版本链。
"""
from __future__ import annotations

import argparse
import hashlib
import json
from datetime import datetime, timezone
from pathlib import Path

NAMES = {
    "stage1": "recommendations.stage1.json",
    "selection": "template_selection.json",
    "stage2": "recommendations.stage2.json",
    "result": "result.json",
    "session": "session.json",
}


def read_json(path):
    return json.loads(Path(path).read_text(encoding="utf-8-sig"))


def write_json(path, data):
    path = Path(path)
    path.write_text(json.dumps(data, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")


def sha(path):
    with Path(path).open("rb") as stream:
        return hashlib.file_digest(stream, "sha256").hexdigest()


def canonical_sha(data):
    return hashlib.sha256(
        json.dumps(data, ensure_ascii=False, sort_keys=True, separators=(",", ":")).encode()
    ).hexdigest()


def nonempty(value):
    return isinstance(value, str) and bool(value.strip())


def build(project, answers_path, folder="confirm_ui"):
    project = Path(project).resolve()
    answers = read_json(answers_path)
    if not isinstance(answers, dict):
        raise ValueError("答案文件根节点必须是对象")
    asked_at = answers.get("asked_at") or datetime.now(timezone.utc).astimezone().isoformat(timespec="seconds")
    question_ids = answers.get("question_ids")
    if not isinstance(question_ids, list) or not question_ids or not all(nonempty(x) for x in question_ids):
        raise ValueError("缺 question_ids：记录本次 ask_user_question 的问题标识列表")
    stage1 = answers.get("stage1")
    stage2 = answers.get("stage2")
    if not isinstance(stage1, dict) or not isinstance(stage2, dict):
        raise ValueError("缺 stage1 / stage2：分别记录画前两阶段的答案")
    mode = stage1.get("mode") or "free_design"
    if mode not in ("free_design", "templates"):
        raise ValueError("stage1.mode 需为 free_design 或 templates")
    canvas = stage1.get("canvas") or "16:9"
    page_count = stage2.get("page_count", answers.get("pages"))
    if type(page_count) is not int or page_count < 1:
        raise ValueError("stage2.page_count 必须是正整数")
    if stage2.get("refine_spec") not in (False, None):
        raise ValueError("科研路线 refine_spec 必须为 false：开画前不弹评审设计规范")
    direction = stage2.get("design_direction")
    if not nonempty(direction):
        raise ValueError("stage2.design_direction 缺设计方向（实际选定的视觉关系）")

    out = project / folder
    out.mkdir(parents=True, exist_ok=True)
    selection_core = {"mode": mode, "canvas": canvas,
                      "templates": stage1.get("templates", []), "direction": direction}
    selection_sha = canonical_sha(selection_core)

    stage1_doc = {"stage": "stage1", "mode": mode, "canvas": canvas,
                  "audience": stage1.get("audience", ""), "asked_at": asked_at,
                  "question_ids": question_ids, "channel": "dsh"}
    selection_doc = {"status": "confirmed", "mode": mode, "canvas": canvas,
                     "templates": stage1.get("templates", []), "page_count": page_count,
                     "selection_sha256": selection_sha}
    stage2_doc = {"stage": "stage2", "selection_sha256": selection_sha,
                  "design_direction": direction, "page_count": page_count,
                  "refine_spec": False, "asked_at": asked_at,
                  "question_ids": question_ids, "channel": "dsh"}
    write_json(out / NAMES["stage1"], stage1_doc)
    write_json(out / NAMES["selection"], selection_doc)
    write_json(out / NAMES["stage2"], stage2_doc)

    result = {"stage": "final", "status": "confirmed", "channel": "dsh",
              "stage1_sha256": canonical_sha(stage1_doc), "selection_sha256": selection_sha,
              "page_count": page_count, "refine_spec": False,
              "question_ids": question_ids, "asked_at": asked_at}
    write_json(out / NAMES["result"], result)
    session = {"event": "final-submitted", "channel": "dsh",
               "result_version": sha(out / NAMES["result"]),
               "template_selection_version": sha(out / NAMES["selection"]),
               "recommendation_version": sha(out / NAMES["stage2"]),
               "asked_at": asked_at}
    write_json(out / NAMES["session"], session)

    deck_path = project / "deck.json"
    if deck_path.is_file():
        deck = read_json(deck_path)
        deck["confirm"] = {"dir": folder, "confirmation_ref": f"dsh/{asked_at}"}
        if not deck.get("pages"):
            deck["pages"] = page_count
        write_json(deck_path, deck)
    return {"dir": str(out), "page_count": page_count, "selection_sha256": selection_sha}


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("project", type=Path)
    parser.add_argument("answers", type=Path)
    parser.add_argument("--dir", default="confirm_ui")
    args = parser.parse_args(argv)
    try:
        result = build(args.project, args.answers, args.dir)
    except (OSError, ValueError) as exc:
        parser.exit(1, f"停止：{exc}\n")
    print(f"已写入 DSH 两阶段回执：{result['dir']}（{result['page_count']} 页）")


if __name__ == "__main__":
    main()
