"""Apply only approved native PPTX slides; preserve all other baseline parts."""
import argparse
import hashlib
import json
from pathlib import Path
import posixpath
import tempfile
from xml.etree import ElementTree as ET
from zipfile import ZIP_DEFLATED, ZipFile
from stage_contract import bound, check_manifest, need, revision, sha
from visual_gate import expected, pptx_check

def ref(path):
    return {"file": str(path.resolve()), "sha256": sha(path)}

def assemble(evidence_path, plan, candidate_manifest, out, manifest, log, report):
    ev=check_manifest(1,evidence_path)
    src=check_manifest(5,candidate_manifest)
    need(ev["mode"]=="revision" and src["source"]==ev["source"] and src["method"]=="ppt-master-native",
         "需要同一论文的局部修订和已经通过原生导出的候选")
    base=bound(evidence_path.parent,ev["baseline"])
    candidate=bound(candidate_manifest.parent,src["pptx"])
    prep=bound(candidate_manifest.parent,src["prepare"])
    approved=set(ev.get("changed_pages",[]))
    count=len(ev["slides"])
    need(approved and approved <= set(range(1,count+1)),"修改范围无效")
    files=(out,manifest,log,report)
    need(len({x.resolve() for x in files})==len(files) and not any(x.exists() for x in files),"输出要用新文件")
    h=lambda data:hashlib.sha256(data).hexdigest()
    with ZipFile(base) as a, ZipFile(candidate) as c:
        original={n:a.read(n) for n in a.namelist()}
        revised=dict(original)
        incoming={n:c.read(n) for n in c.namelist()}
    media={h(v):n for n,v in original.items() if n.startswith("ppt/media/")}
    content_types=ET.fromstring(original["[Content_Types].xml"])
    extensions={x.get("Extension","").lower() for x in content_types if x.tag.endswith("}Default")}
    for i in sorted(approved):
        slide=f"ppt/slides/slide{i}.xml"
        rel=f"ppt/slides/_rels/slide{i}.xml.rels"
        b=ET.fromstring(original[rel]); r=ET.fromstring(incoming[rel])
        sources={f["asset_sha256"] for f in ev["slides"][i-1].get("figures",[])}
        for link in r:
            kind=link.get("Type","").rsplit("/",1)[-1]
            target=link.get("Target","")
            need(target and link.get("TargetMode")!="External","局部合入不接受外部依赖")
            if kind=="slideLayout":
                need(any(e.get("Type","").endswith("/slideLayout") and e.get("Target")==target for e in b),
                     f"P{i:02} 候选需要不同母版")
            elif kind=="image":
                name=posixpath.normpath(target.lstrip("/") if target.startswith("/") else
                                        posixpath.join("ppt/slides",target))
                need(name in incoming and name.startswith("ppt/media/"),f"P{i:02} 找不到媒体")
                raw=incoming[name]; digest=h(raw)
                chosen=media.get(digest)
                if chosen is None:
                    suffix=Path(name).suffix.lower()
                    need(not ev["preserve_media"] and digest in sources and suffix.lstrip(".") in extensions,
                         f"P{i:02} 新图未经本页核准，或基线不支持其文件类型")
                    chosen=f"ppt/media/revised_{digest}{suffix}"
                    need(chosen not in revised,"媒体路径冲突")
                    revised[chosen]=raw;media[digest]=chosen
                link.set("Target",posixpath.relpath(chosen,"ppt/slides"))
            else:
                raise ValueError(f"P{i:02} 存在尚不支持安全合入的依赖：{kind}，应保留原件并另行处理")
        revised[slide]=incoming[slide]
        revised[rel]=ET.tostring(r,encoding="utf-8",xml_declaration=True)
    actual={n for n in original if original[n]!=revised[n]}
    allowed_parts={n for i in approved for n in (f"ppt/slides/slide{i}.xml",f"ppt/slides/_rels/slide{i}.xml.rels")}
    need(actual <= allowed_parts,"改动越出获准的页与关系范围")
    added=sorted(set(revised)-set(original))
    scope={"method":"native-revision","revision_scope":sorted(approved),"revision_baseline_sha256":sha(base)}
    with tempfile.TemporaryDirectory(dir=out.parent) as temp:
        staged=Path(temp)/"checked.pptx"
        with ZipFile(staged,"x",ZIP_DEFLATED) as z:
            for name,data in revised.items():
                z.writestr(name,data)
        revision(evidence_path,ev,scope,staged)
        result=expected(plan)
        pptx_check(staged,result,{i:i for i in result},count)
        with out.open("xb") as f, staged.open("rb") as g:
            import shutil
            shutil.copyfileobj(g,f)
    def dump(path,obj):
        with path.open("x",encoding="utf-8") as f:
            json.dump(obj,f,ensure_ascii=False,indent=2)
    dump(report,{"kind":"native-revision-report","pptx_sha256":sha(out),"baseline_sha256":sha(base),
                 "changed_pages":sorted(approved),"unchanged_pages":sorted(set(range(1,count+1))-approved),
                 "unchanged_part_count":len(original)-len(actual),
                 "added_verified_original_images":[{"part":n,"sha256":h(revised[n])} for n in added],
                 "native_candidate":ref(candidate),"native_build":ref(candidate_manifest)})
    with log.open("x",encoding="utf-8") as f:
        f.write("从已通过 SVG 质检的原生候选合入获准页；保留其余基线部件并复核原图及坐标。\n")
    dump(manifest,{"kind":"drawing","schema":1,"source":ev["source"],"method":"native-revision",
                   "prepare":ref(prep),"pptx":ref(out),"svg_report":ref(report),"build_log":ref(log)})
    print(f"通过：{len(approved)} 页获准修订，{count-len(approved)} 页原样保留，新增 {len(added)} 张已核原图。")

def main():
    p=argparse.ArgumentParser(description=__doc__)
    for k in ("evidence","plan","candidate_manifest","pptx","drawing","log","report"):
        p.add_argument(k,type=Path)
    a=p.parse_args()
    try:
        assemble(a.evidence,a.plan,a.candidate_manifest,a.pptx,a.drawing,a.log,a.report)
    except (ValueError,KeyError,TypeError,ET.ParseError,OSError) as exc:
        p.exit(1,f"停止：{exc}\n")
if __name__=="__main__":
    main()

