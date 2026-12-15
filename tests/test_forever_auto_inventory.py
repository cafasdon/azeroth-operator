"""Offline event fixture and strict export decoder for the staged Forever addon."""
import hashlib
import json
import os
from pathlib import Path
import subprocess
import tempfile
import unittest

from tools.package_addon import render_entries
from tools.sync_exports import ordinary

ROOT = Path(__file__).resolve().parents[1]


class InventoryRefresh(unittest.TestCase):
    def test_session_refresh(self):
        lua = ordinary(ROOT/'local-data/world-reference/pinned-source/tools/lua-binary/lua.exe')
        pin = json.loads((ROOT/'clients/forever/world.lock.json').read_bytes())
        self.assertEqual(hashlib.sha256(lua.read_bytes()).hexdigest(), pin['source_files']['tools/lua-binary/lua.exe'])
        with tempfile.TemporaryDirectory(dir=ROOT/'local-data') as folder:
            stage = Path(folder)
            for name, data in render_entries('forever','live',16001,'0.60.0-dev').items():
                (stage/name).write_bytes(data)
            fixture=stage/'menu_test.lua'
            fixture.write_bytes((ROOT/'tests/forever_auto_inventory.lua').read_bytes()+b'\n'+
                                (ROOT/'tests/forever_gear.lua').read_bytes()+b'\n'+
                                (ROOT/'tests/forever_achievements.lua').read_bytes())
            result = subprocess.run([str(lua),str(fixture)],
                                    cwd=stage,env={'SystemRoot':os.environ['SystemRoot']},
                                    capture_output=True,timeout=10)
            self.assertEqual(result.returncode,0,result.stderr)
            export = stage/'AzerothOperator.lua'
            export.write_bytes(result.stdout)
            binary = Path(os.environ.get('AZEROTH_TEST_BINARY', ROOT/'target/debug/azeroth-operator.exe'))
            parsed = subprocess.run([str(binary),'decode-export',str(export)],capture_output=True,timeout=10)
            self.assertEqual(parsed.returncode,0,parsed.stderr)
            snapshot = json.loads(parsed.stdout)
            self.assertEqual(snapshot['character'],{'name':'Synthetic','realm':'Offline'})
            self.assertEqual(snapshot['sections']['equipment']['16']['item_id'],701)
            self.assertEqual(snapshot['sections']['bags']['0']['1']['count'],6)
            self.assertNotIn('wallet',snapshot['sections'])
