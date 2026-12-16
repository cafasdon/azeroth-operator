import json
import os
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest
from unittest.mock import patch

from deploy.install_forever_capture import _publish, install
from tools.package_addon import package
from tools.verify_installed_addon import FILES


@unittest.skipUnless(os.name == "nt", "Windows no-replace rename")
class ForeverInstallTests(unittest.TestCase):
    def test_rename_locks_are_bounded_and_revalidate_the_stage(self):
        for scenario, error in [('brief', None), ('competing', FileExistsError),
                                ('changed', ValueError), ('extra', ValueError),
                                ('persistent', PermissionError), ('other', PermissionError)]:
            with self.subTest(scenario=scenario), tempfile.TemporaryDirectory() as folder:
                stage, target = Path(folder) / 'stage', Path(folder) / 'target'
                stage.mkdir()
                (stage / 'Core.lua').write_bytes(b'good')
                lock = PermissionError('locked')
                lock.winerror = 19 if scenario == 'other' else 32 if scenario == 'persistent' else 5
                rename = Path.rename
                calls = []

                def attempt(src, dest):
                    calls.append(dest)
                    if len(calls) == 1 or scenario == 'persistent':
                        raise lock
                    return rename(src, dest)

                def during_wait(delay):
                    if scenario == 'competing':
                        target.mkdir()
                    elif scenario == 'changed':
                        (stage / 'Core.lua').write_bytes(b'edit')
                    elif scenario == 'extra':
                        (stage / 'extra').touch()

                with patch.object(Path, 'rename', attempt), patch('deploy.install_forever_capture.time.sleep', during_wait):
                    if error:
                        with self.assertRaises(error):
                            _publish(stage, target, {'Core.lua': b'good'})
                        self.assertTrue(stage.exists())
                        self.assertEqual(target.exists(), scenario == 'competing')
                    else:
                        _publish(stage, target, {'Core.lua': b'good'})
                        self.assertEqual((target / 'Core.lua').read_bytes(), b'good')
                self.assertEqual(len(calls), {'brief': 2, 'persistent': 4}.get(scenario, 1))

    def test_cli_installs_exact_files_and_refuses_overwrite(self):
        with tempfile.TemporaryDirectory() as folder:
            root = Path(folder)
            client = root / "_forever_"
            addons = client / "Interface" / "AddOns"
            addons.mkdir(parents=True)
            (client / ".flavor.info").write_text("Product Flavor!STRING:0\nwowf\n")
            (root / ".build.info").write_text("Product!STRING:0|Active!DEC:1|Version!STRING:0\nwowf|1|1.60.1.70862\n")
            archive, _ = package("forever", "live", 16001, "0.27.0-dev", root)
            manifest = archive.with_suffix(".manifest.json")
            command = [sys.executable, "-m", "deploy.install_forever_capture", "--client", str(client),
                       "--manifest", str(manifest), "--expected-build"]
            target = addons / "AzerothOperator"

            def call(build):
                return subprocess.run([*command, build], capture_output=True, text=True, timeout=15)

            self.assertNotEqual(call("1.60.1.00001").returncode, 0)
            self.assertFalse(target.exists())
            original = archive.read_bytes()
            archive.write_bytes(original + b"changed")
            self.assertNotEqual(call("1.60.1.70862").returncode, 0)
            self.assertFalse(target.exists())
            archive.write_bytes(original)
            with patch("deploy.install_forever_capture.verify", return_value={"status":"drift","verified_files":0}):
                with self.assertRaisesRegex(ValueError, "directory was created but verification failed"):
                    install(str(client), str(manifest), "1.60.1.70862")
            self.assertEqual({path.name for path in target.iterdir()}, FILES)
            target.rename(addons / "verified-failure-fixture")
            installed = call("1.60.1.70862")
            self.assertEqual(installed.returncode, 0, installed.stderr)
            self.assertEqual(json.loads(installed.stdout)["verified_files"], 4)
            self.assertEqual({path.name for path in target.iterdir()}, FILES)
            marker = target / "Core.lua"
            marker.write_bytes(b"preserve existing")
            self.assertNotEqual(call("1.60.1.70862").returncode, 0)
            self.assertEqual(marker.read_bytes(), b"preserve existing")
