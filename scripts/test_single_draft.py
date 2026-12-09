import json,tempfile,unittest
from pathlib import Path
import pymupdf
from PIL import Image
from evidence_gate import validate_evidence
from draft_first import actual_boxes
from final_render import bind_final_render
from stage_contract import sha,check_manifest
from workflow_steps import act,record

class SingleDraftTests(unittest.TestCase):
    def setUp(self):
        t=tempfile.TemporaryDirectory(); self.addCleanup(t.cleanup); self.d=Path(t.name)
        self.pdf=self.d/'paper.pdf'; self.png=self.d/'panel.png'; self.render=self.d/'render.png'
        self.ev=self.d/'evidence.json'; self.c=self.d/'composition.json'; self.svg=self.d/'01.svg'
        with pymupdf.open() as doc:
            p=doc.new_page(width=600,height=400)
            p.insert_text((15,30),'Repair pathways showed no significant difference.')
            p.draw_rect((60,80,300,240),color=(.2,.3,.5),fill=(.2,.3,.5))
            doc.save(self.pdf)
            p.get_pixmap(clip=pymupdf.Rect(60,80,300,240),alpha=False).save(self.png)
            p.get_pixmap(alpha=False).save(self.render)
        self.fixture={"schema":1,"source":"fixture","kind":"evidence","mode":"new","paper":self.bind(self.pdf),
            "slides":[{"page":1,"kind":"result","claim":"No difference","source":"PDF page 1","reading_order":["a"],
            "source_review":dict(status="pass",pdf_page=1,source_fragment="no significant difference",
                supports="No difference",comparison="Compare groups"),
            "figures":[dict(panel="a",priority="primary",asset="panel.png",asset_sha256=sha(self.png),
                pdf_page=1,pdf_box=[60,80,300,240],crop_review="Panel retained")]}]}
        self.ev.write_text(json.dumps(self.fixture))
    def bind(self,path):
        return {"file":path.name,"sha256":sha(path)}
    def test_real_pdf_crop(self):
        validate_evidence(self.ev,self.fixture)
    def test_false_source_fragment(self):
        self.fixture["slides"][0]["source_review"]["source_fragment"]="MMEJ dominates without question"
        with self.assertRaisesRegex(ValueError,"短引"):
            validate_evidence(self.ev,self.fixture)
    def test_wrong_crop_even_with_new_hash(self):
        Image.new("RGB",(240,160),"white").save(self.png)
        self.fixture["slides"][0]["figures"][0]["asset_sha256"]=sha(self.png)
        with self.assertRaisesRegex(ValueError,"不是登记"):
            validate_evidence(self.ev,self.fixture)
    def draft(self,gray=False):
        shape='<rect x="60" y="80" width="240" height="160" fill="gray"/>' if gray else '<image href="panel.png" x="60" y="80" width="240" height="160"/>'
        self.svg.write_text('<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 600 400">'+shape+'</svg>')
        self.c.write_text(json.dumps({"schema":1,"kind":"composition","source":"fixture","evidence_sha256":sha(self.ev),
            "trial_mode":"svg","slides":[dict(page=1,nature={"focal_point":"a"},trial_svg=self.bind(self.svg),
            trial_render=self.bind(self.render),focal_panels=["a"],trial_review=dict(status="pass",reading_path="First a",
            spacing="Nearby comparison",legibility="Readable",figure_read="Read original labels"))]}))
    def test_one_draft_needs_no_pptx_or_pilot(self):
        self.draft()
        check_manifest(3,self.c)
        self.assertAlmostEqual(actual_boxes(self.c,self.ev)[1]["a"]["box"][2],.4)
    def test_gray_svg_not_real(self):
        self.draft(gray=True)
        with self.assertRaisesRegex(ValueError,"灰框"):
            actual_boxes(self.c,self.ev)
    def test_stage3_start_checks_browser_not_later(self):
        f=self.d/'refs.json'
        f.write_text(json.dumps({"schema":1,"kind":"references","source":"fixture","slides":[{"page":1,"basis":{"id":"sample"}}]}))
        s=self.d/'state.json'
        s.write_text(json.dumps({str(i):dict(status="pass",review="fixture",artifacts=[record(s,str(x))])
                                 for i,x in ((1,self.ev),(2,f))}))
        with self.assertRaisesRegex(ValueError,"两阶段回执"):
            act(s,"start",3)
    def test_same_version_pdf_renders(self):
        qa=self.d/'qa.json'; qa.write_text(json.dumps({"slides":[{"render":"render.png"}]}))
        bind_final_render(self.pdf,qa,{})
        Image.new("RGB",(600,400),"black").save(self.render)
        with self.assertRaisesRegex(ValueError,"不是同一页"):
            bind_final_render(self.pdf,qa,{})
if __name__=="__main__":
    unittest.main()

