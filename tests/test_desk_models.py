"""Compare the offline JS calculations with the pinned Python reference."""
import hashlib
import json
import subprocess
import unittest

from tools import player_desk as desk, talent_builds, companion_sim


def js(start, end, expression, payload, *, extra=()):
    text = desk.TEMPLATE.read_text(encoding='utf-8')
    script = '\n'.join(text[text.index('function '+a):text.index('function '+b)]
                       for a,b in [(start,end),*extra])
    # Send source on stdin, beyond the Windows command-line length limit.
    script += "\nconst d=JSON.parse("+json.dumps(json.dumps(payload))+");console.log(JSON.stringify("+expression+"));"
    return json.loads(subprocess.run(['node','-'],input=script.encode(),
                                     stdout=subprocess.PIPE,timeout=10,check=True).stdout)


class DeskModels(unittest.TestCase):
    def test_complete_dashboard_script_parses(self):
        text=desk.TEMPLATE.read_text(encoding='utf-8')
        script=text.split('<script>',1)[1].split('</script>',1)[0]
        subprocess.run(['node','--check','-'],input=script.encode(),check=True,timeout=10)

    def test_trials_and_delay(self):
        rows=[dict(item_id=1,speed=1.4,low=12,high=25),dict(item_id=2,speed=2,low=10,high=10)]
        for miss,crit in [(0,0),(5,20),(0,100),(100,0)]:
            f=dict(desk.SCENARIO,duration_seconds=7,attack_power=140,miss_percent=miss,crit_percent=crit,
                   mitigation_percent=25)
            for delay in (0,3):
                result=js('predict','sim','predict(d.rows,d.f)',
                          dict(rows=rows,f=dict(f,delay=delay,duration_seconds=7+delay)))
                expected=companion_sim.simulate(rows,f)['results']
                for a,b in zip(result,expected):
                    self.assertEqual(a['swings'],b['swings'])
                    for k in ('expected_dps','expected_delta_dps'):
                        self.assertAlmostEqual(a[k],b[k]*7/(7+delay))
                if miss+crit in (0,100):
                    self.assertAlmostEqual(result[1]['deviation'],0)

    def test_resume_paths_only_after_exact_legal_prefix(self):
        trees=talent_builds.rules()['classes']['shaman']
        t=dict(points_spent=0,rules_sha256=talent_builds.RULES_SHA256,
               trees=[dict(nodes=[dict(n,rank=0) for n in tree]) for tree in trees])
        result=js('talentState','talents(',"""(()=>{
            const [a,b,c]=d.trees[0].nodes.map(n=>n.definition_id);
            const code=talentPathCode(d,[a,a,b],'SHAMAN');
            const resume=(steps,raw=code)=>resumeTalentPath({...d,points_spent:steps.length,
                trees:talentState(d,steps)},raw,'SHAMAN');
            return [resume([a]),resume([a,a,b]),resume([b]),resume([a,b]),resume([a,a,b,b]),
                resume([],code+'x'),resume([],code.replace('SHAMAN','MAGE')),
                resume([],talentPathCode(d,[c],'SHAMAN')),resume([],talentPathCode(d,Array(6).fill(a),'SHAMAN')),
                resume([],code.replace(';010102;',';00;')),resume([],code.replace(';000',';001'))]
        })()""",t)
        self.assertEqual(result[0],dict(done=1,total=3,steps=[134234,134233]))
        self.assertEqual(result[1],dict(done=3,total=3,steps=[]))
        self.assertTrue(all(row['mismatch'] for row in result[2:5]))
        self.assertEqual(result[5:],[None]*6)

    def test_talent_paths(self):
        raw=desk.LABELS.read_bytes()
        self.assertEqual(hashlib.sha256(raw).hexdigest(),desk.LABEL_SHA)
        labels=json.loads(raw)
        rules=talent_builds.rules()
        for name,trees in rules['classes'].items():
            self.assertEqual(len(trees),len(labels[name]))
            for i,tree in enumerate(trees):
                self.assertEqual({str(n['definition_id']) for n in tree},set(labels[name][i]['labels']))
            payload=dict(points_spent=0,trees=[dict(nodes=[dict(n,rank=0) for n in tree]) for tree in trees])
            paths=js('talentState','talents',"""[0,1,2].map(i=>{
                let steps=[],path=[];
                for(let n=0;n<=51;n++){
                    const trees=talentState(d,steps);
                    const free=trees.flatMap(t=>t.nodes).filter(r=>!r.lock);
                    path.push([trees.map(t=>t.nodes.map(r=>r.rank).join('')).join('-'),free.length]);
                    if(!free.length)break;
                    steps.push((trees[i].nodes.find(r=>!r.lock)||free[0]).definition_id);
                }
                return path})""",payload)
            for path in paths:
                self.assertEqual(len(path),52)
                self.assertEqual(path[-1][1],0)
                for spent,(value,_) in enumerate(path):
                    result=talent_builds.validate(name,spent+9,value,rules)
                    self.assertTrue(result['valid'],(name,spent,result['violations']))
                    self.assertEqual(result['points_spent'],spent)
