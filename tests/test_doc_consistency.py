"""Documentation, policy and personal-path hygiene regression tests."""
from pathlib import Path
import re
import unittest

ROOT = Path(__file__).resolve().parents[1]

CLEAN_DOCS = [
    'ROADMAP.md',
    'README.md',
    'addon/README.md',
    'docs/forever-auto-inventory.md',
    'docs/forever-fight-meter.md',
    'docs/operation-policy.md',
    'docs/mcp-build-activation-2026-11-15.md',
    'docs/owned-build-mcp-activation-2026-11-16.md',
    'docs/forever-live-qualification-checklist.md',
    'tests/test_native_build_config.py',
]


class DocConsistencyTests(unittest.TestCase):
    def test_no_personal_paths_or_host_leaks_in_cleaned_files(self):
        for rel in CLEAN_DOCS:
            text = (ROOT / rel).read_text(encoding='utf-8')
            self.assertNotIn('Users/cafas', text, f'Personal path leaked in {rel}')
            self.assertNotIn('Users\\cafas', text, f'Personal path leaked in {rel}')
            self.assertNotIn('mcp.cafas.com.br', text, f'Personal MCP host leaked in {rel}')
            self.assertNotIn('pylon', text.lower(), f'Personal host leaked in {rel}')
            self.assertNotIn('T:\\Projects', text, f'Personal Windows path leaked in {rel}')
            self.assertNotIn('T:\\Games', text, f'Personal Windows game path leaked in {rel}')

    def test_forever_adapter_matches_live_interface(self):
        adapter = (ROOT / 'clients/forever/Adapter.lua').read_text(encoding='utf-8')
        self.assertIn('AO.variant = "live"', adapter)
        self.assertIn('AO.interface = 16001', adapter)

    def test_mcp_tool_counts_match_source_and_docs(self):
        main_rs = (ROOT / 'src/main.rs').read_text(encoding='utf-8')
        m_offline = re.search(r'const\s+OFFLINE_TOOLS\s*:\s*&\[&str\]\s*=\s*&\[(.*?)\];', main_rs, re.S)
        self.assertIsNotNone(m_offline, 'OFFLINE_TOOLS constant missing in src/main.rs')
        stdio_tools = re.findall(r'"([a-z0-9_]+)"', m_offline.group(1))
        self.assertEqual(len(stdio_tools), 14)

        gateway_py = (ROOT / 'tools/gateway_profile.py').read_text(encoding='utf-8')
        m_gw = re.search(r'TOOLS\s*=\s*\[(.*?)\]', gateway_py, re.S)
        self.assertIsNotNone(m_gw, 'TOOLS list missing in tools/gateway_profile.py')
        gw_tools = re.findall(r'["\']([a-z0-9_]+)["\']', m_gw.group(1))
        self.assertEqual(len(gw_tools), 12)

        roadmap = (ROOT / 'ROADMAP.md').read_text(encoding='utf-8')
        readme = (ROOT / 'README.md').read_text(encoding='utf-8')
        policy = (ROOT / 'docs/operation-policy.md').read_text(encoding='utf-8')
        for name, text in [('ROADMAP.md', roadmap), ('README.md', readme), ('docs/operation-policy.md', policy)]:
            self.assertIn('14', text, f'Expected stdio tool count 14 in {name}')
            self.assertIn('12', text, f'Expected gateway tool count 12 in {name}')

    def test_operation_policy_reconciles_follow_and_autostart(self):
        policy = (ROOT / 'docs/operation-policy.md').read_text(encoding='utf-8')
        self.assertIn('Route Follow', policy)
        self.assertIn('auto-start', policy.lower())
        self.assertIn('live-unqualified', policy)

    def test_live_qualification_checklist_exists_and_covers_core_checks(self):
        checklist = (ROOT / 'docs/forever-live-qualification-checklist.md').read_text(encoding='utf-8')
        for needle in ('0.98.3-dev', '16001', 'Baganator', 'COMBAT_LOG_EVENT_UNFILTERED', 'Route book', 'payloadMark'):
            self.assertIn(needle, checklist)


if __name__ == '__main__':
    unittest.main()
