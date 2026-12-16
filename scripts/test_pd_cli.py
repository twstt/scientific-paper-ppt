import json
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

PD = Path(__file__).parent / "pd.py"


def run(project, *args):
    return subprocess.run([sys.executable, "-X", "utf8", str(PD), "-p", str(project), *args],
                          capture_output=True, text=True, encoding="utf-8", errors="replace")


def dump(path, data):
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(data, ensure_ascii=False), encoding="utf-8")


class PdCliTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.project = Path(self.temp.name)
        self.project.mkdir(exist_ok=True)
        dump(self.project / "deck.json", {"source": "DOI 10.1/test", "mode": "new", "pages": 1,
                                          "paper": "paper.pdf"})
        dump(self.project / "pages/p01.json", {
            "page": 1, "kind": "cover", "claim": "封面", "source": "DOI 10.1/test",
            "reading_order": ["title"], "figures": [],
        })

    def test_next_points_at_current_step(self):
        result = run(self.project, "next")
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertIn("check --step 1", result.stdout)

    def test_next_after_start_points_at_pass(self):
        dump(self.project / "workflow_steps.json", {"1": {"status": "in_progress"}})
        result = run(self.project, "next")
        self.assertIn("pass 1", result.stdout)

    def test_status_is_bounded_and_names_missing_fields(self):
        result = run(self.project, "status")
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertLessEqual(len(result.stdout.strip().splitlines()), 30)
        self.assertIn("当前第 1 步", result.stdout)
        self.assertIn("P01.basis", result.stdout)

    def test_figure_crop_writes_evidence_entry(self):
        import pymupdf
        paper = self.project / "paper.pdf"
        with pymupdf.open() as doc:
            page = doc.new_page(width=400, height=300)
            page.insert_text((50, 120), "Figure 1 panel content", fontsize=18)
            doc.save(paper)
        result = run(self.project, "figure", "--page", "1", "--panel", "Fig. 1",
                     "--pdf-page", "1", "--box", "20", "20", "380", "280",
                     "--out", "assets/fig1.png", "--write")
        self.assertEqual(result.returncode, 0, result.stderr + result.stdout)
        self.assertTrue((self.project / "assets/fig1.png").is_file())
        fragment = json.loads((self.project / "pages/p01.json").read_text(encoding="utf-8"))
        self.assertEqual(fragment["figures"][0]["panel"], "Fig. 1")
        merged = run(self.project, "merge")
        self.assertEqual(merged.returncode, 0, merged.stderr + merged.stdout)
        evidence = json.loads((self.project / "evidence.json").read_text(encoding="utf-8"))
        self.assertEqual(len(evidence["slides"][0]["figures"][0]["asset_sha256"]), 64)


if __name__ == "__main__":
    unittest.main()
