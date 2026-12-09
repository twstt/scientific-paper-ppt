import unittest
from layout_route import validate_visual_route, match_final_route

class DesignRoute(unittest.TestCase):
    def setUp(self):
        self.story=["先排除比较差异","再看主证据"]
        self.e={"slides":[{"page":1,"kind":"result","reading_order":self.story}]}
        self.r={"visual_sequence":["main","ctrl"],"narrative_panels":["ctrl","main"],
                "focus_reason":"主图区第一落点，独立对照在右",
                "route_bridge":"先指出右边是独立对照，再带回左边读主结果"}
        self.c={"slides":[{"nature":{"reading_order":self.story},"trial_review":self.r}]}
        self.boxes={1:{"main":{},"ctrl":{}}}
    def test_bridge_can_preserve_two_valid_orders(self):
        validate_visual_route(self.e,self.c,self.boxes)
        self.r.pop("route_bridge")
        with self.assertRaisesRegex(ValueError,"顺序不同"):
            validate_visual_route(self.e,self.c,self.boxes)
    def test_unrelated_reading_order_is_rejected(self):
        self.c["slides"][0]["nature"]["reading_order"]=["另起顺序","不讲对照"]
        with self.assertRaisesRegex(ValueError,"与证据表不符"):
            validate_visual_route(self.e,self.c,self.boxes)
    def test_nonexistent_panel_and_final_reorder_are_rejected(self):
        self.r["visual_sequence"]=["main","invented"]
        with self.assertRaisesRegex(ValueError,"实际原图"):
            validate_visual_route(self.e,self.c,self.boxes)
        self.r["visual_sequence"]=["main","ctrl"]
        with self.assertRaisesRegex(ValueError,"导出后"):
            match_final_route(self.e,self.c,{"slides":[{"visual_sequence":["ctrl","main"]}]})
