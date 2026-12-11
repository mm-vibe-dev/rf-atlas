"""Artifact audits inspect content and reject hidden links/private members."""
from pathlib import Path
import tempfile,unittest,zipfile,stat
from tools.release_check import archive_findings


class ArtifactTests(unittest.TestCase):
    def test_private_content_and_traversal_rejected_without_extraction(self):
        with tempfile.TemporaryDirectory() as folder:
            path=Path(folder)/'source.zip'
            with zipfile.ZipFile(path,'w') as z:
                z.writestr('LICENSE','MIT');z.writestr('THIRD_PARTY_NOTICES.md','Original fixtures')
                z.writestr('../escape.py','x=1');z.writestr('runtime/model.json','{}')
                item=zipfile.ZipInfo('linked.py');item.create_system=3;item.external_attr=(stat.S_IFLNK|0o777)<<16
                z.writestr(item,'../private')
            _,errors=archive_findings(path)
            self.assertTrue(any('unsafe archive path' in e for e in errors))
            self.assertTrue(any('private/runtime path' in e for e in errors))
            self.assertTrue(any('archive link' in e for e in errors))
            self.assertFalse((Path(folder)/'escape.py').exists())

    def test_missing_notices_and_clean_source(self):
        with tempfile.TemporaryDirectory() as folder:
            path=Path(folder)/'source.zip'
            with zipfile.ZipFile(path,'w') as z:z.writestr('app.py','x=1')
            _,errors=archive_findings(path);self.assertEqual(len(errors),2)
            with zipfile.ZipFile(path,'w') as z:
                z.writestr('LICENSE','MIT');z.writestr('THIRD_PARTY_NOTICES.md','Original code');z.writestr('app.py','x=1')
            count,errors=archive_findings(path);self.assertEqual(count,3);self.assertFalse(errors)
