"""Stage 3: derive final figure rectangles from a reviewed real-image mockup."""
import argparse
import json
from collections import defaultdict
from pathlib import Path

from stage_contract import bound, need, read, resolve, sha
from check_plan import nonempty, valid_box

def actual_boxes(path, evidence_path, data=None, evidence=None):
    data=read(path) if data is None else data
    evidence=read(evidence_path) if evidence is None else evidence
    if data.get("trial_mode")=="svg":
        return svg_trial_boxes(path,evidence_path,data,evidence)
    return editable_pptx_boxes(path,evidence_path,data,evidence)

def editable_pptx_boxes(path, evidence_path, data=None, evidence=None):
    from pptx import Presentation
    from pptx.enum.shapes import MSO_SHAPE_TYPE
    import pymupdf
    from PIL import Image, ImageChops
    from visual_gate import overlap

    data=read(path) if data is None else data
    evidence=read(evidence_path) if evidence is None else evidence
    need(data.get("evidence_sha256")==sha(evidence_path)
         and data.get("source")==evidence.get("source"), "第 3 步的原图试排未绑定当前第 1 步")
    slides=data["slides"]; intended=evidence["slides"]
    need(len(slides)==len(intended), "实图试排须覆盖所有页")
    root=path.parent
    pptx=bound(root,data.get("trial_pptx"))
    pdf=bound(root,data.get("trial_pdf"))
    deck=Presentation(pptx)
    all_boxes={}
    with pymupdf.open(pdf) as doc:
        need(len(doc)==len(deck.slides)==len(slides),"试排 PPTX、PDF、清单页数不一致")
        for index,(row,src) in enumerate(zip(slides,intended),1):
            need(row["page"]==index and src["page"]==index,"试排页码错位")
            review=row.get("trial_review")
            need(isinstance(review,dict) and review.get("status")=="pass"
                 and all(nonempty(review.get(k)) for k in ("reading_path","spacing","legibility")),
                 f"P{index:02} 缺同版逐页实图核看：读序、主次、可读性")
            screenshot=bound(root,row.get("trial_render"))
            pg=doc[index-1]
            pix=pg.get_pixmap(alpha=False)
            ref=Image.frombytes("RGB",(pix.width,pix.height),pix.samples)
            with Image.open(screenshot) as im:
                need(im.format=="PNG" and min(im.size)>=360 and
                     abs(im.width/im.height-ref.width/ref.height)<.02,
                     f"P{index:02} 需要与试排 PDF 同比例、最短边至少 360 像素的 PNG")
                diff=ImageChops.difference(ref,im.convert("RGB").resize(ref.size))
                avg=sum((i%256)*v for i,v in enumerate(diff.histogram()))/(3*pix.width*pix.height)
                need(avg<=4,f"P{index:02} PNG 与试排 PDF 不一致，不能拿灰框图补验")
            figs=src.get("figures",[])
            need(isinstance(figs,list) and (src.get("kind")!="result" or (figs and nonempty(review.get("figure_read")))),
                 f"P{index:02} 结果页必须在第 1 步列明真实图件，并核读关键数据或标签")
            native=defaultdict(list)
            for pic in deck.slides[index-1].shapes:
                if pic.shape_type!=MSO_SHAPE_TYPE.PICTURE:
                    continue
                import hashlib
                h=hashlib.sha256(pic.image.blob).hexdigest()
                b=[pic.left/deck.slide_width,pic.top/deck.slide_height,
                   pic.width/deck.slide_width,pic.height/deck.slide_height]
                native[h].append(b)
            boxes={}
            for f in figs:
                asset=resolve(evidence_path.parent,f.get("asset"))
                h=sha(asset)
                need(f.get("asset_sha256")==h,f"P{index:02} 原图资产与第 1 步记录不符：{f['panel']}")
                fits=native[h]
                need(len(fits)==1 and f["panel"] not in boxes and valid_box(fits[0]),
                     f"P{index:02} {f['panel']} 没有唯一、真实、完整在画布上的试排原图；灰框不算")
                actual=fits.pop()
                # Confirm the trial PDF shows an image at the same place; an empty
                # slide, the wrong page, or an overlaid whole-page screenshot won't match.
                rect=pg.rect
                pdf_boxes=[]
                for info in pg.get_image_info():
                    x,y,r,b=info["bbox"]
                    pdf_boxes.append([(x-rect.x0)/rect.width,(y-rect.y0)/rect.height,(r-x)/rect.width,(b-y)/rect.height])
                need(any(overlap(actual,other)>=.80 for other in pdf_boxes),
                     f"P{index:02} {f['panel']} 没出现在同版放映画面")
                boxes[f["panel"]]=dict(asset_sha256=h,box=actual)
            if src.get("kind")=="result":
                focal=row.get("focal_panels")
                prim={f["panel"] for f in figs if f.get("priority")=="primary"}
                need(isinstance(focal,list) and focal and all(isinstance(k,str) and k in prim for k in focal)
                     and len(focal)==len(set(focal)), f"P{index:02} 必须先定实际主证据")
                areas={k:b["box"][2]*b["box"][3] for k,b in boxes.items()}
                focal_area=sum(areas[k] for k in focal)
                need(max((area for k,area in areas.items() if k not in focal),default=0)<=focal_area
                     or nonempty(review.get("size_exception")),
                     f"P{index:02} 辅图大过主证据组；先重排，确有合理例外才记录原因")
            all_boxes[index]=boxes
    return all_boxes

