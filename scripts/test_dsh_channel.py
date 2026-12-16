import json
import tempfile
import unittest
from pathlib import Path

import dsh_confirm
from stage_contract import browser, check_manifest, sha


def dump(path, data):
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(data, ensure_ascii=False), encoding="utf-8")
    return path


def read(path):
    return json.loads(Path(path).read_text(encoding="utf-8"))


class DshChannelTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.project = Path(self.temp.name)
        self.answers = dump(self.project / "answers.json", {
            "asked_at": "2026-12-16T10:00:00+08:00",
            "question_ids": ["stage1", "stage2"],
            "stage1": {"mode": "free_design", "canvas": "16:9", "audience": "组会"},
            "stage2": {"design_direction": "主图放大 + 图旁短句", "page_count": 3},
        })
        dsh_confirm.build(self.project, self.answers)

    def confirm(self):
        confirm = {"confirmation_ref": "dsh/2026-12-16T10:00:00", "source": "paper"}
        for key, name in dsh_confirm.NAMES.items():
            path = self.project / "confirm_ui" / name
            confirm[key] = {"file": f"confirm_ui/{name}", "sha256": sha(path)}
        return confirm

    def test_receipts_satisfy_contract(self):
        data = {"source": "paper", "slides": [{}, {}, {}], "confirm": self.confirm()}
        browser(data, self.project, 3)

    def test_page_count_mismatch_rejected(self):
        data = {"source": "paper", "slides": [{}, {}], "confirm": self.confirm()}
        with self.assertRaisesRegex(ValueError, "回执范围|页数"):
            browser(data, self.project, 2)

    def test_dsh_receipt_needs_question_ids(self):
        result_path = self.project / "confirm_ui/result.json"
        result = read(result_path)
        result.pop("question_ids")
        dump(result_path, result)
        session_path = self.project / "confirm_ui/session.json"
        session = read(session_path)
        session["result_version"] = sha(result_path)
        dump(session_path, session)
        data = {"source": "paper", "slides": [{}, {}, {}], "confirm": self.confirm()}
        with self.assertRaisesRegex(ValueError, "question_ids"):
            browser(data, self.project, 3)

    def delivery(self, with_presented=True):
        for name in ("deck.pptx", "montage.png", "release.json"):
            (self.project / name).write_bytes(b"x")
        for name in ("deck.pptx", "montage.png", "release.json"):
            (self.project / name).write_bytes(b"x" + name.encode())
        data = {"schema": 1, "kind": "delivery", "source": "paper",
                "pptx": {"file": "deck.pptx", "sha256": sha(self.project / "deck.pptx")},
                "preview": {"file": "montage.png", "sha256": sha(self.project / "montage.png")},
                "release": {"file": "release.json", "sha256": sha(self.project / "release.json")},
                "destination": "DSH 文件卡（present）"}
        if with_presented:
            data["presented"] = {"turn_ref": "turn-2026-12-16T10:10",
                                 "files": [{"file": "deck.pptx", "sha256": sha(self.project / "deck.pptx")}]}
        return dump(self.project / "delivery.json", data)

    def test_delivery_accepts_presented_without_message_id(self):
        check_manifest(7, self.delivery())

    def test_delivery_without_any_receipt_rejected(self):
        with self.assertRaisesRegex(ValueError, "交付记录"):
            check_manifest(7, self.delivery(with_presented=False))


if __name__ == "__main__":
    unittest.main()
