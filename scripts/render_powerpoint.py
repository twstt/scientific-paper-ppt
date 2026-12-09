"""Export read-only PowerPoint to one PDF, slide PNGs and a montage in a new folder."""
import argparse
import json
import math
from pathlib import Path
from stage_contract import need, sha

def render_deck(pptx, out, width=1280, columns=2):
    import pymupdf
    from PIL import Image
    from win32com.client import Dispatch
    pptx=pptx.resolve()
    out=out.resolve()
    need(pptx.is_file() and pptx.suffix.lower()==".pptx", "必须输入已导出的 PPTX")
    need(out.parent.is_dir() and not out.exists(),"放映输出必须是新的项目子目录，不覆盖旧预览")
    need(800<=width<=2400 and 1<=columns<=6,"预览宽度 800–2400；总览列数 1–6")
    before=sha(pptx)
    out.mkdir()
    pdf=out/"deck.pdf"
    app=Dispatch("PowerPoint.Application")
    deck=app.Presentations.Open(str(pptx),ReadOnly=True,Untitled=False,WithWindow=False)
    try:
        count=deck.Slides.Count
        deck.SaveAs(str(pdf),32)
    finally:
        deck.Close()
    need(sha(pptx)==before,"从源 PPTX 放映时其字节已变动")
    with pymupdf.open(pdf) as doc:
        need(len(doc)==count and count>0,"放映 PDF 页数与 PPTX 不同")
        thumb_w=width//columns
        thumb_h=round(thumb_w*doc[0].rect.height/doc[0].rect.width)
        canvas=Image.new("RGB",(thumb_w*columns,thumb_h*math.ceil(count/columns)),"#EDF3F7")
        for i,page in enumerate(doc):
            scale=width/page.rect.width
            pix=page.get_pixmap(matrix=pymupdf.Matrix(scale,scale),alpha=False)
            pix.save(out/f"slide-{i+1:02}.png")
            im=Image.frombytes("RGB",(pix.width,pix.height),pix.samples)
            canvas.paste(im.resize((thumb_w,thumb_h),Image.Resampling.LANCZOS),
                         (i%columns*thumb_w,i//columns*thumb_h))
        canvas.save(out/"montage.png")
    (out/"render-source.json").write_text(json.dumps({"pptx":str(pptx),"pptx_sha256":before,
        "pdf_sha256":sha(pdf),"pages":count},ensure_ascii=False,indent=2),encoding="utf-8")

def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("pptx",type=Path)
    p.add_argument("out",type=Path)
    p.add_argument("--width",type=int,default=1280)
    p.add_argument("--columns",type=int,default=2)
    a=p.parse_args()
    try:
        render_deck(a.pptx,a.out,a.width,a.columns)
    except Exception as e:
        p.exit(1,f"停止：{e}\n")
if __name__=="__main__":
    main()
