import unittest
from tools.level_gear import optimise


AGI = 'ITEM_MOD_AGILITY_SHORT'
STR = 'ITEM_MOD_STRENGTH_SHORT'


def item(number, kind, value, required=1, **extra):
    return dict(item_id=number, equip_location='INVTYPE_'+kind,
                native_stats={AGI:value}, required_level=required, **extra), 1


def worn(slot):
    return 'equipment', None, str(slot)


def spare(slot):
    return 'bags', '0', str(slot)


class LevelGearTests(unittest.TestCase):
    def test_every_level_uses_actual_requirements(self):
        for level in range(1,61):
            with self.subTest(level=level):
                raw={worn(8):item(1,'FEET',1),spare(1):item(2,'FEET',3,level),
                     spare(2):item(3,'FEET',99,level+1),spare(3):item(4,'FEET',100,None)}
                result=optimise(raw,level,{AGI:2})
                self.assertEqual(result['gain'],4)
                self.assertEqual(result['changes'][0]['after']['item_id'],2)
                self.assertEqual(result['excluded_locations'],{'above_level':1,'unknown_required_level':1})

    def test_pair_uses_each_copy_once_and_preserves_ties(self):
        raw={worn(11):item(1,'FINGER',2),worn(12):item(1,'FINGER',2),
             spare(1):item(2,'FINGER',3),spare(2):item(2,'FINGER',4)}
        r=optimise(raw,22,{AGI:1})
        self.assertEqual(r['gain'],3)
        self.assertEqual(len(r['changes']),2)
        raw['character_bank','1','3']=item(3,'FINGER',3)
        self.assertEqual(optimise(raw,22,{AGI:1})['gain'],3)
        self.assertEqual(optimise({worn(8):item(1,'FEET',2),spare(1):item(2,'FEET',2)},3)['changes'],[])

    def test_unique_flag_blocks_same_item_id_in_both_paired_slots(self):
        raw={worn(11):item(1,'FINGER',2),worn(12):item(1,'FINGER',2),
             spare(1):item(2,'FINGER',3),spare(2):item(2,'FINGER',4)}
        r=optimise(raw,22,{AGI:1},unique={2})
        self.assertEqual(r['gain'],2)
        self.assertEqual(len(r['changes']),1)
        sp='ITEM_MOD_SPELL_POWER_SHORT'
        raw_sp={worn(8):(dict(item_id=10,equip_location='INVTYPE_FEET',
                              native_stats={'ITEM_MOD_SPELL_DAMAGE_DONE_SHORT':5},required_level=1),1),
                spare(1):(dict(item_id=11,equip_location='INVTYPE_FEET',
                               native_stats={sp:8},required_level=1),1)}
        self.assertEqual(optimise(raw_sp,20,{sp:1})['gain'],3)
        raw_only_sd={worn(8):(dict(item_id=10,equip_location='INVTYPE_FEET',
                                   native_stats={'ITEM_MOD_SPELL_DAMAGE_DONE_SHORT':5},required_level=1),1),
                     spare(1):(dict(item_id=11,equip_location='INVTYPE_FEET',
                                    native_stats={'ITEM_MOD_SPELL_DAMAGE_DONE_SHORT':9},required_level=1),1)}
        only_sd=optimise(raw_only_sd,20,{sp:1})
        self.assertEqual((only_sd['status'],only_sd['gain'],only_sd['unweighted_stat_count']),('ranked',4,0))

    def test_two_hands_or_main_and_shield(self):
        raw={worn(16):item(1,'WEAPON',2),worn(17):item(2,'SHIELD',5),
             spare(1):item(3,'2HWEAPON',6)}
        self.assertEqual(optimise(raw,20)['gain'],0)
        raw[spare(1)]=item(3,'2HWEAPON',8)
        r=optimise(raw,20)
        self.assertEqual(r['gain'],10)
        self.assertIsNone(r['changes'][1]['after'])
        raw={worn(16):item(1,'2HWEAPON',8),spare(1):item(2,'WEAPON',6),spare(2):item(3,'SHIELD',5)}
        self.assertEqual(optimise(raw,20)['gain'],30)

    def test_missing_stats_and_ambiguous_copies(self):
        raw={worn(8):item(1,'FEET',5),spare(1):item(2,'FEET',10)}
        del raw[worn(8)][0]['native_stats']
        self.assertEqual(optimise(raw,12)['status'],'no_matching_stats')
        raw[worn(8)][0]['native_stats']={}
        self.assertEqual(optimise(raw,12,{AGI:1})['gain'],10)
        raw={spare(1):item(1,'HEAD',5,guid='a'),spare(2):item(2,'HEAD',5,guid='a'),
             spare(3):(item(3,'HEAD',6)[0],None)}
        self.assertEqual(optimise(raw,10)['excluded_locations'],{'ambiguous_copy':3})

    def test_observed_dual_wield_allows_offhand_and_relocation(self):
        raw={worn(16):item(1,'WEAPON',10),worn(17):item(2,'WEAPON',1),spare(1):item(3,'WEAPON',8)}
        self.assertEqual(optimise(raw,20,{AGI:1})['gain'],7)
        raw[spare(1)]=item(3,'WEAPON',12)
        self.assertEqual(optimise(raw,20,{AGI:1})['selected_score'],22)
        del raw[worn(17)]
        self.assertEqual(optimise(raw,20,{AGI:1})['selected_score'],12)

    def test_coverage_precedes_pruning_and_unknown_values_stay_visible(self):
        raw={spare(i):item(i,'FEET',-2) for i in (1,2,3)}
        for i in (1,2):
            raw[spare(i)][0]['native_stats']={STR:4}
        result=optimise(raw,20,{AGI:1})
        self.assertEqual(result['observed_weighted_stats'],[AGI])
        self.assertEqual(result['comparisons'][0]['candidate'][0]['observed_values'],[None])
        self.assertEqual(result['gain'],0)

    def test_weights_and_invalid_inputs(self):
        raw={worn(8):item(1,'FEET',5),spare(1):item(2,'FEET',1)}
        raw[spare(1)][0]['native_stats'][STR]=3
        self.assertEqual(optimise(raw,22)['gain'],0)
        self.assertEqual(optimise(raw,22,{STR:2})['gain'],6)
        for w in ({},{'x':2},{AGI:True},{AGI:0},{AGI:10001}):
            with self.assertRaises(ValueError):
                optimise(raw,22,w)
        for level in (0,True,61,1.0):
            with self.assertRaises(ValueError):
                optimise(raw,level)
