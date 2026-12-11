
import unittest
from composition_proof import validate_page, validate_background_section

class CompositionProof(unittest.TestCase):
    def setUp(self):
        self.e={"page":6,"kind":"result","on_screen":[{"mode":"paraphrase","text":"联合组低于抗体单药"},
                                                    {"mode":"paraphrase","text":"另一模型联合组低于单药"}]}
        self.boxes={"a":{"box":[.08,.30,.38,.33]},"b":{"box":[.61,.30,.31,.33]}}
        self.texts=[("联合组低于抗体单药",[.09,.67,.30,.04]),
                    ("另一模型联合组低于单药",[.61,.67,.30,.04])]
        self.refs={"svg":"base.svg"}
        self.regions={"primary":[.05,.12,.35,.7],"side":[.45,.12,.48,.7]}
        self.review={"basis_links":[{"source_ids":["primary","side"],"relation":"left_of",
                                     "targets":[{"panel":"a"},{"panel":"b"}]}],
                     "figure_text_pairs":[
          {"id":"a","visual_role":"comparison","panels":["a"],"text_rows":[1],
           "screen_comparison":{"rows":[1],"test":"联合组","control":"抗体单药","finding":"低于"}},
          {"id":"b","visual_role":"comparison","panels":["b"],"text_rows":[2],
           "screen_comparison":{"rows":[2],"test":"联合组","control":"单药","finding":"低于"}}]}
        self.c={"trial_review":self.review}

    def verify(self):
        validate_page(self.e,self.c,self.refs,self.texts,self.boxes,self.regions)

    def test_valid(self):
        self.verify()

    def test_single_observation_requires_real_finding_and_exception(self):
        self.review["figure_text_pairs"][0].update(visual_role="observation",screen_comparison={
            "rows":[1],"observed":"联合组","finding":"低于抗体单药"})
        with self.assertRaisesRegex(ValueError,"为何没有比较"): self.verify()
        self.review["figure_text_pairs"][0]["screen_comparison"]["why_no_comparator"]="没有同条件对照，图只用于定位"
        self.verify()

    def test_native_pdf_text_geometry_reads_actual_page(self):
        import pymupdf
        from composition_proof import pdf_geometry
        with pymupdf.open() as doc:
            page=doc.new_page(width=720,height=405)
            page.insert_text((42,110),"Trial evidence")
            text,box=pdf_geometry(page)[0]
        self.assertEqual(text,"Trial evidence")
        self.assertAlmostEqual(box[0],42/720,places=3)
        self.assertLess(box[1],110/405)

    def test_selected_basis_but_unmapped(self):
        self.review.pop("basis_links")
        with self.assertRaisesRegex(ValueError,"真实对应"): self.verify()

    def test_never_accept_invented_svg_region(self):
        self.review["basis_links"][0]["source_ids"][1]="invented"
        with self.assertRaisesRegex(ValueError,"源 SVG"): self.verify()

    def test_never_accept_swapped_trial_layout(self):
        self.review["basis_links"][0]["targets"].reverse()
        with self.assertRaisesRegex(ValueError,"未|没有落实"): self.verify()

    def test_caption_is_at_wrong_model(self):
        self.texts[0]=(self.texts[0][0],[.62,.67,.28,.04])
        with self.assertRaisesRegex(ValueError,"更靠近别组"): self.verify()

    def test_caption_covers_evidence(self):
        self.texts[0]=(self.texts[0][0],[.12,.35,.28,.04])
        with self.assertRaisesRegex(ValueError,"覆盖"): self.verify()

    def test_caption_describes_endpoint_but_not_result(self):
        self.texts[0]=("仅观察肿瘤体积",self.texts[0][1])
        self.e["on_screen"][0]["text"]=self.texts[0][0]
        with self.assertRaisesRegex(ValueError,"比较双方和差异"): self.verify()

    def test_background_not_replaced_with_generic_checklist(self):
        e={"slides":[{"page":3,"kind":"background"}]}
        c={"slides":[{"trial_review":{"background_flow":{"gap":[1],"question":[2]}}}]}
        with self.assertRaisesRegex(ValueError,"已有原文依据"): validate_background_section(e,c)

    def test_background_can_be_split_across_pages(self):
        e={"slides":[{"page":3,"kind":"background"},{"page":4,"kind":"background"}]}
        c={"slides":[{"trial_review":{"background_flow":{"gap":[1],"prior":[2]}}},
                     {"trial_review":{"background_flow":{"question":[1]}}}]}
        validate_background_section(e,c)
        c["slides"].reverse()
        with self.assertRaisesRegex(ValueError,"逐页顺序"):validate_background_section(e,c)
