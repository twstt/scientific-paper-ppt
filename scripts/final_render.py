"""Confirm final PNGs come from the measured PDF and show the intended panels."""
from stage_contract import need,read,resolve
from visual_gate import overlap

def bind_final_render(pdf,qa,figures):
    import pymupdf
    from PIL import Image,ImageChops
    rows=read(qa)["slides"]
    with pymupdf.open(pdf) as doc:
        need(len(doc)==len(rows),"最终 PDF 与逐页放映记录页数不一致")
        for i,(page,row) in enumerate(zip(doc,rows),1):
            pix=page.get_pixmap(alpha=False)
            ref=Image.frombytes("RGB",(pix.width,pix.height),pix.samples)
            with Image.open(resolve(qa.parent,row.get("render"))) as im:
                need(abs(im.width/im.height-ref.width/ref.height)<.02,f"P{i:02} 放映图画布比例不符")
                hist=ImageChops.difference(ref,im.convert("RGB").resize(ref.size)).histogram()
                avg=sum((k%256)*v for k,v in enumerate(hist))/(3*pix.width*pix.height)
                need(avg<=4,f"P{i:02} 逐页预览与测量的最终 PDF 不是同一页")
            boxes=[(x/page.rect.width,y/page.rect.height,(r-x)/page.rect.width,(b-y)/page.rect.height)
                   for info in page.get_image_info() for x,y,r,b in [info["bbox"]]]
            for panel,_,box in figures.get(i,[]):
                need(any(overlap(box,b)>=.75 for b in boxes),
                     f"P{i:02} {panel} 未在最终放映 PDF 的对应位置显示")

