"""Real stdio owner optimiser routes, strict arguments and saved launcher settings."""
import asyncio
from copy import deepcopy
from datetime import datetime, timedelta
import json
import os
from pathlib import Path
import shutil
import subprocess
import tempfile
import tomllib
import unittest

from mcp import ClientSession, StdioServerParameters
from mcp.client.stdio import stdio_client
from tests import test_owned_build_optimizer as fixtures
from tools import install_build_mcp as installer
from tools.simulation_cache import private_windows_path

ROOT=Path(__file__).resolve().parents[1]
TOOLS={'list_owned_build_characters','prepare_owned_build_search','evaluate_owned_build_window'}


def private_file(path):
    account=os.environ['USERDOMAIN']+'\\'+os.environ['USERNAME']
    subprocess.run(['icacls',str(path),'/inheritance:r','/grant:r',account+':(F)'],check=True,timeout=10,
                   stdin=subprocess.DEVNULL,stdout=subprocess.DEVNULL,stderr=subprocess.DEVNULL)
    if not private_windows_path(path):raise ValueError('Private fixture config needed')


def private_dir(path):
    account=os.environ['USERDOMAIN']+'\\'+os.environ['USERNAME']
    subprocess.run(['icacls',str(path),'/inheritance:r','/grant:r',account+':(OI)(CI)F'],check=True,timeout=10,
                   stdin=subprocess.DEVNULL,stdout=subprocess.DEVNULL,stderr=subprocess.DEVNULL)
    if not private_windows_path(path):raise ValueError('Private fixture directory needed')


