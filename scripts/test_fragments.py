import json
import tempfile
import unittest
from pathlib import Path

from fragments import check, import_project, merge, sha


def dump(path, data):
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(data, ensure_ascii=False), encoding="utf-8")
    return path


class FragmentTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.project = Path(self.temp.name)
        dump(self.project / "deck.json", {"source": "DOI 10.1/test", "mode": "new", "pages": 2})
        dump(self.project / "pages/p01.json", {
            "page": 1, "kind": "cover", "claim": "封面", "source": "DOI 10.1/test",
            "reading_order": ["title"], "figures": [],
            "basis": {"mode": "custom", "reason": "库内无匹配", "structure": "页眉带+标题",
                      "candidates": ["A101.05"]},
        })
        dump(self.project / "pages/p02.json", {
            "page": 2, "kind": "background", "chapter": "研究背景和意义",
            "claim": "研究缺口：需要单细胞同时测量", "source": "p.1",
            "reading_order": ["gap"],
            "source_review": {"status": "pass", "pdf_page": 1,
                              "source_fragment": "single cell measurement of both modalities",
                              "supports": "研究缺口：需要单细胞同时测量", "comparison": "与已有认识对照"},
            "on_screen": [{"text": "研究背景和意义", "mode": "label"}],
            "figures": [],
            "basis": {"mode": "custom", "reason": "库内无匹配", "structure": "缺口→已有→问题",
                      "candidates": ["A117.05"]},
        })

    def test_merge_writes_five_manifests_and_binds_hashes(self):
        result = merge(self.project)
        self.assertEqual(result["pages"], 2)
        for name in ("evidence.json", "references.json", "composition.json",
                     "construction.json", "plan.json"):
            self.assertTrue((self.project / name).is_file(), name)
        composition = json.loads((self.project / "composition.json").read_text(encoding="utf-8"))
        self.assertEqual(composition["evidence_sha256"], sha(self.project / "evidence.json"))
        self.assertEqual(composition["references_sha256"], sha(self.project / "references.json"))
        plan = json.loads((self.project / "plan.json").read_text(encoding="utf-8"))
        self.assertEqual([s["kind"] for s in plan["slides"]], ["cover", "background"])
        self.assertEqual(plan["slides"][1]["page_claim"], "研究缺口：需要单细胞同时测量")

    def test_unknown_field_is_rejected(self):
        path = self.project / "pages/p01.json"
        data = json.loads(path.read_text(encoding="utf-8"))
        data["foo"] = 1
        dump(path, data)
        with self.assertRaisesRegex(ValueError, "不认识的字段"):
            merge(self.project)

    def test_stale_hash_is_rejected(self):
        (self.project / "paper.txt").write_text("paper", encoding="utf-8")
        dump(self.project / "deck.json", {"source": "DOI 10.1/test", "mode": "new", "pages": 2,
                                          "paper": {"file": "paper.txt", "sha256": "0" * 64}})
        with self.assertRaisesRegex(ValueError, "sha256 与当前文件不符"):
            merge(self.project)

    def test_stage_gate_reports_missing_basis_only_after_stage_two(self):
        path = self.project / "pages/p02.json"
        data = json.loads(path.read_text(encoding="utf-8"))
        data.pop("basis")
        dump(path, data)
        self.assertFalse([e for e in check(data, stage=1) if "basis" in e])
        self.assertTrue([e for e in check(data, stage=2) if "P02.basis" in e])

    def test_import_round_trip(self):
        merge(self.project)
        import_project(self.project)
        for page in (1, 2):
            self.assertTrue((self.project / f"pages/p{page:02}.json").is_file())
        merge(self.project)
        plan = json.loads((self.project / "plan.json").read_text(encoding="utf-8"))
        self.assertEqual(len(plan["slides"]), 2)

    def test_missing_later_step_files_do_not_block_early_merge(self):
        dump(self.project / "deck.json", {"source": "DOI 10.1/test", "mode": "new", "pages": 2,
                                          "contact_sheet": "assets/contact_sheet.png",
                                          "design_spec": "design_spec.md",
                                          "spec_lock": "spec_lock.md"})
        merge(self.project)
        references = json.loads((self.project / "references.json").read_text(encoding="utf-8"))
        self.assertNotIn("contact_sheet", references)
        construction = json.loads((self.project / "construction.json").read_text(encoding="utf-8"))
        self.assertNotIn("design_spec", construction)


if __name__ == "__main__":
    unittest.main()
