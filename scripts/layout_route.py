"""Keep the scientific narrative separate from the actual route across the page."""
from stage_contract import need
from check_plan import nonempty

def validate_visual_route(evidence, composition, boxes):
    """Validate references, not how an audience will actually look at the page."""
    for src,row in zip(evidence["slides"],composition["slides"]):
        n=src["page"]
        if src["kind"]!="result":
            continue
        natural=row["nature"].get("reading_order")
        need(natural==src["reading_order"],
             f"P{n:02} Nature 研究讲述顺序与证据表不符，先回原文确认")
        review=row["trial_review"]
        visual=review.get("visual_sequence")
        talk=review.get("narrative_panels")
        panel_ids=set(boxes[n])
        for seq,label in ((visual,"画面看图顺序"),(talk,"研究讲述对应面板")):
            need(isinstance(seq,list) and all(nonempty(x) for x in seq) and
                 len(seq)==len(panel_ids) and set(seq)==panel_ids,
                 f"P{n:02} {label}必须逐个对应本页实际原图，不得漏图、换图或重复")
        need(visual==talk or nonempty(review.get("route_bridge")),
             f"P{n:02} 画面看图顺序和讲述顺序不同，须说明如何带观众换组；说不清就回排")
        need(nonempty(review.get("focus_reason")),
             f"P{n:02} 缺第一落点的实际构图理由（关系、位置、大小或对齐）")

def match_final_route(plan, comp, qa):
    for s,c,q in zip(plan["slides"],comp["slides"],qa["slides"]):
        if s["kind"]=="result":
            need(q.get("visual_sequence")==c["trial_review"]["visual_sequence"],
                 f"P{s['page']:02} 导出后看图顺序与已审真图稿不符，先回第 3 步复核")
