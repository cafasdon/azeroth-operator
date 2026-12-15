import json
import os
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest
from unittest.mock import patch

from deploy.install_meter import install


class MeterTests(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        root = Path(temp.name)
        self.client = root / "_forever_"
        self.addons = self.client / "Interface" / "AddOns"
        self.addons.mkdir(parents=True)
        self.target = self.addons / "AzerothOperatorMeter"
        self.flavor = self.client / ".flavor.info"
        self.flavor.write_text("Product Flavor!STRING:0\nwowf\n")
        (root / ".build.info").write_text("Product|Active|Version\nwowf|1|1.60.1.70862\n")

    def cli(self, *args):
        return subprocess.run([sys.executable, "-B", "-m", "deploy.install_meter",
                               "--client", str(self.client), *args],
                              text=True, capture_output=True, timeout=15)

    @unittest.skipUnless(os.name == "nt", "Windows no-replace rename")
    def test_cli_install_verify_and_reinstall(self):
        self.assertNotEqual(self.cli("--verify").returncode, 0)
        self.assertEqual(list(self.addons.iterdir()), [])
        result = self.cli()
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertEqual(json.loads(result.stdout)["status"], "installed")
        self.assertEqual(list(self.addons.iterdir()), [self.target])
        store = self.target / "Store.lua"
        self.assertEqual(store.read_text().strip(), "AzerothOperatorMeterReady = true")
        toc = self.target / "AzerothOperatorMeter.toc"
        self.assertEqual(toc.read_text().splitlines(), [
            "## Interface: 16001", "## Title: Azeroth Operator Meter",
            "## Version: 0.61.0-dev", "## SavedVariables: AzerothOperatorMeterData",
            "", "Store.lua"])
        before = store.stat()
        for args in (("--verify",), ()):
            result = self.cli(*args)
            self.assertEqual(result.returncode, 0, result.stderr)
            self.assertEqual(json.loads(result.stdout)["status"], "verified")
            self.assertEqual(store.stat().st_mtime_ns, before.st_mtime_ns)
            self.assertEqual(store.stat().st_ino, before.st_ino)

    @unittest.skipUnless(os.name == "nt", "Windows no-replace rename")
    def test_rewards_store_is_separate(self):
        absent = self.cli("--rewards", "--verify")
        self.assertEqual(absent.returncode, 1)
        self.assertIn("Rewards store is absent", absent.stderr)
        self.assertEqual(list(self.addons.iterdir()), [])
        result = self.cli("--rewards")
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertEqual(json.loads(result.stdout)["status"], "installed")
        rewards = self.addons / "AzerothOperatorRewards"
        self.assertEqual(list(self.addons.iterdir()), [rewards])
        store = rewards / "Store.lua"
        self.assertEqual(store.read_text().strip(), "AzerothOperatorRewardsReady = true")
        self.assertEqual((rewards / "AzerothOperatorRewards.toc").read_text().splitlines(), [
            "## Interface: 16001", "## Title: Azeroth Operator Rewards",
            "## Version: 0.69.0-dev", "## SavedVariables: AzerothOperatorRewardsData",
            "", "Store.lua"])
        self.assertEqual(install(self.client)["status"], "installed")
        for verify in (True, False):
            self.assertEqual(install(self.client, verify, rewards=True)["status"], "verified")
        store.write_bytes(b"keep")
        with self.assertRaisesRegex(ValueError, "Installed rewards store differs"):
            install(self.client, rewards=True)
        self.assertEqual(store.read_bytes(), b"keep")
        self.assertEqual(install(self.client, verify=True)["status"], "verified")

    def test_wrong_product_and_missing_addons(self):
        self.flavor.write_text("Product Flavor!STRING:0\nwow\n")
        with self.assertRaisesRegex(ValueError, "Product"):
            install(self.client)
        self.assertFalse(self.target.exists())
        self.flavor.write_text("Product Flavor!STRING:0\nwowf\n")
        self.addons.rmdir()
        with self.assertRaisesRegex(ValueError, "AddOns"):
            install(self.client)
        self.assertFalse(self.addons.exists())

    def test_refuse_changed_missing_extra_and_linked_files(self):
        self.target.mkdir()
        store = self.target / "Store.lua"
        store.write_bytes(b"keep")
        with self.assertRaisesRegex(ValueError, "exactly"):
            install(self.client)
        toc = self.target / "AzerothOperatorMeter.toc"
        toc.write_bytes(b"local")
        for verify in (True, False):
            with self.assertRaisesRegex(ValueError, "differs"):
                install(self.client, verify)
        extra = self.target / "extra"
        extra.write_bytes(b"extra")
        with self.assertRaisesRegex(ValueError, "exactly"):
            install(self.client)
        self.assertEqual(extra.read_bytes(), b"extra")
        extra.rename(self.client / "extra")
        os.link(store, self.client / "linked")
        with self.assertRaisesRegex(ValueError, "one link"):
            install(self.client)
        self.assertEqual(store.read_bytes(), b"keep")
        self.assertEqual(toc.read_bytes(), b"local")

    @unittest.skipUnless(os.name == "nt", "Windows no-replace rename")
    def test_concurrent_directory_survives(self):
        rename = Path.rename

        def concurrent_install(stage, target):
            target.mkdir()
            return rename(stage, target)

        with patch.object(Path, "rename", concurrent_install), self.assertRaises(FileExistsError):
            install(self.client)
        self.assertEqual(list(self.addons.iterdir()), [self.target])
        self.assertEqual(list(self.target.iterdir()), [])

    def test_linked_addons(self):
        real = self.addons.rename(self.client / "real")
        try:
            self.addons.symlink_to(real, target_is_directory=True)
        except OSError as error:
            self.skipTest(str(error))
        with self.assertRaisesRegex(ValueError, "Linked paths"):
            install(self.client)
        self.assertEqual(list(real.iterdir()), [])
