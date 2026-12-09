import hashlib
import json
import tempfile
import unittest
from pathlib import Path
from PIL import Image
import pymupdf
from pptx import Presentation
from pptx.util import Inches
from stage_contract import sha
from visual_gate import compare, expected, pilot, pptx_check, required_pilots, svg_check


class VisualGateTests(unittest.TestCase):
    def setUp(self):
        t=tempfile.TemporaryDirectory()
        self.addCleanup(t.cleanup)
        self.dir=Path(t.name)
        self.file=self.dir/"main.png"
        Image.new("RGB",(160,80),"navy").save(self.file)
        self.plan=self.dir/"plan.json"
        self.plan.write_text(json.dumps({"pilot_pages":[1],"slides":[{"kind":"result","page":1,
            "layout":{"focal_panels":["3e"]},"groups":[{"figures":[{"panel":"3e","priority":"primary",
                "asset":"main.png","box":[.1,.2,.6,.4]}]}]}]}))
        self.spec=expected(self.plan)
    def bind(self,file):
        return {"file":file.name,"sha256":sha(file)}
    def svg(self,w=600):
        f=self.dir/"01.svg"
        f.write_text(f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 1000 600"><image href="main.png" x="100" y="120" width="{w}" height="240"/></svg>')
        return f
    def pptx(self,w=6):
        deck=Presentation();deck.slide_width=Inches(10);deck.slide_height=Inches(6)
        one=deck.slides.add_slide(deck.slide_layouts[6])
        one.shapes.add_picture(str(self.file), Inches(1), Inches(1.2), Inches(w), Inches(2.4))
        f=self.dir/"sample.pptx"; deck.save(f)
        return f
    def example(self):
        deck=self.pptx()
        pdf=self.dir/"sample.pdf"
        with pymupdf.open() as doc:
            page=doc.new_page(width=720,height=432)
            page.insert_image(pymupdf.Rect(72,86.4,504,259.2),filename=self.file)
            doc.save(pdf)
            render=self.dir/"sample.png"
            page.get_pixmap(alpha=False).save(render)
        svg=self.svg()
        rec={"kind":"visual-pilot","plan_sha256":sha(self.plan),"pptx":self.bind(deck),"pdf":self.bind(pdf),
             "pages":[{"page":1,"sample_page":1,"svg":self.bind(svg),"render":self.bind(render),"status":"pass",
                       "main_evidence":"3e dominant","reading_path":"tracks first","legibility":"read axes",
                       "svg_adaptation":"wide anchor"}]}
        q=self.dir/"pilot.json";q.write_text(json.dumps(rec))
        return q,rec
    def test_good_file_geometry(self):
        self.svg()
        svg_check(self.plan,self.dir,self.spec)
        pptx_check(self.pptx(),self.spec,{1:1},1)
    def test_blind_result_width_collapses(self):
        self.svg(250)
        with self.assertRaisesRegex(ValueError,"偏离计划"):
            svg_check(self.plan,self.dir,self.spec)
    def test_pptx_diff_after_svg(self):
        with self.assertRaisesRegex(ValueError,"偏离计划"):
            pptx_check(self.pptx(2.5),self.spec,{1:1},1)
    def test_missing_other_group_caught(self):
        more=self.spec[1]+[("3f","hashOfSupport",(.8,.2,.1,.1))]
        errors,_=compare(1,more,[(sha(self.file),(.1,.2,.6,.4))])
        self.assertTrue(any("3f" in e for e in errors))
    def test_duplicate_figure_caught(self):
        errors,_=compare(1,self.spec[1],[(sha(self.file),(.1,.2,.6,.4))]*2)
        self.assertTrue(any("额外" in e for e in errors))
    def test_good_visual_pilot(self):
        path,_=self.example()
        pilot(self.plan,path,self.spec,self.dir)
    def test_pilot_placeholder_image_rejected(self):
        path,rec=self.example()
        render=self.dir/"blank.png"
        Image.new("RGB",(720,432),"white").save(render)
        rec["pages"][0]["render"]=self.bind(render);path.write_text(json.dumps(rec))
        with self.assertRaisesRegex(ValueError,"不是该代表页"):
            pilot(self.plan,path,self.spec)
    def test_pilot_requires_review_for_each(self):
        path,rec=self.example()
        rec["pages"][0]["legibility"]="";path.write_text(json.dumps(rec))
        with self.assertRaisesRegex(ValueError,"缺具体观察"):
            pilot(self.plan,path,self.spec)
    def test_pilot_svg_changed_before_batch(self):
        path,_=self.example()
        final=self.dir/"batch";final.mkdir()
        (final/"01.svg").write_text((self.dir/"01.svg").read_text()+"\n")
        with self.assertRaisesRegex(ValueError,"批量稿改了"):
            pilot(self.plan,path,self.spec,final)
    def test_declared_selection_not_enough(self):
        with self.assertRaisesRegex(ValueError,"代表页须为"):
            required_pilots({"pilot_pages":[1]},{1:[],2:[],3:[]})

if __name__=="__main__":
    unittest.main()

