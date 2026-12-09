import json, tempfile, unittest
from pathlib import Path
from PIL import Image
from pptx import Presentation
from pptx.util import Inches
import pymupdf
from stage_contract import sha, check_manifest
from draft_first import actual_boxes, bind_to_plan
from workflow_steps import act, record

class DraftFirstTest(unittest.TestCase):
    def setUp(self):
        t=tempfile.TemporaryDirectory()
        self.addCleanup(t.cleanup)
        self.root=Path(t.name)
        self.e=self.root/"evidence.json"
        self.c=self.root/"composition.json"
        self.a=self.root/"evidence.png"
        Image.new("RGB",(120,80),"navy").save(self.a)
        self.e.write_text(json.dumps({"source":"paper","slides":[{"page":1,"kind":"result",
            "figures":[{"panel":"4a","asset":self.a.name,"asset_sha256":sha(self.a),"priority":"primary"}]}]}))
        self.deck=self.root/"trial.pptx"
        self.pdf=self.root/"trial.pdf"
        self.png=self.root/"trial.png"
        self.state()
    def bind(self,p):
        return {"file":p.name,"sha256":sha(p)}
    def state(self,gray=False,wrong_pdf=False):
        p=Presentation(); p.slide_width=Inches(10); p.slide_height=Inches(6)
        slide=p.slides.add_slide(p.slide_layouts[6])
        if not gray:
            slide.shapes.add_picture(str(self.a),Inches(1),Inches(1),Inches(6),Inches(4))
        p.save(self.deck)
        with pymupdf.open() as doc:
            pg=doc.new_page(width=720,height=432)
            if not gray and not wrong_pdf:
                pg.insert_image(pymupdf.Rect(72,72,504,360),filename=self.a)
            doc.save(self.pdf)
            pg.get_pixmap(alpha=False).save(self.png)
        self.data={"schema":1,"kind":"composition","source":"paper","evidence_sha256":sha(self.e),
            "trial_pptx":self.bind(self.deck),"trial_pdf":self.bind(self.pdf),"slides":[{"page":1,"nature":{"focal_point":"4a"},
            "focal_panels":["4a"],"trial_render":self.bind(self.png),"trial_review":{"status":"pass","reading_path":"fig first",
            "spacing":"control nearby","legibility":"read groups","figure_read":"4a groups"}}]}
        self.write()
    def write(self):
        self.c.write_text(json.dumps(self.data))
    def test_measure_from_real_picture(self):
        rows=actual_boxes(self.c,self.e)
        self.assertAlmostEqual(rows[1]["4a"]["box"][2],.6)
    def test_sketch_file_not_a_trial(self):
        self.data["slides"][0]["sketch"]=self.data["slides"][0].pop("trial_render")
        self.write()
        with self.assertRaises(ValueError):
            check_manifest(3,self.c)
    def test_step3_cannot_pass_without_real_image(self):
        self.state(gray=True)
        fake_stage2=self.root/"S2.json";fake_stage2.write_text("{}")
        state=self.root/"state.json"
        state.write_text(json.dumps({str(k):{"status":"pass","review":"test fixture","artifacts":[record(state,str(path))]}
                                     for k,path in ((1,self.e),(2,fake_stage2))}))
        st=json.loads(state.read_text()); st["3"]={"status":"in_progress"}
        state.write_text(json.dumps(st))
        with self.assertRaisesRegex(ValueError,"没有唯一"):
            act(state,"pass",3,[str(self.c)],"test fixture")
    def test_wrong_pdf_fails_even_if_png_matches_it(self):
        self.state(wrong_pdf=True)
        with self.assertRaisesRegex(ValueError,"没出现在"):
            actual_boxes(self.c,self.e)
    def test_late_relayout_blocks(self):
        measured=actual_boxes(self.c,self.e)
        f={"panel":"4a","asset":self.a.name,"box":measured[1]["4a"]["box"].copy()}
        p={"slides":[{"page":1,"kind":"result","layout":{"focal_panels":["4a"]},"groups":[{"figures":[f]}]}]}
        bind_to_plan(p,self.c,self.c,self.data,measured)
        f["box"][2]=.25
        with self.assertRaisesRegex(ValueError,"不是从"):
            bind_to_plan(p,self.c,self.c,self.data,measured)
    def test_old_evidence_hash_fails(self):
        self.e.write_text(self.e.read_text()+" ")
        with self.assertRaisesRegex(ValueError,"未绑定"):
            actual_boxes(self.c,self.e)
if __name__=="__main__":
    unittest.main()

