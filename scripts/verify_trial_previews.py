"""Rerender reviewed SVGs in a local browser and compare pixels without making another deck."""
import argparse
import base64
import io
import mimetypes
from pathlib import Path
import re
from xml.etree import ElementTree as ET
from urllib.parse import unquote
from stage_contract import bound, need, read

def inline_images(path, project):
    tree=ET.parse(path)
    for e in tree.iter():
        tag=e.tag.rsplit("}",1)[-1]
        need(tag not in {"script","foreignObject","style"} and not any(
            k.rsplit("}",1)[-1].lower().startswith("on") for k in e.attrib),
            "预览只接受静态 SVG，不执行嵌入程序")
        for k,v in list(e.attrib.items()):
            if k.rsplit("}",1)[-1]!="href" or v.startswith("#"):
                continue
            need(tag=="image","预览不加载外部非图像资源")
            if v.startswith("data:"):
                need(re.match(r"data:image/(png|jpeg|webp);base64,",v),"只接受静态内联位图")
                continue
            p=(path.parent/unquote(v)).resolve()
            mt=mimetypes.guess_type(p.name)[0]
            need(p.is_relative_to(project) and mt in {"image/png","image/jpeg","image/webp"}
                 and p.is_file(),"只能渲染项目内静态图件")
            e.set(k,f"data:{mt};base64,"+base64.b64encode(p.read_bytes()).decode())
    ET.register_namespace("","http://www.w3.org/2000/svg")
    return ET.tostring(tree.getroot(),encoding="unicode")

def verify(path, channel="msedge", render_dir=None):
    from PIL import Image, ImageChops
    try:
        from playwright.sync_api import Error, sync_playwright
    except ImportError as exc:
        raise ValueError("SVG 预览硬检查依赖 Playwright 和 Microsoft Edge") from exc
    d=read(path)
    need(d.get("trial_mode")=="svg","这个检查用于 SVG 试排")
    root=path.parent.resolve()
    with sync_playwright() as pw:
        args={"channel":channel} if channel!="chromium" else {}
        try:
            browser=pw.chromium.launch(headless=True,timeout=20000,**args)
        except Error as exc:
            raise ValueError("Microsoft Edge 无法启动；保持第 3 步停留") from exc
        page=browser.new_page(viewport={"width":1280,"height":720},device_scale_factor=1,
                              java_script_enabled=False)
        page.route("**/*",lambda route:route.abort())
        if render_dir is not None:
            render_dir.mkdir(exist_ok=False)
        for row in d["slides"]:
            svg=bound(root,row["trial_svg"])
            png=bound(root,row["trial_render"]) if render_dir is None else None
            markup=inline_images(svg,root)
            page.set_content('<html><body style="margin:0">'+markup+'</body></html>',wait_until="load",timeout=15000)
            content=page.locator("svg").first.screenshot(timeout=15000)
            if render_dir is not None:
                (render_dir/f"slide-{row['page']:02}.png").write_bytes(content)
                continue
            with Image.open(io.BytesIO(content)) as rendered, Image.open(png) as actual:
                need(rendered.size==actual.size,f"P{row['page']:02} 尺寸与 SVG 复渲染不同")
                diff=ImageChops.difference(rendered.convert("RGB"),actual.convert("RGB"))
                mae=sum((k%256)*n for k,n in enumerate(diff.histogram()))/(3*rendered.width*rendered.height)
                need(mae<=.25,f"P{row['page']:02} PNG 与同源 SVG 实际画面不一致（MAE {mae:.3f}）")
                print(f"P{row['page']:02} 复渲染通过，MAE={mae:.4f}")
        browser.close()

def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("composition",type=Path)
    p.add_argument("--channel",default="msedge",choices=("msedge","chrome","chromium"))
    p.add_argument("--render-dir",type=Path,help="生成供人工核看的逐页 PNG，不产生放行")
    a=p.parse_args()
    try: verify(a.composition,a.channel,a.render_dir)
    except Exception as e: p.exit(1,f"停止：{e}\n")
if __name__=="__main__": main()

