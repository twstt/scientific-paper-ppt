"""科研 PPT 七步放行：不跳步，不使用过期产物。"""
import argparse
import hashlib
import json
from pathlib import Path
from stage_contract import check_manifest
from fsutil import replace_with_retry

NAMES = ("原文证据与读序","SVG 与观察计划","Nature 构图","PPT Master 图元与计划","放行与绘制","放映复核","验收交付")

def load(path):
    if not path.exists():
        return {}
    data = json.loads(path.read_text(encoding="utf-8-sig"))
    if not isinstance(data, dict) or any(k not in "1234567" or len(k)!=1 for k in data):
        raise ValueError("放行记录无效")
    return data

def record(path, value):
    f = (path.parent / value).resolve()
    if f == path.resolve() or not f.is_file() or not f.stat().st_size:
        raise ValueError(f"缺少有效阶段产物：{value}")
    with f.open("rb") as r:
        h = hashlib.file_digest(r, "sha256").hexdigest()
    return {"file": str(f), "sha256": h}

def prior(state, path, step):
    for k in range(1,step):
        item=state.get(str(k),{})
        if item.get("status")!="pass" or not item.get("artifacts") or not item.get("review"):
            raise ValueError(f"停止：第 {k} 步「{NAMES[k-1]}」未通过")
        if any(record(path,x["file"])!=x for x in item["artifacts"]):
            raise ValueError(f"第 {k} 步产物已变更，须回该步复验")

def require_open(path, step):
    state=load(path)
    prior(state,path,step)
    if state.get(str(step),{}).get("status")!="in_progress":
        raise ValueError(f"必须先正式进入第 {step} 步")
    return state

def require_evidence(path,state,step,artifact):
    if record(path,str(artifact.resolve())) not in state[str(step)]["artifacts"]:
        raise ValueError(f"第 {step} 步未验收当前版本的 {artifact.name}")

def manifests(state, path, through):
    out = {}
    for i in range(1, through + 1):
        item = state[str(i)]
        f = Path(item["artifacts"][0]["file"])
        out[i] = (f, check_manifest(i, f))
    return out

def require_composition_proof(state, evidence):
    if evidence.get("layout_profile") != "proposal-svg":
        from composition_proof import VERSION
        if state.get("3",{}).get("composition_proof_version") != VERSION:
            raise ValueError("第 3 步须用现行正文构图检查重新核验；不要沿用旧放行")


