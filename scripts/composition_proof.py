
"""Validate physical page relationships from the reviewed trial, not checklist prose."""
import math
from pathlib import Path
from xml.etree import ElementTree as ET
from on_screen import clean
from stage_contract import need, resolve

VERSION = 1
BODY_EXCLUDED = {"cover", "toc"}
BACKGROUND = ("gap", "prior", "question")

# The review uses actual text elements; the bounding box is in page fractions,
# so SVG and native-PDF trial routes use the same checks.
GEOMETRY = """(ids) => {
 const root = document.querySelector('svg');
 const canvas = root.getBoundingClientRect();
 function box(el) {
   for(let p=el;p;p=p.parentElement){
      const s=getComputedStyle(p);
      if(s.display==='none'||s.visibility==='hidden'||Number(s.opacity)===0) return null;
   }
   const r=el.getBoundingClientRect();
   if(!r.width||!r.height)return null;
   return [(r.left-canvas.left)/canvas.width,(r.top-canvas.top)/canvas.height,
           r.width/canvas.width,r.height/canvas.height];
 }
 return {
   texts: [...root.querySelectorAll('text')].map(e=>[e.textContent,box(e)]).filter(e=>e[1]),
   regions: Object.fromEntries(ids.map(id=>{
     const hits=[...root.querySelectorAll('[id]')].filter(e=>e.id===id);
     return [id,hits.length===1?box(hits[0]):null];
   }))
 };
}"""

def browser_geometry(page, ids=()):
    return page.evaluate(GEOMETRY, list(ids))

def union(boxes):
    x=min(b[0] for b in boxes); y=min(b[1] for b in boxes)
    return (x,y,max(b[0]+b[2] for b in boxes)-x,max(b[1]+b[3] for b in boxes)-y)

def center(b):
    return (b[0]+b[2]/2,b[1]+b[3]/2)

def visible(b):
    return b and len(b)==4 and all(math.isfinite(x) for x in b) and b[2]>0 and b[3]>0 and min(b[0],b[1])>=-.01 and b[0]+b[2]<=1.01 and b[1]+b[3]<=1.01

def distance(a,b):
    return math.hypot(max(a[0]-b[0]-b[2],b[0]-a[0]-a[2],0),
                      max(a[1]-b[1]-b[3],b[1]-a[1]-a[3],0))

def covered_fraction(a,b):
    w=max(0,min(a[0]+a[2],b[0]+b[2])-max(a[0],b[0]))
    h=max(0,min(a[1]+a[3],b[1]+b[3])-max(a[1],b[1]))
    return w*h/(a[2]*a[3])

def has_relation(a,b,relationship):
    x,y=center(a); u,v=center(b)
    if relationship=="left_of":
        return u-x>=.055 and a[0]+a[2]<=b[0]+.025
    if relationship=="above":
        return v-y>=.055 and a[1]+a[3]<=b[1]+.025
    return False

def text_box(source,texts,i,prefix):
    notes=source.get("on_screen",[])
    need(type(i) is int and 1<=i<=len(notes) and notes[i-1].get("mode") in
         {"quote","translation","paraphrase"},f"{prefix} 锚点必须绑定有原文出处的上屏文字行")
    label=clean(notes[i-1]["text"])
    matches=[b for text,b in texts if clean(text)==label and visible(b)]
    need(len(matches)==1,f"{prefix} 上屏锚点未唯一、清晰地出现在试排内：{notes[i-1]['text']}")
    return matches[0]

def sets_for_groups(source,review,texts,figs,prefix):
    groups=review.get("figure_text_pairs")
    need(isinstance(groups,list) and groups,f"{prefix} 缺真实图文组")
    output=[]
    for g in groups:
        ids=g["panels"]
        need(ids and all(p in figs for p in ids),f"{prefix} 图组没有实际原图")
        output.append((g,union([figs[p]["box"] for p in ids])))
    seen=set()
    for g,own in output:
        contract=g.get("screen_comparison")
        role=g.get("visual_role")
        need(role in {"comparison","observation","support"},f"{prefix} {g['id']} 须标记比较组、观察组或补证组")
        if role=="support":
            continue
        need(isinstance(contract,dict),f"{prefix} {g['id']} 缺实际上屏的对照结论")
        rows=contract.get("rows")
        need(isinstance(rows,list) and rows and all(type(i) is int and i in g["text_rows"] for i in rows)
             and not (set(rows)&seen),f"{prefix} {g['id']} 关键配文需独立绑定本图组，不能跨组共用")
        seen.update(rows)
        actual=union([text_box(source,texts,i,prefix) for i in rows])
        strings=clean(" ".join(source["on_screen"][i-1]["text"] for i in rows))
        keys=("test","control","finding") if role=="comparison" else ("observed","finding")
        values=[clean(contract.get(k,"")) if isinstance(contract.get(k),str) else "" for k in keys]
        need(all(values) and len(set(values))==len(keys) and all(v in strings for v in values),
             f"{prefix} {g['id']} 实际配文须写清比较双方和差异，或观察对象和发现，不只写测量项目")
        if role=="observation":
            need(isinstance(contract.get("why_no_comparator"),str) and contract["why_no_comparator"].strip(),
                 f"{prefix} {g['id']} 无对照的观察图须注明原文为何没有比较；不能用来跳过现有对照")
        need(all(covered_fraction(actual,p["box"])<.25 for p in figs.values()),
             f"{prefix} {g['id']} 图组关键配文覆盖了原始面板")
        gap=distance(actual,own)
        need(gap<=.12 and all(gap<=distance(actual,other)+.015 for h,other in output if h is not g),
             f"{prefix} {g['id']} 关键配文远离本组或更靠近别组")
    need(seen,f"{prefix} 结果页至少有一组原图旁写出实际比较或定性发现")

