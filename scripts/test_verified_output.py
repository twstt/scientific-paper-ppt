from pathlib import Path
from tempfile import TemporaryDirectory
from unittest.mock import patch
import io
import json
import unittest

from PIL import Image
import pymupdf
from pptx import Presentation
from pptx.util import Inches
from evidence_gate import validate_evidence
from measure_render import measure
from on_screen import check_navigation, final_texts, text_plan, draft_texts
from stage_contract import sha
from workflow_steps import act, record

class VerifiedOutput(unittest.TestCase):
    def setUp(self):
        temp=TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.root=Path(temp.name)
    def save(self,name,data):
        p=self.root/name
        p.write_text(json.dumps(data,ensure_ascii=False),encoding="utf-8")
        return p
    def ref(self,p):
        return {"file":str(p),"sha256":sha(p)}

    def test_old_release_rejected_and_current_one_accepted(self):
        src="paper"
        old=self.root/"old.pptx"; old.write_bytes(b"old")
        fresh=self.root/"current.pptx"; fresh.write_bytes(b"current")
        prev=self.root/"view.png"; prev.write_bytes(b"view")
        qa=self.root/"qa.json"; qa.write_bytes(b"qa")
        st=self.root/"state.json"
        gates={i:self.save(f"stage{i}.json",{"source":src}) for i in range(1,5)}
        gates[5]=self.save("5.json",{"source":src,"pptx":self.ref(fresh)})
        gates[6]=self.save("6.json",{"source":src,"montage":self.ref(prev),"qa":self.ref(qa)})
        self.save("state.json",{**{str(i):{"status":"pass","review":"test","artifacts":[record(st,str(p))]}
                                   for i,p in gates.items()},"7":{"status":"in_progress"}})
        for name,p in (("old",old),("current",fresh)):
            receipt=self.save(name+"_release.json",{"status":"draft-cleared","source":src,
                              "pptx_sha256":sha(p),"preview_sha256":sha(prev),"qa_sha256":sha(qa)})
            d=self.save(name+"_delivery.json",{"kind":"delivery","schema":1,"source":src,"release":self.ref(receipt),
                         "pptx":self.ref(p),"preview":self.ref(prev),"destination":"test","message_id":"test"})
            if p==old:
                with self.assertRaisesRegex(ValueError,"第 5、6 步"):
                    act(st,"pass",7,[str(d)],"checked")
            else:
                act(st,"pass",7,[str(d)],"checked")

    def test_compound_labels_do_not_mask_a_large_image(self):
        buf=io.BytesIO()
        Image.new("RGB",(200,120),"blue").save(buf,format="PNG")
        with pymupdf.open() as doc:
            p=doc.new_page(width=1000,height=600)
            p.insert_image(pymupdf.Rect(0,0,800,450),stream=buf.getvalue(),keep_proportion=False)
            self.assertEqual(measure(doc,["result"],{})[0]["max_single_image_pct"],60.0)
            with self.assertRaisesRegex(ValueError,"不能按名称"):
                measure(doc,["result"],{"1":{"compound":{"1":["Fig. fictitious-a","Fig. fictitious-b"]}}})

    def test_a_group_of_separate_real_boxes_still_allowed(self):
        buf=io.BytesIO()
        Image.new("RGB",(200,120),"blue").save(buf,format="PNG")
        with pymupdf.open() as doc:
            p=doc.new_page(width=1000,height=600)
            for x in (0,490):
                p.insert_image(pymupdf.Rect(x,0,x+480,450),stream=buf.getvalue(),keep_proportion=False)
            r=measure(doc,["result"],{})[0]
            self.assertEqual(r["max_single_image_pct"],36)
            self.assertEqual(r["blank_pct"],28)

    def test_reviewed_text_and_actual_native_text_match(self):
        paper=self.root/"paper.pdf"
        with pymupdf.open() as d:
            p=d.new_page()
            p.insert_text((30,30),"The intervention reduced tumor weight.")
            d.save(paper)
        row={"page":1,"kind":"result","on_screen":[
            {"text":"肿瘤重量降低","mode":"translation","pdf_page":1,
             "source_fragment":"intervention reduced tumor weight","review":"pass"}]}
        data={"paper":self.ref(paper),"slides":[row]}
        expected=text_plan(self.root/"evidence.json",data)
        deck=Presentation()
        s=deck.slides.add_slide(deck.slide_layouts[6])
        frame=s.shapes.add_textbox(Inches(1),Inches(2),Inches(4),Inches(1))
        pptx=self.root/"slides.pptx"
        frame.text="肿瘤重量降低"
        deck.save(pptx)
        final_texts(pptx,expected)
        frame.text="无依据的结论"
        deck.save(pptx)
        with self.assertRaisesRegex(ValueError,"上屏文字"):
            final_texts(pptx,expected)
        row["on_screen"][0]["mode"]="label"
        with self.assertRaisesRegex(ValueError,"原图号"):
            text_plan(self.root/"evidence.json",data)

    def test_wrong_stage1_claim_cannot_keep_prior_review(self):
        paper=self.root/"paper.pdf"
        with pymupdf.open() as d:
            p=d.new_page()
            p.insert_text((30,30),"The intervention reduced tumor weight.")
            d.save(paper)
        row={"page":1,"kind":"background","claim":"not reviewed","source_review":{
            "status":"pass","supports":"old approved claim","comparison":"old comparison","pdf_page":1,
            "source_fragment":"intervention reduced tumor weight"}}
        with self.assertRaisesRegex(ValueError,"与原文核对记录不一致"):
            validate_evidence(self.root/"evidence.json",{"paper":self.ref(paper),"slides":[row]})

    def test_actual_nav_consistency_and_chapter(self):
        d=Presentation()
        s1,s2=[d.slides.add_slide(d.slide_layouts[6]) for _ in range(2)]
        for s,n in ((s1,"研究背景和意义"),(s2,"研究结果")):
            title=s.shapes.add_textbox(Inches(1),Inches(.1),Inches(4),Inches(.3))
            title.text=n
        p=self.root/"nav.pptx"
        plan={"slides":[{"kind":"background"},{"kind":"result"}]}
        d.save(p)
        check_navigation(p,plan)
        title.left=Inches(2)
        d.save(p)
        with self.assertRaisesRegex(ValueError,"位置"):
            check_navigation(p,plan)
        title.text="总结和讨论"
        d.save(p)
        with self.assertRaisesRegex(ValueError,"第二标题|章名错误"):
            check_navigation(p,plan)