def act(path,action,step,artifacts=(),review=""):
    state=load(path); key=str(step)
    if action!="hold":
        prior(state,path,step)
    if action=="start":
        if step==3:
            check_manifest(2,Path(state["2"]["artifacts"][0]["file"]))
        if step==4:
            from draft_first import actual_boxes
            from stage_contract import read
            ep=Path(state["1"]["artifacts"][0]["file"])
            require_composition_proof(state,read(ep))
            actual_boxes(Path(state["3"]["artifacts"][0]["file"]),ep)
        if state.get(key,{}).get("status")=="pass" or any(int(k)>step for k in state):
            raise ValueError("此步或后续已处理，先标记 hold 再回退")
        state[key]={"status":"in_progress"}
    elif action=="hold":
        if not review.strip():raise ValueError("缺少阻塞或返工原因")
        state={k:v for k,v in state.items() if int(k)<step}
        state[key]={"status":"hold","review":review.strip()}
    else:
        require_open(path,step)
        if not review.strip() or not artifacts:
            raise ValueError("须有阶段产物和真实复核记录")
        values=[record(path,x) for x in artifacts]
        record_path = Path(values[0]["file"])
        if record_path.suffix.lower() != ".json":
            raise ValueError("第一个 --artifact 须为该阶段结构化清单")
        verified = check_manifest(step, record_path)
        if step==2:
            from stage_contract import read, need, reference_assets
            e=read(Path(state["1"]["artifacts"][0]["file"]))
            need(verified["source"]==e["source"] and len(verified["slides"])==len(e["slides"]),
                 "版式选择与第 1 步论文或页数不同")
            pledges=reference_assets(record_path,verified)
            known={r["file"] for r in values}
            for ref_path in sorted({row[k] for row in pledges for k in ("file","observation") if k in row}):
                if ref_path not in known:
                    values.append(record(path,ref_path))
        if step==1:
            from stage_contract import read
            from on_screen import text_plan
            text_plan(record_path,read(record_path))
        composition_proof_version=None
        if step==3:
            from draft_first import actual_boxes
            boxes = actual_boxes(record_path,Path(state["1"]["artifacts"][0]["file"]))
            from stage_contract import read
            from on_screen import text_plan, draft_texts
            ev_file = Path(state["1"]["artifacts"][0]["file"])
            comp = read(record_path)
            evidence = read(ev_file)
            from layout_route import validate_visual_route
            validate_visual_route(evidence,comp,boxes)
            draft_texts(record_path,comp,text_plan(ev_file,evidence))
            if evidence.get("layout_profile") != "proposal-svg":
                from composition_proof import VERSION
                from verify_trial_previews import verify_composition_layout
                rp=Path(state["2"]["artifacts"][0]["file"])
                refs=check_manifest(2,rp)
                verify_composition_layout(record_path,evidence,rp,refs,boxes)
                composition_proof_version=VERSION
            elif comp.get("trial_mode") == "svg":
                from verify_trial_previews import verify
                verify(record_path)
        if step == 7:
            from stage_contract import bound, read, sha, need
            delivered = read(record_path)
            receipt = read(bound(record_path.parent, delivered["release"]))
            pptx = bound(record_path.parent, delivered["pptx"])
            preview = bound(record_path.parent, delivered["preview"])
            need(receipt.get("status") in {"draft-cleared", "final-cleared"}
                 and receipt.get("pptx_sha256") == sha(pptx)
                 and receipt.get("preview_sha256") == sha(preview),
                 "第 7 步须使用交付检查生成的本版回执")
            p5, p6 = (Path(state[str(n)]["artifacts"][0]["file"]) for n in (5, 6))
            d5, d6 = read(p5), read(p6)
            qa = bound(p6.parent, d6["qa"])
            need(d5["source"] == d6["source"] == delivered["source"] == receipt.get("source")
                 and sha(bound(p5.parent, d5["pptx"])) == sha(pptx)
                 and sha(bound(p6.parent, d6["montage"])) == sha(preview)
                 and receipt.get("qa_sha256") == sha(qa),
                 "第 7 步交付不是第 5、6 步放行的 PPTX、总览和验收记录")
        if len({v["file"] for v in values})!=len(values):
            raise ValueError("同一产物不可重复计入")
        state[key]={"status":"pass","review":review.strip(),"artifacts":values}
        if composition_proof_version is not None:
            state[key]["composition_proof_version"]=composition_proof_version
    tmp=path.with_suffix(path.suffix+".tmp")
    tmp.write_text(json.dumps(state,ensure_ascii=False,indent=2)+"\n",encoding="utf-8")
    replace_with_retry(tmp,path)

def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("state",type=Path)
    parser.add_argument("action",choices=("start","pass","hold"))
    parser.add_argument("step",type=int,choices=range(1,8))
    parser.add_argument("--artifact",action="append",default=[])
    parser.add_argument("--review",default="")
    a=parser.parse_args()
    try:
        if a.state.suffix.lower()!=".json":raise ValueError("记录应保存到单独 JSON 文件")
        act(a.state,a.action,a.step,a.artifact,a.review)
        print(f"第 {a.step} 步「{NAMES[a.step-1]}」：{a.action}")
    except (ValueError,OSError,KeyError,TypeError,ImportError) as exc:
        parser.exit(1,f"不放行：{exc}\n")

if __name__=="__main__":
    main()
