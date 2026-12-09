"""Project-scoped feedback memory for the scientific-paper-ppt skill."""
import argparse
from contextlib import closing
import hashlib
import json
import os
from pathlib import Path
import re
import sqlite3
from tempfile import NamedTemporaryFile

HOME = Path(__file__).resolve().parent.parent
DATA_HOME = Path(os.environ.get("SCIENTIFIC_PPT_MEMORY_HOME") or
                 (Path(os.environ.get("LOCALAPPDATA") or os.environ.get("XDG_DATA_HOME")
                       or (Path.home()/".local/share"))/"scientific-paper-ppt")).expanduser()
STORE = DATA_HOME / "feedback.sqlite3"
BASELINE = HOME / "references" / "user-style-library.md"
SNAPSHOT = "style-memory.snapshot.json"
SCHEMA = """CREATE TABLE IF NOT EXISTS feedback(
 id INTEGER PRIMARY KEY, scope TEXT NOT NULL CHECK(scope IN ('global','project','page')),
 project TEXT NOT NULL, topic TEXT NOT NULL, source_ref TEXT NOT NULL,
 rule TEXT NOT NULL, check_text TEXT NOT NULL, pages TEXT NOT NULL,
 state TEXT NOT NULL CHECK(state IN ('active','withdrawn')),
 UNIQUE(scope,project,topic,source_ref)
);"""

def require(ok, msg):
    if not ok:
        raise ValueError(msg)

def nonempty(v):
    return isinstance(v,str) and bool(v.strip())

def sha(p):
    return hashlib.sha256(p.read_bytes()).hexdigest()

def data(p):
    return json.loads(p.read_text(encoding="utf-8-sig"))

def set_up(store=STORE):
    store.parent.mkdir(parents=True,exist_ok=True)
    with closing(sqlite3.connect(store,timeout=10)) as db,db:
        db.execute(SCHEMA)

def rows(db):
    db.row_factory=sqlite3.Row
    return db

def key(v):
    require(isinstance(v,str) and re.fullmatch(r"[a-zA-Z0-9][a-zA-Z0-9._-]{0,95}",v),
            "项目号和主题键必须是简短、稳定的英文/数字标识")
    return v

def feedback(scope, project, topic, source_ref, rule, check, pages=(), state="active",store=STORE):
    require(scope in ("global","project","page") and state in ("active","withdrawn"),"无效反馈范围或状态")
    require(nonempty(source_ref) and len(source_ref)<=256 and not any(c in source_ref for c in "\r\n"),
            "须登记实际用户反馈的来源 ID，不要存完整聊天")
    key(topic)
    require(all(type(p) is int and p>0 for p in pages),"页码须是正整数")
    require((scope=="page")==bool(pages),"仅页内反馈指定页码，且必须指定实际页")
    if scope=="global":
        require(not project,"长期规则不能绑定单个项目")
        project=""
    else:
        key(project)
    if state=="active":
        require(nonempty(rule) and nonempty(check),"反馈须明确动作和可检查的完成标准")
    else:
        rule=""; check=""
    packed=json.dumps(sorted(set(pages)),separators=(",",":"))
    values=(scope,project,topic,source_ref.strip(),rule.strip(),check.strip(),packed,state)
    with closing(rows(sqlite3.connect(store,timeout=10))) as db,db:
        db.execute(SCHEMA)
        db.execute("BEGIN IMMEDIATE")
        prev=db.execute("SELECT * FROM feedback WHERE scope=? AND project=? AND topic=? AND source_ref=?",
                        values[:4]).fetchone()
        if prev is not None:
            require(tuple(prev)[1:]==values,"同一条用户反馈的录入内容不一致；保留旧记录，按真正更正来源新增")
            return f"MEM-{prev['id']:04}"
        if state=="withdrawn":
            previous=db.execute("SELECT state FROM feedback WHERE scope=? AND project=? AND topic=? AND pages=? ORDER BY id DESC LIMIT 1",
                                (scope,project,topic,packed)).fetchone()
            require(previous and previous["state"]=="active","未找到对应范围的有效旧规则，不能撤销")
        entry=db.execute("INSERT INTO feedback(scope,project,topic,source_ref,rule,check_text,pages,state) VALUES(?,?,?,?,?,?,?,?)",values)
        return f"MEM-{entry.lastrowid:04}"

def snapshot(project, source, store=STORE, baseline=BASELINE):
    key(project)
    require(nonempty(source),"缺当前论文或用户材料的来源标识")
    require(store.is_file(),"记忆库未初始化；先执行 style_memory.py init")
    with closing(rows(sqlite3.connect(str(store.resolve().as_uri())+"?mode=ro",uri=True,timeout=10))) as db:
        history=db.execute("SELECT * FROM feedback WHERE scope='global' OR project=? ORDER BY id",(project,)).fetchall()
    heads={}
    for r in history:
        pages=tuple(json.loads(r["pages"]))
        heads[(r["scope"],r["topic"],pages)] = r
    active={}
    # Later page notes of the same topic only replace overlapping pages.
    page_owners={}
    for (scope,topic,pages),r in sorted(heads.items(),key=lambda pair:pair[1]["id"]):
        if scope=="page":
            for p in pages:
                page_owners[(topic,p)] = r["id"] if r["state"]=="active" else None
    # A project rule of the same topic is an explicit local override; it does not erase globals.
    for (scope,topic,pages),r in sorted(heads.items(),key=lambda pair:pair[1]["id"]):
        if r["state"]!="active":
            continue
        if scope in ("global","project"):
            old=active.get(("deck",topic,()))
            if old and old["scope"]=="project" and scope=="global":
                continue
            name=("deck",topic,())
        else:
            pages=tuple(p for p in pages if page_owners.get((topic,p))==r["id"])
            if not pages:
                continue
            name=(scope,topic,pages)
        active[name]=dict(id=f"MEM-{r['id']:04}",scope=scope,topic=topic,pages=list(pages),
                          rule=r["rule"],check=r["check_text"],source_ref=r["source_ref"])
    return {"schema":1,"kind":"scientific-ppt-style-memory","project":project,"source":source,
            "baseline_sha256":sha(baseline),
            "rules":sorted(active.values(),key=lambda r:r["id"])}

