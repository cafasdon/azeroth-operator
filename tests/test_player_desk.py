import unittest
from unittest.mock import patch
from pathlib import Path
from tools import player_desk as desk
from tests.test_desk_models import js


class TrackedItemsTests(unittest.TestCase):
    def test_actor_scope_survives_level_and_build_changes(self):
        snapshot=dict(character=dict(name='Pilot',realm='Home'),client=dict(family='forever',variant='live',build=1),
                      sections=dict(stats={'class':'MAGE','level':12},
                                    equipment={'1':dict(item_id=9,guid='private')},
                                    bag_capacity={'1':dict(equipped_item=dict(item_id=11,inventory_slot=20))},
                                    bags={'0':{'3':dict(item_id=10,link='private')}}))
        inv=desk.tracked_inventory(snapshot,'owner')
        self.assertEqual(inv['equipped'],[dict(slot=1,id=9)])
        self.assertEqual(inv['containers'],[dict(bag=1,id=11)])
        self.assertEqual(inv['bags'],[dict(bag=0,slot=3,id=10)])
        self.assertNotIn('private',str(inv))
        snapshot['sections']['stats']['level']=13
        snapshot['client']['build']=2
        del snapshot['sections']['bags']
        changed=desk.tracked_inventory(snapshot,'owner')
        self.assertNotIn('bags',changed)
        self.assertEqual(inv['scope'],changed['scope'])
        self.assertNotEqual(inv['scope'],desk.tracked_inventory(snapshot,'other')['scope'])
        snapshot['character']['realm']='Away'
        self.assertNotEqual(inv['scope'],desk.tracked_inventory(snapshot,'owner')['scope'])

    def test_bank_coverage_and_ownership(self):
        snapshot=dict(character=dict(name='Pilot',realm='Home'),client=dict(family='forever',variant='live'),
                      sections=dict(stats={'class':'MAGE'},bags={},equipment={}))
        self.assertNotIn('character_bank',desk.tracked_inventory(snapshot,'owner'))
        snapshot['sections'].update(character_bank={'7':{'2':dict(item_id=42,count=5,link='private')}},
                                    account_bank={'8':{'1':dict(item_id=43,count=3)}})
        inventory=desk.tracked_inventory(snapshot,'owner')
        self.assertEqual(inventory['character_bank'],[dict(container=7,slot=2,id=42,count=5)])
        result=js('readTargets','loadTargets',"""[targetStatus(42,d),targetStatus(43,d),
            [...bankRows(d,new Set(['account_bank'])).keys()],
            trackedOptions([42,43],{gear:[{slot:1,options:[{id:42},{id:43}]}]},d)]""",inventory)
        self.assertTrue(result[0]['found'])
        self.assertIn('container 7, slot 2',result[0]['label'])
        self.assertEqual(result[1],dict(found=False,label='Shared stock recorded'))
        self.assertEqual(result[2:],[ [43], [dict(slot=1,options=[dict(id=43)])] ])

    def test_storage_accepts_bounded_item_ids_only(self):
        result=js('readTargets','loadTargets','d.map(readTargets)',
                  ['[1,1,2,0,-5,3.2,4294967295,4294967296,true,null,"9"]','bad','{}',str(list(range(129)))])
        self.assertEqual(result,[[1,2,4294967295],[],[],[]])

    def test_observations_and_pool(self):
        result=js('readTargets','loadTargets','''(()=>{
            globalThis.names=['','Head'];
            const inv={containers:[{bag:2,id:7}],equipped:[{id:1,slot:1}],bags:[{id:2,bag:0,slot:4}]};
            const gear=[{slot:1,options:[{id:1},{id:2},{id:3},{id:4}]}];
            const crafted=[{slot:1,options:[{id:3},{id:5}]}];
            return [targetStatus(7,inv).label,targetStatus(1,inv).label,targetStatus(2,inv).label,targetStatus(3,{}).label,
                    trackedOptions([1,2,3,5],{gear,crafted},inv)]
        })()''',{})
        self.assertEqual(result,['Equipped bag 2','Equipped · Head','Bag 0 · slot 4','Inventory incomplete',
                                 [dict(slot=1,options=[dict(id=3),dict(id=5)])]])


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
