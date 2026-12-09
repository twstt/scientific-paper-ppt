"""Measure effective graphic/text occupancy of the exported presentation PDF."""
import argparse
import json
from pathlib import Path
from stage_contract import need, read, sha

def clipped(box, bounds):
    x0,y0,x1,y1 = box
    x0,y0,x1,y1 = max(x0,bounds[0]),max(y0,bounds[1]),min(x1,bounds[2]),min(y1,bounds[3])
    return (x0,y0,x1,y1) if x0 < x1 and y0 < y1 else None

def union(boxes):
    xs = sorted({x for b in boxes for x in (b[0],b[2])})
    area = 0.0
    for x0,x1 in zip(xs,xs[1:]):
        low = high = length = 0.0
        for y0,y1 in sorted((b[1],b[3]) for b in boxes if b[0] < x1 and b[2] > x0):
            if y0 > high:
                length += high-low
                low,high = y0,y1
            else:
                high = max(high,y1)
        area += (x1-x0)*(length+high-low)
    return area

def measure(doc, page_kinds, markings, evidence=None):
    result = []
    need(len(doc)==len(page_kinds), "渲染 PDF 与计划页数不符")
    for i,page in enumerate(doc,1):
        row = {"page":i}
        image_boxes = {idx:clipped(item["bbox"],page.rect)
                       for idx,item in enumerate(page.get_image_info(),1)}
        image_boxes = {idx:box for idx,box in image_boxes.items() if box}
        row["image_boxes"] = image_boxes
        if page_kinds[i-1] not in ("cover","toc"):
            mark = markings.get(str(i),{})
            omit = mark.get("exclude",{})
            multi = mark.get("compound",{})
            from visual_gate import overlap
            for k,v in omit.items():
                need(k.isdecimal() and int(k) in image_boxes and isinstance(v,str) and v.strip(),
                     f"第 {i} 页排除装饰项须指出 PDF 图编号及理由")
                x,y,r,b = image_boxes[int(k)]
                box = (x/page.rect.width,y/page.rect.height,(r-x)/page.rect.width,(b-y)/page.rect.height)
                need(not any(overlap(box,item[2])>=.65 for item in (evidence or {}).get(i,[])),
                     f"第 {i} 页原文证据不能标为装饰")
            need(not multi, f"第 {i} 页组合图须将真实面板分别置入同组，不能按名称免除单个图片框测量")
            image_bounds = [b for k,b in image_boxes.items() if str(k) not in omit]
            single_bounds = list(image_boxes.values())
            lines = []
            for block in page.get_text("dict", flags=3)["blocks"]:
                for line in block.get("lines", []):
                    spans = [s["bbox"] for s in line.get("spans",[]) if s.get("text","").strip()]
                    if spans:
                        b = clipped((min(r[0] for r in spans),min(r[1] for r in spans),
                                     max(r[2] for r in spans),max(r[3] for r in spans)), page.rect)
                        if b:
                            lines.append(b)
            total = page.rect.width*page.rect.height
            need(all((image_boxes[int(k)][2]-image_boxes[int(k)][0])
                     *(image_boxes[int(k)][3]-image_boxes[int(k)][1]) / total < .10 for k in omit),
                 f"第 {i} 页占幅达到 10% 的图不能通过装饰标记豁免；清除底图或按实际内容测量")
            row["blank_pct"] = round(100*(1-union(image_bounds+lines)/total),3)
            row["max_single_image_pct"] = round(100*max(
                 ((b[2]-b[0])*(b[3]-b[1]) for b in single_bounds), default=0)/total,3)
        result.append(row)
    return result

def main():
    p = argparse.ArgumentParser(description=__doc__)
    for arg in ("plan","pptx","pdf","markings","out"):
        p.add_argument(arg,type=Path)
    a=p.parse_args()
    try:
        import fitz
        data = read(a.plan)
        marks = read(a.markings)
        from visual_gate import expected
        with fitz.open(a.pdf) as doc:
            rows = measure(doc, [s["kind"] for s in data["slides"]], marks,expected(a.plan,data))
        bind = lambda path: {"file":str(path.resolve()),"sha256":sha(path)}
        result={"kind":"render-measurement","pptx_sha256":sha(a.pptx), "plan_sha256":sha(a.plan),
                "pdf":bind(a.pdf),"markings":bind(a.markings),"slides":rows}
        with a.out.open("x",encoding="utf-8") as out:
            json.dump(result,out,ensure_ascii=False,indent=2)
    except (ImportError, ValueError, TypeError, OSError, KeyError) as err:
        p.exit(1, f"停止：{err}\n")

if __name__=="__main__":
    main()

