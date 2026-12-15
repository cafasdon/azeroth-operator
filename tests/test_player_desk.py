import unittest
from unittest.mock import patch
from pathlib import Path
from tools import player_desk as desk


class PlayerDeskTests(unittest.TestCase):
    def test_reference_change_invalidates_report(self):
        with patch('tools.forever_world.check_cache',side_effect=[True,ValueError(),True]), \
                patch.object(desk.companion_routes,'_areas',side_effect=[{}, {}, OSError()]):
            self.assertEqual([desk.reference_state(Path('addons')) for _ in range(3)],
                             [bytes([1,1,1,1,1]),bytes([1,1,1,0,1]),bytes([1,1,1,1,0])])

    def test_talent_references_invalidate_report(self):
        with patch('tools.forever_talent_identity.talent_map',side_effect=[OSError(),{}]), \
                patch('tools.talent_builds.rules',side_effect=[{},ValueError()]), \
                patch('tools.forever_world.check_cache',return_value=True):
            self.assertEqual(desk.reference_state(Path('addons'))[:3],bytes([1,1,0]))
            self.assertEqual(desk.reference_state(Path('addons'))[:3],bytes([1,0,1]))

    def test_payload_does_not_escape(self):
        page=desk.html(dict(title='</script><script>alert(1)</script>'))
        self.assertEqual(page.count('</script>'),1)
        self.assertNotIn('/*REPORT*/null',page)
        self.assertIn(r'\u003c/script>',page)
        self.assertIn("default-src 'none'",page)

    def test_malformed_template_fails(self):
        for bad in ('','<!doctype html></html>','<!doctype html>/*REPORT*/null','<!doctype html>/*REPORT*/null/*REPORT*/null</html>'):
            with patch.object(Path,'read_text',return_value=bad),self.assertRaises(ValueError):
                desk.html({})

    def test_temp_acl_before_write_and_cleanup(self):
        with patch.object(desk,'NamedTemporaryFile') as new,patch.object(desk,'OUTPUT',Path('missing.html')), \
                patch.object(desk.refresh_owned,'_private',side_effect=[None,ValueError()]), \
                patch.object(Path,'unlink') as unlink,patch.object(desk.os,'replace') as replace:
            handle=new.return_value.__enter__.return_value
            handle.name='synthetic.pending'
            with self.assertRaises(ValueError):desk.write('sensitive')
            handle.write.assert_not_called()
            replace.assert_not_called()
            unlink.assert_called_once()
