
from pathlib import Path
from tempfile import TemporaryDirectory
from zipfile import ZipFile
import unittest
from stage_contract import revision, sha
class RevisionMediaTests(unittest.TestCase):
 def fixture(self, root, mode):
  before=root/'old.pptx'; after=root/'new.pptx'; new=root/'new.png'; new.write_bytes(b'paper-panel')
  orig={'ppt/slides/slide1.xml':b'unchanged','ppt/slides/slide2.xml':b'old','ppt/media/a.png':b'original'}
  r={**orig,'ppt/slides/slide2.xml':b'new','ppt/media/b.png':new.read_bytes()}
  page=1 if mode=='wrong_page' else 2
  if mode!='orphan':
   r[f'ppt/slides/_rels/slide{page}.xml.rels']=b'<Relationships><Relationship Type="kind/image" Target="../media/b.png"/></Relationships>'
  if mode=='changed_old':r['ppt/media/a.png']=b'replaced'
  if mode=='wrong_hash':r['ppt/media/b.png']=b'tampered'
  for f,parts in ((before,orig),(after,r)):
   with ZipFile(f,'w') as z:
    for name,value in parts.items():z.writestr(name,value)
  intake=dict(mode='revision',baseline=dict(file=str(before),sha256=sha(before)),changed_pages=[2],
    preserve_media=(mode=='layout_only'),slides=[dict(page=2,figures=[dict(asset_sha256=sha(new))])])
  drawing=dict(method='native-revision',revision_scope=[2],revision_baseline_sha256=sha(before))
  revision(root/'evidence.json',intake,drawing,after)
 def test_accept_approved_original(self):
  with TemporaryDirectory() as d:self.fixture(Path(d),'approved')
 def test_reject_changed_or_unapproved_media(self):
  for mode in ('wrong_page','orphan','wrong_hash','layout_only','changed_old'):
   with self.subTest(mode=mode), TemporaryDirectory() as d, self.assertRaises(ValueError):
    self.fixture(Path(d),mode)