def save_snapshot(path, project, source, store=STORE, baseline=BASELINE):
    require(path.name==SNAPSHOT and path.parent.is_dir(),"在本版项目目录写 style-memory.snapshot.json")
    contents=snapshot(project,source,store,baseline)
    tmp=None
    try:
        with NamedTemporaryFile(mode="w",encoding="utf-8",dir=path.parent,delete=False,prefix=".style-memory-") as f:
            tmp=Path(f.name)
            json.dump(contents,f,ensure_ascii=False,indent=2); f.write("\n")
        tmp.replace(path)
    finally:
        if tmp is not None and tmp.exists():
            tmp.unlink()
    return contents

def attach_plan(path, plan, store=STORE, baseline=BASELINE):
    block=plan.get("style_memory")
    require(isinstance(block,dict),"缺反馈记忆回执；先载入本项目的记忆快照")
    file=path.parent/SNAPSHOT
    require(file.is_file() and block.get("snapshot_sha256")==sha(file),
            "计划未绑定当前项目的记忆快照")
    now=snapshot(block.get("project"),plan.get("source"),store,baseline)
    require(data(file)==now,"风格库或本项目反馈已有更新；先重载并处理新意见")
    required={r["id"]:r for r in now["rules"]}
    matched=block.get("applications")
    require(isinstance(matched,dict) and set(matched)==set(required),"逐条处理当前有效反馈，不能漏填或引用别的项目")
    slide_count=len(plan["slides"])
    for ident,rule in required.items():
        rec=matched[ident]
        require(isinstance(rec,dict) and nonempty(rec.get("detail")),f"{ident} 缺实际应用位置或不适用原因")
        if rec.get("status")=="not_applicable":
            require(rule["scope"]=="global",f"{ident} 当前项目或指定页的反馈不能按不适用跳过")
            continue
        require(rec.get("status")=="applied",f"{ident} 尚未落实")
        pages=rec.get("pages")
        require(isinstance(pages,list) and bool(pages) and all(type(i) is int and 1<=i<=slide_count for i in pages),
                f"{ident} 须登记实际应用页")
        require(set(rule["pages"]).issubset(pages),f"{ident} 漏了用户指定的页")
    return block["snapshot_sha256"],matched

def check_release(plan_path, plan, qa, store=STORE, baseline=BASELINE):
    digest,applications=attach_plan(plan_path,plan,store,baseline)
    result=qa.get("style_memory")
    require(isinstance(result,dict) and result.get("snapshot_sha256")==digest,
            "放映验收未绑定本版反馈记忆")
    reviews=result.get("reviews")
    require(isinstance(reviews,dict) and set(reviews)==set(applications),"放映验收漏了反馈条目")
    for ident,rec in applications.items():
        review=reviews[ident]
        expected="pass" if rec["status"]=="applied" else "not_applicable"
        require(isinstance(review,dict) and review.get("status")==expected and nonempty(review.get("detail")),
                f"{ident} 未在实际放映稿复核，不能交付")
    return digest

def main():
    parser=argparse.ArgumentParser(description=__doc__)
    sub=parser.add_subparsers(dest="command",required=True)
    sub.add_parser("init")
    take=sub.add_parser("capture")
    take.add_argument("--scope",choices=("global","project","page"),required=True)
    take.add_argument("--project",default="")
    take.add_argument("--topic",required=True)
    take.add_argument("--source-ref",required=True)
    take.add_argument("--rule",default="")
    take.add_argument("--check",default="")
    take.add_argument("--page",type=int,action="append",default=[])
    take.add_argument("--withdraw",action="store_true")
    for command in ("snapshot","show"):
        p=sub.add_parser(command)
        p.add_argument("--project",required=True)
        p.add_argument("--source",required=True)
        if command=="snapshot":
            p.add_argument("output",type=Path)
    try:
        a=parser.parse_args()
        if a.command=="init":
            set_up()
            print("已初始化科研 PPT 反馈记忆库")
        elif a.command=="capture":
            print(feedback(a.scope,a.project,a.topic,a.source_ref,a.rule,a.check,a.page,
                           "withdrawn" if a.withdraw else "active"))
        else:
            result=(save_snapshot(a.output,a.project,a.source) if a.command=="snapshot"
                    else snapshot(a.project,a.source))
            print(json.dumps(result,ensure_ascii=False,indent=2))
    except (ValueError,OSError,TypeError,KeyError,sqlite3.Error) as exc:
        parser.exit(1,f"停止：{exc}\n")

if __name__=="__main__":
    main()
