from pathlib import Path
from tempfile import TemporaryDirectory
import unittest
from style_memory import attach_plan,check_release,feedback,save_snapshot,set_up,sha,snapshot,SNAPSHOT

class StyleMemoryTests(unittest.TestCase):
    def setUp(self):
        d=TemporaryDirectory();self.addCleanup(d.cleanup)
        self.dir=Path(d.name);self.store=self.dir/"m.sqlite3";self.base=self.dir/"styles.md"
        self.base.write_text("Existing style library",encoding="utf-8")
        set_up(self.store)
    def add(self,scope,project,topic,src,rule,pages=(),state="active"):
        return feedback(scope,project,topic,src,rule,"inspect slide",pages,state,self.store)
    def recall(self,project):
        return snapshot(project,"doi",self.store,self.base)["rules"]
    def test_projects_and_later_versions(self):
        self.add("global","","nav","source-1","consistent nav")
        self.add("project","alpha","n","source-2","eight slides")
        self.add("page","alpha","nav-style","source-3","change accent on p2",(2,))
        self.assertEqual([r["rule"] for r in self.recall("alpha")],
                         ["consistent nav","eight slides","change accent on p2"])
        self.assertEqual([r["rule"] for r in self.recall("beta")],["consistent nav"])
        v2=self.dir/"v2";v2.mkdir()
        s=save_snapshot(v2/SNAPSHOT,"alpha","doi",self.store,self.base)
        self.assertEqual(s["rules"],self.recall("alpha"))
    def test_replace_within_scope_and_revoke(self):
        old=self.add("global","","color","one","blue")
        local=self.add("project","alpha","color","two","red")
        new=self.add("global","","color","three","navy")
        self.assertEqual([r["id"] for r in self.recall("alpha")],[local])
        self.assertEqual([r["id"] for r in self.recall("beta")],[new])
        self.add("project","alpha","color","four","",state="withdrawn")
        self.assertEqual([r["id"] for r in self.recall("alpha")],[new])
        self.assertNotEqual(old,new)
    def test_overlap_replacement_only_on_affected_pages(self):
        old=self.add("page","alpha","layout","one","two-column",(1,2))
        new=self.add("page","alpha","layout","two","full-width",(2,))
        self.assertEqual({r["id"]:r["pages"] for r in self.recall("alpha")},{old:[1],new:[2]})
    def test_capture_idempotent_and_conflicting_replay_rejected(self):
        one=self.add("global","","font","source-1","font A")
        self.assertEqual(one,self.add("global","","font","source-1","font A"))
        with self.assertRaisesRegex(ValueError,"不一致"):
            self.add("global","","font","source-1","font B")
    def test_capture_rules_must_have_source_and_scope(self):
        with self.assertRaisesRegex(ValueError,"来源"):
            self.add("global","","font","","visible")
        with self.assertRaisesRegex(ValueError,"长期规则"):
            self.add("global","alpha","font","owner-1","visible")
        with self.assertRaisesRegex(ValueError,"页内"):
            self.add("page","alpha","font","owner-1","visible")
    def test_prepare_and_release_stop_on_missing_or_stale_feedback(self):
        ident=self.add("page","alpha","layout","one","replace frame",(2,))
        path=self.dir/"plan.json"
        snap=self.dir/SNAPSHOT
        save_snapshot(snap,"alpha","doi",self.store,self.base)
        block={"project":"alpha","snapshot_sha256":sha(snap),"applications":{}}
        plan={"source":"doi","slides":[{},{}],"style_memory":block}
        with self.assertRaisesRegex(ValueError,"漏填"):
            attach_plan(path,plan,self.store,self.base)
        block["applications"][ident]={"status":"not_applicable","detail":"skipping"}
        with self.assertRaisesRegex(ValueError,"不能按不适用"):
            attach_plan(path,plan,self.store,self.base)
        block["applications"][ident]={"status":"applied","pages":[2],"detail":"evidence replaces frame"}
        attach_plan(path,plan,self.store,self.base)
        with self.assertRaisesRegex(ValueError,"未绑定"):
            check_release(path,plan,{},self.store,self.base)
        qa={"style_memory":{"snapshot_sha256":sha(snap),"reviews":{
            ident:{"status":"pass","detail":"checked actual presentation P2"}}}}
        check_release(path,plan,qa,self.store,self.base)
        self.add("project","beta","marker","other","different project's feedback")
        attach_plan(path,plan,self.store,self.base)
        self.add("project","alpha","marker","two","new feedback before release")
        with self.assertRaisesRegex(ValueError,"已有更新"):
            check_release(path,plan,qa,self.store,self.base)
