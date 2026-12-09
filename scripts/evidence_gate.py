"""Check the source trail before layout; the reviewer still judges the conclusion."""
import re
from stage_contract import bound, need, resolve, sha
from check_plan import nonempty

def norm(s):
    return re.sub(r"\s+","",s).replace("\u00ad","").casefold()

def validate_evidence(path,data):
    import pymupdf as fitz
    from PIL import Image,ImageChops
    paper=bound(path.parent,data.get("paper"))
    with fitz.open(paper) as doc:
        need(doc.is_pdf,"第 1 步须锁定原始 PDF，不能用抽取文本代替")
        for s in data["slides"]:
            n=s["page"]
            need(s.get("kind") in {"cover","toc","background","methods","result","discussion","backup"},
                 f"P{n:02} 缺页面类型")
            if s["kind"] not in {"cover","toc"}:
                note=s.get("source_review")
                need(isinstance(note,dict) and note.get("status")=="pass" and
                     all(nonempty(note.get(k)) for k in ("source_fragment","supports","comparison")),
                     f"P{n:02} 缺真实原文线索、证据对应与对照核看")
                need(norm(note["supports"]) == norm(s["claim"]),
                     f"P{n:02} 当前结论与原文核对记录不一致")
                q=note.get("pdf_page")
                need(type(q) is int and 1<=q<=len(doc) and len(norm(note["source_fragment"]))>=12
                     and norm(note["source_fragment"]) in norm(doc[q-1].get_text()),
                     f"P{n:02} 原文定位或短引无法在 PDF 对应页核到")
            figs=s.get("figures",[])
            need(isinstance(figs,list) and (s["kind"]!="result" or any(isinstance(f,dict) and f.get("priority")=="primary" for f in figs)),
                 f"P{n:02} 缺主原图")
            seen=set()
            for f in figs:
                k=f["panel"]; loc=f.get("pdf_page"); b=f.get("pdf_box")
                need(nonempty(k) and k not in seen and type(loc) is int and 1<=loc<=len(doc)
                     and isinstance(b,list) and len(b)==4 and all(type(x) in (int,float) for x in b)
                     and nonempty(f.get("crop_review")),
                     f"P{n:02} {k} 缺原页裁切坐标或组名、图例等核查")
                seen.add(k)
                pg=doc[loc-1]; rect=fitz.Rect(b)
                need(not rect.is_empty and pg.rect.contains(rect),f"P{n:02} {k} 裁图越出 PDF 原页")
                asset=resolve(path.parent,f.get("asset"))
                need(sha(asset)==f.get("asset_sha256"),f"P{n:02} {k} 裁图已被换版")
                with Image.open(asset) as img:
                    need(min(img.size)>30 and abs(img.width/img.height-rect.width/rect.height)<.09,
                         f"P{n:02} {k} 图片与登记裁切比例不符")
                    scale=max(1,min(3,360/max(rect.width,rect.height)))
                    pix=pg.get_pixmap(matrix=fitz.Matrix(scale,scale),clip=rect,alpha=False)
                    ref=Image.frombytes("RGB",(pix.width,pix.height),pix.samples).resize((180,180))
                    real=img.convert("RGB").resize((180,180))
                    diff=ImageChops.difference(ref,real).histogram()
                    mae=sum((i%256)*v for i,v in enumerate(diff))/(3*180*180)
                    need(mae<=21,f"P{n:02} {k} 不是登记的原页裁图")

