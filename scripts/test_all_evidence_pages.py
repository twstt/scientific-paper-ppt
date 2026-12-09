
from pathlib import Path
import unittest
from tempfile import TemporaryDirectory
from draft_first import bind_to_plan
from stage_contract import sha
from visual_gate import compare, expected

class AllEvidencePagesTests(unittest.TestCase):
    def test_identity_and_position_not_limited_to_results(self):
        with TemporaryDirectory() as tmp:
            p=Path(tmp)/"plan.json"
            asset=p.parent/"panel.png"
            asset.write_bytes(b"test original image")
            for kind in ("background","methods","discussion","backup","cover"):
                with self.subTest(kind=kind):
                    figure={"panel":"Fig. A","asset":"panel.png","box":[.1,.2,.6,.4]}
                    slide={"page":1,"kind":kind,"groups":[{"figures":[figure]}]}
                    plan={"slides":[slide]}
                    c={"slides":[{"page":1}]}
                    geom={1:{"Fig. A":{"asset_sha256":sha(asset),"box":list(figure["box"])}}}
                    bind_to_plan(plan,p,p,c,geom)
                    exp=expected(p,plan)
                    self.assertEqual(list(exp),[1])
                    errors,_=compare(1,exp[1],[(sha(asset),(.23,.2,.6,.4))])
                    self.assertIn("偏离计划",errors[0])
                    figure["box"][0]=.3
                    with self.assertRaisesRegex(ValueError,"坐标"):
                        bind_to_plan(plan,p,p,c,geom)
                    slide["groups"]=[]
                    with self.assertRaisesRegex(ValueError,"计划图件"):
                        bind_to_plan(plan,p,p,c,geom)
    def test_text_only_page_does_not_need_picture(self):
        p=Path("plan.json")
        data={"slides":[{"page":1,"kind":"methods","groups":[]}]}
        self.assertEqual(expected(p,data),{})
        bind_to_plan(data,p,p,{"slides":[{"page":1}]},{1:{}})

