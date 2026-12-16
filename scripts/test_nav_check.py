import json
import tempfile
import unittest
from pathlib import Path

from pptx import Presentation
from pptx.dml.color import RGBColor
from pptx.enum.shapes import MSO_SHAPE
from pptx.util import Inches

from nav_check import check

TITLES = (("background", "研究背景和意义", "1"), ("result", "研究结果", "2"))


def build(path, mutate=False):
    deck = Presentation()
    deck.slide_width = Inches(13.333)
    deck.slide_height = Inches(7.5)
    for index, (_, title, number) in enumerate(TITLES):
        slide = deck.slides.add_slide(deck.slide_layouts[6])
        band = slide.shapes.add_shape(MSO_SHAPE.RECTANGLE, 0, 0, deck.slide_width, Inches(0.4))
        band.fill.solid()
        band.fill.fore_color.rgb = RGBColor(0x1F, 0x6B, 0x3A)
        band.text_frame.text = title
        page = slide.shapes.add_textbox(Inches(12.2), 0, Inches(1), Inches(0.4))
        page.text_frame.text = number
        if mutate and index == 1:
            page.text_frame.paragraphs[0].runs[0].font.color.rgb = RGBColor(0xCC, 0x00, 0x00)
    deck.save(path)
    return path


def plan():
    return {"navigation_bottom": 0.09,
            "slides": [{"page": index, "kind": kind} for index, (kind, _, _) in enumerate(TITLES, 1)]}


class NavCheckTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.path = Path(self.temp.name) / "deck.pptx"

    def test_consistent_navigation_passes(self):
        build(self.path)
        self.assertEqual(check(plan(), self.path), [])

    def test_changed_navigation_style_is_reported(self):
        build(self.path, mutate=True)
        problems = check(plan(), self.path)
        self.assertTrue(problems)
        self.assertIn("导航", problems[0])


if __name__ == "__main__":
    unittest.main()
