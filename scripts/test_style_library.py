import base64
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest
import style_library as sl

PNG = base64.b64decode(
    "iVBORw0KGgoAAAANSUhEUgAAAAEAAAABCAYAAAAfFcSJAAAADUlEQVR42mP8z8BQDwAEhQGAhKmMIQAAAABJRU5ErkJggg==")


def palette(**over):
    colors = {"bg": "#FFFFFF", "band": "#EAF2F9", "primary": "#1F3A5C",
              "accent": "#B03A48", "text": "#2C3B4E", "muted": "#5D6E80",
              "line": "#D9E2EC"}
    colors.update(over)
    return colors


def style(**over):
    data = {
        "canvas": {"format": "ppt169", "width": 1280, "height": 720,
                   "viewBox": "0 0 1280 720"},
        "colors": palette(),
        "typography": {"fonts": {"title": "Microsoft YaHei", "body": "Microsoft YaHei",
                                 "fallback": "Arial"},
                       "sizes": {"display": 40, "title": 30, "heading": 21,
                                 "body": 17, "caption": 16}},
        "components": [
            {"name": "页眉带", "role": "header_nav",
             "geometry": {"x": 0, "y": 0, "w": 1280, "h": 60},
             "rules": ["只放当前章名"]},
            {"name": "圆形页码", "role": "page_number",
             "geometry": {"x": 1200, "y": 674, "w": 28, "h": 28},
             "rules": ["右下角，正文页统一"]}],
        "motifs": [
            {"name": "左大图＋右竖条结论", "applies_to": ["results"],
             "reading_order": ["左侧原图组", "右侧结论条"]}],
        "rules": ["正文页不叠第二个大标题"],
    }
    data.update(over)
    return data


class StyleLibraryTests(unittest.TestCase):
    def setUp(self):
        holder = TemporaryDirectory()
        self.addCleanup(holder.cleanup)
        self.dir = Path(holder.name)
        sl.LIB = self.dir / "lib"
        sl.INDEX = sl.LIB / "index.json"
        self.ref = self.dir / "cover.png"
        self.ref.write_bytes(PNG)

    def test_add_list_and_export_roundtrip(self):
        made = sl.create(style(), "SL-01", "浅蓝期刊组会", refs=[self.ref])
        self.assertEqual(made["status"], "draft")
        self.assertEqual(made["version"], 1)
        listed = sl.library_index()["styles"]
        self.assertEqual([s["id"] for s in listed], ["SL-01"])
        out = self.dir / "out"
        _, files = sl.export("SL-01", out)
        self.assertTrue(files[0].is_file() and files[1].is_file())
        self.assertIn("- bg: #FFFFFF", files[0].read_text(encoding="utf-8"))
        lock = self.dir / "spec_lock.md"
        lock.write_text(sl.tokens_markdown(sl.load_style("SL-01")), encoding="utf-8")
        sl.check("SL-01", lock)

    def test_check_reports_drift(self):
        sl.create(style(), "SL-01", "浅蓝期刊组会")
        lock = self.dir / "spec_lock.md"
        lock.write_text(sl.tokens_markdown(sl.load_style("SL-01")), encoding="utf-8")
        lock.write_text(lock.read_text(encoding="utf-8").replace("#B03A48", "#B03A49"),
                        encoding="utf-8")
        with self.assertRaisesRegex(ValueError, "不符"):
            sl.check("SL-01", lock)

    def test_low_contrast_palette_rejected(self):
        with self.assertRaisesRegex(ValueError, "对比度"):
            sl.create(style(colors=palette(text="#777777")), "SL-01", "灰字")

    def test_band_text_must_contrast_the_band(self):
        dark = palette(band="#0C4994", band_text="#1F3A5C")
        with self.assertRaisesRegex(ValueError, "band_text"):
            sl.create(style(colors=dark), "SL-01", "蓝带深字")
        ok = palette(band="#0C4994", band_text="#FFFFFF")
        sl.create(style(colors=ok), "SL-01", "蓝带白字")
        self.assertEqual(sl.load_style("SL-01")["colors"]["band_text"], "#FFFFFF")

    def test_inverted_type_scale_rejected(self):
        bad = {"fonts": {"title": "Microsoft YaHei", "body": "Microsoft YaHei"},
               "sizes": {"display": 40, "title": 18, "heading": 30, "body": 17,
                         "caption": 16}}
        with self.assertRaisesRegex(ValueError, "倒挂"):
            sl.create(style(typography=bad), "SL-01", "倒挂")

    def test_oversized_body_text_rejected(self):
        bad = {"fonts": {"title": "Microsoft YaHei", "body": "Microsoft YaHei"},
               "sizes": {"display": 40, "title": 30, "heading": 21, "body": 11,
                         "caption": 9}}
        with self.assertRaisesRegex(ValueError, "投影下限"):
            sl.create(style(typography=bad), "SL-01", "小字")

    def test_component_outside_canvas_rejected(self):
        bad = [{"name": "页码", "role": "page_number",
                "geometry": {"x": 1250, "y": 674, "w": 40, "h": 40},
                "rules": ["右下角"]}]
        with self.assertRaisesRegex(ValueError, "超出画布"):
            sl.create(style(components=bad), "SL-01", "越界")

    def test_motif_needs_reading_order(self):
        bad = [{"name": "四宫格", "applies_to": ["results"], "reading_order": ["一"]}]
        with self.assertRaisesRegex(ValueError, "看图顺序"):
            sl.create(style(motifs=bad), "SL-01", "无读序")

    def test_approve_requires_evidence_and_source(self):
        sl.create(style(), "SL-01", "浅蓝期刊组会", note="用户提供的组会模板截图")
        with self.assertRaisesRegex(ValueError, "来源图或外观预览"):
            sl.approve("SL-01", "user:2026-12-15")
        sl.revise("SL-01", None, refs=[self.ref])
        self.assertEqual(sl.load_style("SL-01")["version"], 2)
        approved = sl.approve("SL-01", "user:2026-12-15")
        self.assertEqual(approved["status"], "approved")

    def test_revise_bumps_version_and_resets_status(self):
        sl.create(style(), "SL-01", "浅蓝期刊组会", refs=[self.ref],
                  note="用户提供的组会模板截图")
        sl.approve("SL-01", "user:2026-12-15")
        new = self.dir / "v2.json"
        new.write_text('{"rules": ["标题加重"]}', encoding="utf-8")
        bumped = sl.revise("SL-01", new)
        self.assertEqual((bumped["version"], bumped["status"]), (2, "draft"))
        self.assertEqual(bumped["approved_by"], "")
        self.assertEqual(bumped["rules"], ["标题加重"])

    def test_import_spec_lock_marks_geometry_pending(self):
        lock = self.dir / "old" / "spec_lock.md"
        lock.parent.mkdir()
        lock.write_text(sl.tokens_markdown({**style(), "id": "SL-09", "name": "旧稿",
                                            "version": 1}), encoding="utf-8")
        imported = sl.import_lock(lock, "SL-02", "深色组会")
        self.assertEqual(imported["status"], "draft")
        self.assertTrue(any("待补" in m["name"] for m in imported["motifs"]))
        self.assertIn("bg", imported["colors"])


if __name__ == "__main__":
    unittest.main()
