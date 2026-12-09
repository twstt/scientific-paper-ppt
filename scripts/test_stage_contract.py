import json
import tempfile
import unittest
from pathlib import Path
from zipfile import ZipFile

from stage_contract import sha, check_manifest, revision, svg_inventory
from workflow_steps import act, require_open
from workflow_gate import validate_delivery, verify_final
from check_plan import check


class StageContractTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.root = Path(self.temp.name)
        self.state = self.root / "workflow_steps.json"
        self.fig = self.root / "slide.png"
        self.fig.write_bytes(bytes.fromhex("89504e470d0a1a0a") + b"render fixture")
        self.pptx = self.ppt("current.pptx")

    def ppt(self, name, text=b"baseline", media=b"original figure"):
        path = self.root / name
        with ZipFile(path, "w") as z:
            z.writestr("ppt/presentation.xml",
                       '<p:presentation xmlns:p="http://schemas.openxmlformats.org/presentationml/2006/main"><p:sldIdLst><p:sldId/></p:sldIdLst></p:presentation>')
            z.writestr("ppt/slides/slide1.xml", text)
            z.writestr("ppt/media/image1.png", media)
        return path

    def save(self, name, data):
        path = self.root / name
        path.write_text(json.dumps(data, ensure_ascii=False), encoding="utf-8")
        return path

    def bind(self, path):
        return {"file":str(path),"sha256":sha(path)}

    def test_reject_generic_first_artifact_and_jump(self):
        placeholder = self.save("bogus.json", {"schema":1,"kind":"drawing","source":"paper"})
        act(self.state,"start",1)
        with self.assertRaisesRegex(ValueError, "产物类型"):
            act(self.state,"pass",1,[str(placeholder)],"fixture")
        with self.assertRaisesRegex(ValueError, "第 1 步"):
            require_open(self.state, 5)

    def test_pass_then_hold_blocks_next(self):
        paper = self.root / "source.pdf"
        import pymupdf
        with pymupdf.open() as doc:
            doc.new_page()
            doc.save(paper)
        stage = self.save("evidence.json", {"schema":1,"kind":"evidence","source":"paper",
             "paper":self.bind(paper),"mode":"new","slides":[{"page":1,"kind":"cover","claim":"claim",
             "source":"Fig. 1","reading_order":["Fig. 1","control"]}]})
        act(self.state,"start",1)
        act(self.state,"pass",1,[str(stage)],"fixture")
        act(self.state,"start",2)
        require_open(self.state,2)
        act(self.state,"hold",1,review="upstream changed")
        with self.assertRaisesRegex(ValueError, "第 1 步"):
            require_open(self.state,2)

    def test_catalog_current_and_legacy(self):
        body = self.root/"正文"
        legacy = self.root/"a001-02"
        for d in (body,legacy):
            d.mkdir()
        v = body/"010_a001-01_elements.svg"
        l = legacy/"elements.svg"
        for f in (v,l):
            f.write_text("<svg/>", encoding="utf-8")
        self.assertEqual(svg_inventory(self.root), {v.resolve(),l.resolve()})

    def test_custom_reason_required(self):
        example = Path(__file__).parents[1]/"references/plan-example.json"
        plan = json.loads(example.read_text(encoding="utf-8"))
        basis = {"mode":"custom","reason":"no suitable layout","structure":"evidence then control","candidates":["sample a"]}
        plan["slides"][0]["basis"] = basis
        self.assertFalse(check(plan))
        basis["candidates"] = []
        self.assertTrue(check(plan))

    def qa(self, **updates):
        page = {"page":1,"render":self.fig.name,"render_sha256":sha(self.fig),
                "status":"pass","review":"fixtures only","blank_pct":40,
                "max_single_image_pct":49,"navigation":"一致","reading_order_review":"主到辅"}
        page.update(updates)
        return self.save("qa.json", {"pptx_sha256":sha(self.pptx),"slides":[page]})

    def test_pass_body_qa_then_reject_modified_render(self):
        q = self.qa()
        validate_delivery(self.pptx,q,["result"])
        self.fig.write_bytes(self.fig.read_bytes()+b"stale")
        with self.assertRaisesRegex(ValueError,"渲染图已变更"):
            validate_delivery(self.pptx,q,["result"])

    def test_half_page_not_allowed(self):
        for value in (None, 50, 63):
            with self.subTest(value=value), self.assertRaisesRegex(ValueError,"最大单图"):
                validate_delivery(self.pptx,self.qa(max_single_image_pct=value),["result"])

    def test_revision_protects_images(self):
        altered = self.ppt("altered.pptx", media=b"replacement")
        intake={"mode":"revision","baseline":self.bind(self.pptx),"changed_pages":[1],"preserve_media":True}
        with self.assertRaisesRegex(ValueError, "原图件不能变"):
            revision(self.root/"stage1.json",intake,{"method":"native-revision","revision_scope":[1],
                       "revision_baseline_sha256":sha(self.pptx)},altered)

    def test_final_needs_same_version_user_approval(self):
        report=self.save("final.json",{"source":"paper","approved":True,"approval_ref":"fixture",
                                       "pptx_sha256":"old"})
        with self.assertRaisesRegex(ValueError,"当前|该版本"):
            verify_final(report,self.pptx,"paper")

    def test_blocking_svg_report_rejected(self):
        report=self.save("x.json",{"schema":"ppt-master.svg-quality-report.v1","stage":"final",
                                  "categories":{"blocking":{"count":1}}})
        run=self.save("draw.json",{"schema":1,"kind":"drawing","source":"paper","method":"ppt-master-native",
          "pptx":self.bind(self.pptx),"prepare":self.bind(report),"build_log":self.bind(report),
          "svg_report":self.bind(report)})
        with self.assertRaisesRegex(ValueError,"SVG 预检"):
            check_manifest(5,run)


if __name__ == "__main__":
    unittest.main()

