"""Check evidence geometry against the prepared plan, not a generator's grid."""
from __future__ import annotations

import argparse
import base64
import hashlib
import math
import re
import sys
import xml.etree.ElementTree as ET
from collections import defaultdict
from pathlib import Path
from urllib.parse import unquote

from check_plan import nonempty, valid_box
from stage_contract import bound, need, read, resolve, sha

EDGE_TOL = .025  # 2.5% of page along each axis, not a target for redesign
MIN_IOU = .80
SVG = "{http://www.w3.org/2000/svg}"
XLINK = "{http://www.w3.org/1999/xlink}href"

def expected(plan_path, data=None, geometry_only=False):
    """Normalized *displayed* figure rectangles, linked to their actual source bytes."""
    data = read(plan_path) if data is None else data
    result = {}
    for s in data["slides"]:
        n = s["page"]
        is_result = s["kind"] == "result"
        figs = [f for g in s.get("groups", []) for f in g.get("figures", [])]
        need(not is_result or bool(figs), f"第 {n} 页没有结果图")
        if not figs:
            continue
        labels = [f["panel"] for f in figs]
        need(len(set(labels)) == len(labels), f"第 {n} 页每张图须有唯一面板 ID")
        if is_result and not geometry_only:
            focal = s["layout"].get("focal_panels")
            prim = {f["panel"] for f in figs if f.get("priority") == "primary"}
            need(isinstance(focal, list) and bool(focal) and all(isinstance(x,str) and x in prim for x in focal)
                 and len(set(focal)) == len(focal), f"第 {n} 页标出主视线对应的原始图号 layout.focal_panels")
        pages = []
        for f in figs:
            need(valid_box(f["box"]), f"第 {n} 页 {f['panel']} 缺实际显示区域")
            asset = resolve(plan_path.parent, f.get("asset"))
            pages.append((f["panel"], sha(asset), tuple(f["box"])))
        result[n] = pages
    return result

def required_pilots(data, result):
    pages = data.get("pilot_pages")
    need(isinstance(pages,list) and all(type(n) is int for n in pages),
         "请在计划顶层写 pilot_pages")
    need(set(pages) <= set(result) and len(set(pages)) == len(pages)
         and min(2,len(result)) <= len(pages) <= min(3,len(result)),
         "代表页须为 2–3 张结果页，结果页不足 2 张就全部检查；无结果填 []")
    return pages

def edges(b):
    return b[0],b[1],b[0]+b[2],b[1]+b[3]

def overlap(a,b):
    x,y,r,d=edges(a); X,Y,R,D=edges(b)
    inter=max(0,min(r,R)-max(x,X))*max(0,min(d,D)-max(y,Y))
    return inter/(a[2]*a[3]+b[2]*b[3]-inter) if inter else 0

def compare(page, planned, observed):
    by_hash = defaultdict(list)
    for h, b in observed:
        by_hash[h].append(b)
    problems = []
    matches = []
    for panel,h,box in planned:
        choices = by_hash[h]
        if not choices:
            problems.append(f"P{page:02} {panel}：找不到对应原图，或图件字节已变")
            continue
        idx,b = max(enumerate(choices), key=lambda t: overlap(box,t[1]))
        choices.pop(idx)
        error=max(abs(x-y) for x,y in zip(edges(box),edges(b)))
        iou=overlap(box,b)
        if error>EDGE_TOL or iou<MIN_IOU:
            problems.append(f"P{page:02} {panel}：实图位置或大小偏离计划（计划 {list(box)}；实际 {[round(v,3) for v in b]}；IoU {iou:.2f}）")
        matches.append({"page":page,"panel":panel,"plan":list(box),"observed":list(b),"iou":round(iou,4)})
    for h in {row[1] for row in planned}:
        if by_hash[h]:
            problems.append(f"P{page:02}：同一证据图额外出现在未登记位置")
    return problems,matches

def svg_figures(file):
    root = ET.parse(file).getroot()
    box = [float(v) for v in re.split(r"[\s,]+",root.get("viewBox","").strip()) if v]
    need(len(box)==4 and all(map(math.isfinite,box)) and min(box[2:])>0, f"{file.name} 缺有效画布 viewBox")
    for parent in root.iter():
        if parent is not root and any(parent.get(k) for k in ("transform","clip-path","mask")):
            need(not any(child.tag==SVG+"image" for child in parent.iter()),
                 f"{file.name} 图件须在可直接核验的坐标系，不用分组变换或裁剪遮罩")
    rows=[]
    for image in root.iter(SVG+"image"):
        ref=image.get("href") or image.get(XLINK)
        need(nonempty(ref), f"{file.name} 含无来源的图")
        if ref.startswith("data:"):
            header, raw=ref.split(",",1)
            need(header.endswith(";base64"), f"{file.name} 内联图应采用 base64")
            h=hashlib.sha256(base64.b64decode(raw,validate=True)).hexdigest()
        else:
            need(not re.match(r"^(https?|file):",ref,re.I), f"{file.name} 只允许本地证据图路径")
            h=sha(resolve(file.parent,unquote(ref)))
        v=[float(image.get(k,"0")) for k in ("x","y","width","height")]
        need(all(map(math.isfinite,v)) and min(v[2:])>0, f"{file.name} 图件尺寸无效")
        rows.append((h,((v[0]-box[0])/box[2],(v[1]-box[1])/box[3],v[2]/box[2],v[3]/box[3])))
    return rows

