"""Bind real review-open evidence to a version that was already sent to the user."""
import argparse
from datetime import datetime,timedelta
import json
from pathlib import Path
import re
from stage_contract import bound, need, read, sha

def record(delivery, baseline, server_log, output, opened_evidence, sent_at, log_offset):
    d=read(delivery)
    r=read(bound(delivery.parent,d["release"]))
    b=read(baseline)
    p=bound(delivery.parent,d["pptx"]); preview=bound(delivery.parent,d["preview"])
    need(r.get("status")=="draft-cleared" and r.get("source")==d.get("source"),
         "审阅页记录必须对应已交付的审阅稿")
    expected={"draft_message_id":d["message_id"],"draft_pptx_sha256":sha(p),"preview_sha256":sha(preview)}
    need(expected["draft_message_id"] and all(b.get(k)==v for k,v in expected.items())
         and r.get("pptx_sha256")==expected["draft_pptx_sha256"]
         and r.get("preview_sha256")==expected["preview_sha256"],"审阅基线与发送的版次不一致")
    sent=datetime.fromisoformat(sent_at.replace("Z","+00:00"))
    need(sent.utcoffset() is not None,"发送时间必须带时区，使用真实消息回执")
    need(re.fullmatch(r"[+-](?:0[0-9]|1[0-4]):[0-5][0-9]",log_offset),"本机审阅日志时区应为 +08:00 形式")
    hits=[]
    for line in server_log.read_text("utf-8-sig").splitlines():
        m=re.search(r'\[(\d{2}/[A-Za-z]{3}/\d{4} \d{2}:\d{2}:\d{2})\] "GET /api/blocks HTTP/[^"]+" 200(?: |$)',line)
        if m:
            opened=datetime.strptime(m[1]+log_offset,"%d/%b/%Y %H:%M:%S%z")
            if opened>=sent:
                hits.append((opened,line))
    need(bool(hits),"缺少发送之后的实际审阅页请求")
    opened,line=min(hits)
    need(not output.exists() and not opened_evidence.exists() and output.resolve()!=opened_evidence.resolve(),
         "使用新的独立审阅记录文件")
    def write(path,value):
        with path.open("x",encoding="utf-8") as f:
            json.dump(value,f,ensure_ascii=False,indent=2)
    write(opened_evidence,dict(sent_at=sent.isoformat(),opened_at=opened.isoformat(),request=line,
                              server_log_sha256_at_capture=sha(server_log),**expected))
    write(output,dict(mode="spec_review",opened_after_delivery=True,
                      browser_record={"file":str(opened_evidence.resolve()),"sha256":sha(opened_evidence)},
                      review="确认发出该版审阅稿后才打开网页；不表示用户批准定稿。",**expected))
    print("通过：已绑定同版 PPTX、同版预览、真实发送及后续审阅页访问。")

def main():
    p=argparse.ArgumentParser(description=__doc__)
    for k in ("delivery","baseline","server_log","output","opened_evidence"):p.add_argument(k,type=Path)
    p.add_argument("--sent-at",required=True)
    p.add_argument("--log-offset",required=True)
    a=p.parse_args()
    try:record(a.delivery,a.baseline,a.server_log,a.output,a.opened_evidence,a.sent_at,a.log_offset)
    except (ValueError,KeyError,TypeError,OSError) as e:p.exit(1,f"停止：{e}\n")
if __name__=="__main__":main()

