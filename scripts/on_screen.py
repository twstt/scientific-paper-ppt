"""Bind reviewed slide wording to the paper and the editable final slides."""
from collections import Counter
from pathlib import Path
from re import fullmatch
from xml.etree import ElementTree as ET
from copy import deepcopy
from stage_contract import bound, need, read
from evidence_gate import norm
from check_plan import CHAPTER_FOR, CHAPTERS, nonempty

def clean(t):
    return "".join(t.replace("\u00ad","").split())

def counters(s, n, total):
    aliases = {clean(CHAPTER_FOR.get(s.get("kind"), ""))}
    if s.get("kind") == "backup":
        aliases.add("总结和讨论")
    aliases.discard("")
    return aliases | {str(n), str(n).zfill(2),f"{n}/{total}",f"{n:02}/{total:02}"}

def text_plan(path, ev):
    import pymupdf
    source = bound(path.parent, ev["paper"])
    rows = {}
    total = len(ev["slides"])
    with pymupdf.open(source) as d:
        pdf = [norm(p.get_text()) for p in d]
        for s in ev["slides"]:
            i=s["page"]
            k=s["kind"]
            if k in ("cover","toc"):
                continue
            notes=s.get("on_screen")
            need(isinstance(notes,list) and bool(notes),f"P{i:02} 须逐条登记实际上屏文字和出处")
            contents = []
            fig_labels={clean(f["panel"]) for f in s.get("figures",[])}
            for rec in notes:
                need(isinstance(rec,dict) and nonempty(rec.get("text")),f"P{i:02} 缺确切上屏文字")
                t=clean(rec["text"])
                mode=rec.get("mode")
                if mode=="label":
                    need(t in fig_labels or t in counters(s,i,total),
                         f"P{i:02} 不属于导航、页码或登记的原图号；实质文字须有出处")
                else:
                    p,frag=rec.get("pdf_page"),rec.get("source_fragment")
                    need(mode in {"quote","translation","paraphrase"} and
                         rec.get("review")=="pass" and type(p) is int and 1<=p<=len(pdf)
                         and isinstance(frag,str) and len(norm(frag))>=12 and norm(frag) in pdf[p-1],
                         f"P{i:02} 上屏文字缺可查原文或未完成语义复核：{rec['text']}")
                    if mode=="quote":
                        need(clean(rec["text"]) in clean(d[p-1].get_text()),
                             f"P{i:02} 直接引文与 PDF 原字不符")
                contents.append(t)
            rows[i]=Counter(contents)
    return rows

def draft_texts(comp_path, comp, expected):
    if comp.get("trial_mode")!="svg":
        return final_texts(bound(comp_path.parent,comp["trial_pptx"]),expected)
    for i, want in expected.items():
        refs=comp["slides"][i-1]
        svg=bound(comp_path.parent,refs["trial_svg"])
        root=ET.parse(svg).getroot()
        counts=Counter(clean("".join(e.itertext())) for e in root.iter("{http://www.w3.org/2000/svg}text"))
        counts.pop("",None)
        need(counts == want,f"P{i:02} SVG 上屏文字与已核原文清单不符；逐条复查")

def visible(shape):
    from pptx.enum.shapes import MSO_SHAPE_TYPE
    if shape.shape_type==MSO_SHAPE_TYPE.GROUP:
        for nested in shape.shapes:
            yield from visible(nested)
    elif shape.has_table:
        for row in shape.table.rows:
            for cell in row.cells:
                if not cell.is_spanned and clean(cell.text):
                    yield clean(cell.text)
    elif shape.has_text_frame and clean(shape.text):
        yield clean(shape.text)

def final_texts(pptx, expected):
    from pptx import Presentation
    deck=Presentation(pptx)
    for i,want in expected.items():
        counts=Counter(t for s in deck.slides[i-1].shapes for t in visible(s))
        need(counts == want,f"P{i:02} PPTX 上屏文字与核过原文的清单不符；重核文字后再交付")

def nav_signature(shape, chapter=False):
    from lxml import etree
    obj=deepcopy(shape._element)
    for el in list(obj):
        if etree.QName(el).localname.startswith("nv"):
            obj.remove(el)
    for el in obj.xpath(".//a:t"):
        el.text = ""
    if chapter:
        for el in obj.xpath("./p:spPr/a:xfrm/a:ext"):
            el.attrib.pop("cx",None) # chapter labels may have different intrinsic widths
    def freeze(node):
        return (node.tag,tuple(sorted(node.attrib.items())),node.text or "",
                tuple(freeze(c) for c in node if isinstance(c.tag,str)))
    return freeze(obj)

def check_navigation(pptx, plan):
    from pptx import Presentation
    deck=Presentation(pptx)
    reference=None
    ratio=plan.get("navigation_bottom",.09)
    need(type(ratio) in (int,float) and .025<=ratio<=.20,"导航区域高度缺有效范围")
    for j,(s,slide) in enumerate(zip(plan["slides"],deck.slides),1):
        k=s.get("kind")
        if k not in CHAPTER_FOR and k!="backup":
            continue
        title=CHAPTER_FOR.get(k,"总结和讨论")
        band=[shape for shape in slide.shapes if shape.top + shape.height <= round(deck.slide_height*ratio)
              and shape.width>0 and shape.height>0]
        allowed=counters(s,j,len(deck.slides))
        title_hits=0
        style=[]
        for shape in band:
            words=list(visible(shape))
            if words==[clean(title)]:
                title_hits+=1
                style.append(nav_signature(shape,True))
            else:
                need(not words or (len(words)==1 and words[0] in allowed and words[0]!=clean(title)),
                     f"P{j:02} 章导航区域含第二标题或错误页码")
                style.append(nav_signature(shape))
        need(title_hits==1,f"P{j:02} 导航缺失或章名错误：{title}")
        if reference is None:
            reference=style
        need(style==reference,f"P{j:02} 正文导航的形状、位置或字体样式不一致")