def bind_to_plan(plan, plan_file, comp_path, comp, measurements):
    for s,trial in zip(plan["slides"],comp["slides"]):
        n=s["page"]
        if s["kind"]=="result":
            need(s["layout"].get("focal_panels")==trial.get("focal_panels"),
                 f"P{n:02} 计划主证据不等于第 3 步已核看试排")
        actual=measurements[n]
        figs=[f for g in s.get("groups", []) for f in g.get("figures", [])]
        need(len(figs)==len(actual) and set(f["panel"] for f in figs)==set(actual),
             f"P{n:02} 计划图件与试排不一致，回第 3 步")
        for f in figs:
            a=actual[f["panel"]]
            need(valid_box(f.get("box"))
                 and sha(resolve(plan_file.parent,f.get("asset")))==a["asset_sha256"]
                 and max(abs(x-y) for x,y in zip(f["box"],a["box"]))<=.001,
                 f"P{n:02} {f['panel']} 坐标不是从已核看的原图试排取得")



def svg_trial_boxes(path,evidence_path,data,evidence):
    """One editable SVG draft per page; geometry comes from real embedded evidence."""
    from visual_gate import svg_figures
    from PIL import Image
    need(data.get("evidence_sha256")==sha(evidence_path) and data.get("source")==evidence.get("source"),
         "逐页图文稿未绑定第 1 步的原文证据")
    need(len(data["slides"])==len(evidence["slides"]),"逐页图文稿没有覆盖本次汇报")
    all_boxes={}
    for n,(r,e) in enumerate(zip(data["slides"],evidence["slides"]),1):
        need(r["page"]==e["page"]==n, "逐页图文稿页码错位")
        rv=r.get("trial_review") or {}
        need(rv.get("status")=="pass" and all(nonempty(rv.get(k)) for k in
             ("reading_path","spacing","legibility")),f"P{n:02} 缺实际图文核看")
        svg=bound(path.parent,r.get("trial_svg"))
        shot=bound(path.parent,r.get("trial_render"))
        with Image.open(shot) as im:
            need(im.format=="PNG" and min(im.size)>=360,f"P{n:02} 缺可核读的图文渲染 PNG")
        figures=e.get("figures",[])
        boxes={}
        by_hash=defaultdict(list)
        for h,b in svg_figures(svg):
            by_hash[h].append(list(b))
        for f in figures:
            panel=f["panel"]; h=sha(resolve(evidence_path.parent,f.get("asset")))
            values=by_hash[h]
            need(h==f.get("asset_sha256") and len(values)==1 and panel not in boxes and valid_box(values[0]),
                 f"P{n:02} {panel} 缺真实原图或被移出画布；灰框不能过")
            boxes[panel]={"asset_sha256":h,"box":values.pop()}
        if e.get("kind")=="result":
            focal=r.get("focal_panels")
            prim={f["panel"] for f in figures if f.get("priority")=="primary"}
            need(boxes and isinstance(focal,list) and focal and all(k in prim for k in focal)
                 and len(set(focal))==len(focal) and nonempty(rv.get("figure_read")),
                 f"P{n:02} 未核对真实主证据及关键读数")
            areas={k:v["box"][2]*v["box"][3] for k,v in boxes.items()}
            need(max((a for k,a in areas.items() if k not in focal),default=0)<=sum(areas[k] for k in focal)
                 or nonempty(rv.get("size_exception")),f"P{n:02} 辅图压过主证据组，先在同一稿改")
        all_boxes[n]=boxes
    return all_boxes



def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("composition",type=Path)
    p.add_argument("evidence",type=Path)
    a=p.parse_args()
    try:
        print(json.dumps(actual_boxes(a.composition,a.evidence),ensure_ascii=False,indent=2))
    except (OSError,ValueError,KeyError,TypeError,ImportError) as e:
        p.exit(1,f"不放行：{e}\n")
if __name__=="__main__":
    main()