def svg_check(plan_path, folder, result):
    data=read(plan_path)
    files=sorted(folder.glob("*.svg"))
    need(len(files)==len(data["slides"]), "源 SVG 数与逐页计划不符；必须按可排序的页码命名")
    return audit(result,{n:svg_figures(files[n-1]) for n in result})

def pptx_check(pptx, result, page_map, count):
    from pptx import Presentation
    from pptx.enum.shapes import MSO_SHAPE_TYPE
    deck=Presentation(pptx)
    need(len(deck.slides)==count,"PPTX 页数与本次核查范围不符")
    real={}
    for n, slide_no in page_map.items():
        rows=[]
        for s in deck.slides[slide_no-1].shapes:
            if s.shape_type==MSO_SHAPE_TYPE.GROUP:
                need(not any(z.shape_type==MSO_SHAPE_TYPE.PICTURE for z in s.shapes),
                     f"P{n:02} 证据图不要与其他对象编组；保持原图为顶层可审核对象")
            if s.shape_type==MSO_SHAPE_TYPE.PICTURE:
                need(abs(s.rotation)%360<.01 and all(abs(getattr(s,"crop_"+side))<.002 for side in ("left","right","top","bottom")),
                     f"P{n:02} 图片需在原始裁图文件内定好边界，不得在 PPTX 内再裁切或旋转")
                rows.append((hashlib.sha256(s.image.blob).hexdigest(),
                    (s.left/deck.slide_width,s.top/deck.slide_height,s.width/deck.slide_width,s.height/deck.slide_height)))
        real[n]=rows
    return audit({n:result[n] for n in page_map},real)

def audit(result, real):
    errors=[]; matches=[]
    for n, planned in result.items():
        e,m=compare(n,planned,real[n]); errors+=e; matches+=m
    need(not errors,"\n".join(errors))
    return matches

def pilot(plan, path, result=None, current_svg=None):
    data=read(plan)
    result = expected(plan,data) if result is None else result
    result_pages={s["page"] for s in data["slides"] if s["kind"]=="result"}
    required=required_pilots(data,{n: rows for n, rows in result.items() if n in result_pages})
    review=read(path)
    need(review.get("kind")=="visual-pilot" and review.get("plan_sha256")==sha(plan),
         "代表页确认不是当前计划；按当前证据重做小样")
    rows=review.get("pages")
    need(isinstance(rows,list) and len(rows)==len(required)
         and all(isinstance(r,dict) and type(r.get("page")) is int for r in rows)
         and sorted(r["page"] for r in rows)==sorted(required), "缺代表页实图检查")
    if not rows:
        return
    base=path.parent
    sample=bound(base,review.get("pptx"))
    import pymupdf
    from PIL import Image, ImageChops
    sample_pdf=bound(base, review.get("pdf"))
    with pymupdf.open(sample_pdf) as doc:
        need(len(doc)==len(rows), "代表页 PDF 和样稿不一致")
        for i,row in enumerate(rows,1):
            ordinal=row.get("sample_page")
            need(type(ordinal) is int and ordinal==i, "样稿页码从 1 连续，顺序与 pages 一致")
            png=bound(base,row.get("render"))
            with Image.open(png) as check:
                need(check.format=="PNG" and min(check.size)>=360, "代表页要实际放映 PNG，最短边至少 360 px")
                pix=doc[i-1].get_pixmap(matrix=pymupdf.Matrix(1,1),alpha=False)
                target=Image.frombytes("RGB",[pix.width,pix.height],pix.samples)
                other=check.convert("RGB").resize(target.size)
                diff=ImageChops.difference(target,other)
                hist=diff.histogram()
                avg=sum((j%256)*v for j,v in enumerate(hist))/(3*pix.width*pix.height)
                need(avg<=4, f"P{row['page']:02} 样张不是该代表页 PDF 的放映图")
            need(row.get("status")=="pass" and all(nonempty(row.get(k)) for k in
                 ("main_evidence","reading_path","legibility","svg_adaptation")),
                 f"P{row['page']:02} 实图复核未通过或缺具体观察")
            svg=bound(base,row.get("svg"))
            n=row["page"]
            audit({n:result[n]},{n:svg_figures(svg)})
            if current_svg is not None:
                files=sorted(current_svg.glob("*.svg"))
                need(len(files)==len(data["slides"]) and sha(files[n-1])==sha(svg),
                     f"P{n:02} 批量稿改了已审样页，须重验小样（或使用原样 SVG）")
    pptx_check(sample,result,{r["page"]:r["sample_page"] for r in rows},len(rows))

def main():
    app=argparse.ArgumentParser(description=__doc__)
    app.add_argument("plan",type=Path)
    app.add_argument("artifact",type=Path)
    app.add_argument("--mode",choices=("svg","pptx","pilot"),required=True)
    a=app.parse_args()
    try:
        data=read(a.plan); r=expected(a.plan,data)
        if a.mode=="svg": svg_check(a.plan,a.artifact,r)
        elif a.mode=="pptx": pptx_check(a.artifact,r,{n:n for n in r},len(data["slides"]))
        else: pilot(a.plan,a.artifact,r)
        print("通过：计划与实际证据图位置/尺寸一致（不代替人工审美）")
    except (OSError,ValueError,KeyError,TypeError,ImportError,ET.ParseError) as e:
        app.exit(1,f"不放行：{e}\n")
if __name__=="__main__":
    main()