def validate_page(source,row,basis,texts,figs,regions=None):
    n=source["page"]; prefix=f"P{n:02}"
    if source.get("kind") in BODY_EXCLUDED:
        return
    review=row["trial_review"]
    if basis.get("mode")!="custom":
        links=review.get("basis_links")
        need(isinstance(links,list) and links,f"{prefix} 缺已返工 SVG 与当前正文的真实对应")
        def target(a):
            need(isinstance(a,dict) and len(a)==1,f"{prefix} SVG 的落点须为实际图或正文文字")
            if "text_row" in a: return text_box(source,texts,a["text_row"],prefix)
            p=a.get("panel")
            need(isinstance(p,str) and p in figs,f"{prefix} SVG 对应的原图不在本页")
            return figs[p]["box"]
        for l in links:
            need(isinstance(l,dict) and isinstance(l.get("source_ids"),list) and len(l["source_ids"])==2
                 and all(isinstance(i,str) and i for i in l["source_ids"])
                 and isinstance(l.get("targets"),list) and len(l["targets"])==2,
                 f"{prefix} 每条 SVG 结构对应须有两个源区域和两个实际落点")
            rs=[(regions or {}).get(i) for i in l["source_ids"]]
            a,b=map(target,l["targets"]); rel=l.get("relation")
            need(all(visible(x) for x in rs) and has_relation(*rs,rel),
                 f"{prefix} 源 SVG 两区域不存在或本来就没有该相对关系")
            need(has_relation(a,b,rel),f"{prefix} 试排没有落实所选 SVG 的区域关系：{rel}")
    if source.get("kind")=="result":
        sets_for_groups(source,review,texts,figs,prefix)
    if source.get("kind")=="background":
        flow=review.get("background_flow")
        need(isinstance(flow,dict) and bool(flow) and set(flow)<=set(BACKGROUND),
             f"{prefix} 缺背景的缺口、已有依据、研究问题对应")
        used=set(); route=[]
        for role in BACKGROUND:
            if role not in flow:continue
            rows=flow[role]
            need(isinstance(rows,list) and rows and all(type(i) is int for i in rows)
                 and not used.intersection(rows),f"{prefix} 背景三环节不能用同一句占位")
            used.update(rows)
            route.append(union([text_box(source,texts,i,prefix) for i in rows]))
        for a,b in zip(route,route[1:]):
            need(has_relation(a,b,"above") or has_relation(a,b,"left_of"),
                 f"{prefix} 试排未按缺口、已有依据、研究问题组织阅读顺序")

def validate_background_section(evidence,composition):
    if not any(s.get("kind")=="background" for s in evidence["slides"]):
        return
    found=set(); last=-1
    for s,c in zip(evidence["slides"],composition["slides"]):
        if s.get("kind")!="background":continue
        flow=c.get("trial_review",{}).get("background_flow",{})
        for i,role in enumerate(BACKGROUND):
            if role not in flow:continue
            need(i>=last,f"P{s['page']:02} 背景逐页顺序必须先缺口、再依据、后研究问题")
            found.add(role);last=i
    need(found==set(BACKGROUND),"背景试排缺少缺口、已有原文依据或研究问题；不放行")

def pdf_geometry(page):
    """Read the same-version rendered PDF, including wrapped editable text."""
    rect=page.rect; result=[]
    for block in page.get_text("dict",flags=0).get("blocks",[]):
        lines=[]
        for line in block.get("lines",[]):
            value="".join(s["text"] for s in line["spans"])
            x,y,r,b=line["bbox"]
            lines.append((value,((x-rect.x0)/rect.width,(y-rect.y0)/rect.height,
                                 (r-x)/rect.width,(b-y)/rect.height)))
        result.extend(lines)
        for start in range(len(lines)):
            for end in range(start+2,min(len(lines),start+5)+1):
                chunk=lines[start:end]
                result.append((" ".join(t for t,_ in chunk),union([b for _,b in chunk])))
    return result

def source_geometry(page,reference_path,basis,review):
    if basis.get("mode")=="custom":return {}
    ids=set()
    for link in review.get("basis_links") or []:
        if isinstance(link,dict) and isinstance(link.get("source_ids"),list):
            ids.update(i for i in link["source_ids"] if isinstance(i,str))
    if not ids:return {}
    root=ET.parse(resolve(reference_path.parent,basis["svg"])).getroot()
    # Read local SVG regions without running embedded code, loading images, or visiting links.
    for el in root.iter():
        for child in list(el):
            if child.tag.rsplit("}",1)[-1] in {"script","foreignObject","style"}:
                el.remove(child)
        for key in list(el.attrib):
            if key.startswith("on") or (key.rsplit("}",1)[-1]=="href" and not el.attrib[key].startswith("#")):
                del el.attrib[key]
    ET.register_namespace("","http://www.w3.org/2000/svg")
    page.set_content("<html><body style='margin:0'>"+ET.tostring(root,encoding="unicode")+"</body></html>",
                     wait_until="load",timeout=15000)
    return browser_geometry(page,ids)["regions"]