class OwnedBuildMcpTests(unittest.IsolatedAsyncioTestCase):
    async def test_weighted_levelling_via_stdio(self):
        from tests.test_level_talents import capture
        value=self.fixture.value
        value['captured_at']=(datetime.fromisoformat(value['captured_at'])+timedelta(seconds=1)).isoformat().replace('+00:00','Z')
        sections=capture(15,purchased={134234:4})['sections']
        sections['stats'].update(race='Orc',client_version='synthetic')
        token='ITEM_MOD_AGILITY_SHORT'
        def boots(item_id,agi):
            return dict(item_id=item_id,link=f'item:{item_id}',required_level=15,
                        equip_location='INVTYPE_FEET',native_stats={token:agi})
        value['sections']=dict(sections,equipment={'8':boots(1,2)},bags={'0':{'1':dict(boots(2,4),count=1)}})
        self.fixture.ingest(value)
        self.fixture.save_export(value)
        entry=self.entry
        async with stdio_client(StdioServerParameters(command=entry['command'],args=entry['args'],cwd=entry['cwd'],
                                 env={**os.environ,**entry['env']})) as (read,write),ClientSession(read,write) as session:
            await session.initialize()
            args=dict(stat_weights={token:3},talent_weights={'134234':2,'134230':10})
            reply=await session.call_tool('prepare_owned_build_search',args)
            self.assertFalse(reply.isError)
            result=json.loads(reply.content[0].text)
            self.assertEqual(result['gear']['gain'],6)
            self.assertEqual(result['talents']['added_definition_ids'],[134234,134230])
            self.assertEqual(result['talents']['score_gain'],12)
            self.assertFalse(result['simulation_performed'])
            self.assertNotIn('item:',reply.content[0].text)
            for bad in (dict(args,model={}),dict(args,offset='1'),dict(args,gear_choices=[]),
                        dict(stat_weights={token:True}),dict(talent_weights={'9999999':1})):
                self.assertTrue((await session.call_tool('prepare_owned_build_search',bad)).isError)

    def assert_plan_replay(self,original,replay):
        expected=deepcopy(original)
        expected['selection']['age_seconds']=replay['selection']['age_seconds']
        self.assertGreaterEqual(expected['selection']['age_seconds'],original['selection']['age_seconds'])
        self.assertEqual(replay,expected)

    def setUp(self):
        self.fixture=fixtures.OwnedBuildOptimizerTests();self.fixture.setUp();self.addCleanup(self.fixture.temp.cleanup)
        bin_dir=self.fixture.root/'bin';bin_dir.mkdir()
        reader_copy=bin_dir/Path(self.fixture.config['reader']).name
        shutil.copy2(self.fixture.config['reader'],reader_copy)
        self.fixture.config['reader']=str(reader_copy)
        self.config=self.fixture.root/'source.json'
        self.config.write_bytes((json.dumps(self.fixture.config)+'\n').encode())
        for folder in (self.fixture.root,self.fixture.store.root,bin_dir):
            private_dir(folder)
        for item in (self.config,self.fixture.database,reader_copy,self.fixture.export,*self.fixture.store.root.glob('*.json')):
            private_file(item)
        self.entry=deepcopy(installer.desired_owned_entry(ROOT)['azeroth-owned-builds'])
        self.entry['args'][self.entry['args'].index('--source')+1]=str(self.config)

    async def test_all_routes_owner_binding_native_score_and_private_errors(self):
        entry=self.entry
        async with stdio_client(StdioServerParameters(command=entry['command'],args=entry['args'],cwd=entry['cwd'],
                                 env={**os.environ,**entry['env']})) as (read,write),ClientSession(read,write) as session:
            await session.initialize();listed=await session.list_tools();self.assertEqual({t.name for t in listed.tools},TOOLS)
            async def call(name,args):
                result=await session.call_tool(name,args);self.assertFalse(result.isError,result)
                self.assertLess(len(result.model_dump_json().encode()),256*1024)
                return json.loads(result.content[0].text)
            characters=await call('list_owned_build_characters',{})
            self.assertEqual(len(characters['characters']),1)
            self.assertNotIn('account_key',json.dumps(characters));self.assertNotIn(str(self.fixture.root),json.dumps(characters))
            blocked=await call('prepare_owned_build_search',{})
            self.assertEqual(blocked['status'],'plan_only');self.assertEqual(blocked['snapshot_id'],self.fixture.identifier)
            plan_args=dict(expected_search_id=blocked['search_id'])
            self.assert_plan_replay(blocked,await call('evaluate_owned_build_window',plan_args))
            invalid=await session.call_tool('evaluate_owned_build_window',dict(plan_args,offset='1'))
            self.assertTrue(invalid.isError)
            gear=self.fixture.model['raid']['parties'][0]['players'][0]['equipment']
            request=dict(model=self.fixture.model,gear_choices=[dict(slot=0,items=[gear['items'][0],{}])])
            prepared=await call('prepare_owned_build_search',request)
            self.assertEqual(prepared['status'],'ready');self.assertEqual(prepared['total_decimal'],'2')
            args=dict(expected_search_id=prepared['search_id'],limit=2)
            result=await call('evaluate_owned_build_window',args)
            self.assertTrue(all(r['mean_dps']>0 for r in result['results']))
            warm=await call('evaluate_owned_build_window',args)
            self.assertTrue(all(r['cache_status']=='hit' for r in warm['results']))
            self.assertEqual([r['mean_dps'] for r in result['results']],[r['mean_dps'] for r in warm['results']])
            self.assertFalse(result['active_character_verified']);self.assertFalse(result['all_owned_items_covered'])
            for name,args in [('list_owned_build_characters',dict(account_key='DO_NOT_ECHO')),
                ('prepare_owned_build_search',dict(source='DO_NOT_ECHO')),
                ('prepare_owned_build_search',dict(character=dict(name='DO_NOT_ECHO',realm='Absent'))),
                ('evaluate_owned_build_window',dict(expected_search_id='0'*64,engine='DO_NOT_ECHO'))]:
                response=await session.call_tool(name,args)
                self.assertTrue(response.isError);self.assertNotIn('DO_NOT_ECHO',response.content[0].text)
                self.assertNotIn(str(self.fixture.root),response.content[0].text)

    def test_owned_registration_is_additive_and_rejects_arbitrary_servers(self):
        old=b'[mcp_servers.azeroth]\nenabled=false\ndisabled_tools=["game_action"]\n'
        entry=installer.desired_owned_entry(ROOT)
        saved,names=installer.plan_configuration(old,entry)
        self.assertEqual(names,('azeroth-owned-builds',));self.assertTrue(saved.startswith(old))
        parsed=tomllib.loads(saved.decode());self.assertEqual(parsed['mcp_servers']['azeroth'],tomllib.loads(old.decode())['mcp_servers']['azeroth'])
        self.assertEqual(set(entry['azeroth-owned-builds']['enabled_tools']),TOOLS)
        self.assertEqual(installer.plan_configuration(saved,entry),(saved,()))
        with self.assertRaises(ValueError):installer.plan_configuration(old,{'unrequested-server':entry['azeroth-owned-builds']})

    def test_unsafe_source_permissions_stop_before_tool_discovery(self):
        subprocess.run(['icacls',str(self.config),'/grant','*S-1-1-0:(R)'],check=True,timeout=10,
                       stdout=subprocess.DEVNULL,stderr=subprocess.DEVNULL)
        self.assertFalse(private_windows_path(self.config))
        result=subprocess.run([self.entry['command'],*self.entry['args']],cwd=ROOT,env={**os.environ,**self.entry['env']},
            input=b'',capture_output=True,timeout=10)
        self.assertEqual(result.returncode,1);self.assertEqual(result.stdout,b'')
        self.assertIn(b'Owned build tool unavailable',result.stderr)
        self.assertNotIn(str(self.fixture.root).encode(),result.stderr)

    @unittest.skipUnless(os.environ.get('AZEROTH_MCP_CONFIG'),'Explicit installed configuration needed')
    async def test_installed_saved_character_routes(self):
        raw=Path(os.environ['AZEROTH_MCP_CONFIG']).read_bytes();config=tomllib.loads(raw.decode())
        entry=config['mcp_servers']['azeroth-owned-builds']
        self.assertEqual(entry,installer.desired_owned_entry(ROOT)['azeroth-owned-builds'])
        async with stdio_client(StdioServerParameters(command=entry['command'],args=entry['args'],cwd=entry['cwd'],
                                 env={**os.environ,**entry['env']})) as (read,write),ClientSession(read,write) as session:
            await session.initialize();listing=await session.list_tools();self.assertEqual({t.name for t in listing.tools},TOOLS)
            reply=await session.call_tool('prepare_owned_build_search',{})
            self.assertFalse(reply.isError);default=json.loads(reply.content[0].text)
            reply=await session.call_tool('prepare_owned_build_search',dict(character=default['selection']['character']))
            self.assertFalse(reply.isError);explicit=json.loads(reply.content[0].text)
            self.assertEqual(default['snapshot_id'],explicit['snapshot_id'])
            self.assertEqual(default['selection']['selection_basis'],'saved_active_export')
            self.assertEqual(explicit['selection']['selection_basis'],'explicit_saved_character')
            self.assertFalse(default['game_execution']);self.assertFalse(default['active_character_verified'])
            self.assertEqual(default['status'],'optimised')
            self.assertEqual(default['gear'],explicit['gear'])
            self.assertEqual(default['gear']['status'],'ranked')
            self.assertGreaterEqual(default['gear']['gain'],0)
            self.assertTrue(default['objective_evaluated'])
            self.assertFalse(default['simulation_performed'])
            self.assertIn('missing_simulation_model',default['native_simulation_blockers'])
            weighted=await session.call_tool('prepare_owned_build_search',dict(stat_weights={'RESISTANCE0_NAME':1}))
            self.assertFalse(weighted.isError)
            self.assertNotEqual(json.loads(weighted.content[0].text)['search_id'],default['search_id'])
            replay=await session.call_tool('evaluate_owned_build_window',dict(expected_search_id=default['search_id']))
            self.assertFalse(replay.isError)
            self.assert_plan_replay(default,json.loads(replay.content[0].text))
            from tools.player_desk import SCENARIO
            response=await session.call_tool('prepare_owned_build_search',dict(companion=dict(scenario=SCENARIO)))
            self.assertFalse(response.isError)
            report=json.loads(response.content[0].text)
            self.assertEqual(report['snapshot_id'],default['snapshot_id'])
            self.assertEqual(report['profile']['progress']['level'],default['character_level'])
            self.assertTrue(report['route']['draft_only'])
            self.assertFalse(report['game_execution'])
            self.assertEqual(len(report['upgrades']['slots']),17)
            self.assertNotIn('account_key',response.content[0].text)
            self.assertNotIn('Player-',response.content[0].text)
            self.assertNotIn('Item-',response.content[0].text)
            if os.environ.get('AZEROTH_OWNED_MCP_EVIDENCE'):
                Path(os.environ['AZEROTH_OWNED_MCP_EVIDENCE']).write_bytes((json.dumps(dict(all_three_tools_discovered=True,
                    actual_saved_default_and_explicit_same_capture=True,observed_objective_evaluated=True,
                    live_game_test=False,private_payload_published=False))+'\n').encode())


if __name__=='__main__':unittest.main()
