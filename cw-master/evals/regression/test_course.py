import copy, json, unittest, subprocess, sys
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/"scripts"))
import course_review as cr
def row(name="one"):
    return dict(term="S1",course="EX1",task=name,status="graded",rubric="R1",marker="T1",kind="report",
                grades=[dict(item="analysis",max=20,estimate=16,actual=14,comparable=True,source="rubric",estimate_version="A",actual_version="A")])
def calc(*rows,**kw):
    return cr.summarize({"assignments":list(rows)},**kw)
class TestIndex(unittest.TestCase):
    def test_unpaired(self):
        x=row()
        x["grades"][0]["actual"]=None
        self.assertEqual(calc(x)["excluded_grade_pairs"],{"unpaired":1})
        x["grades"][0]["actual"]=0
        self.assertEqual(calc(x)["comparisons"][0]["mean_bias_pp"],"80.00")
    def test_bias(self):
        a,b=row(),row('two')
        b["grades"][0].update(estimate=13)
        self.assertEqual(calc(a,b)["comparisons"][0]["mean_bias_pp"],"2.50")
        self.assertEqual(calc(a,b)["comparisons"][0]["mean_absolute_error_pp"],"7.50")
    def test_mismatch(self):
        for changes in (dict(estimate_version="B"),dict(comparable=False)):
            x=row()
            x["grades"][0].update(changes)
            self.assertFalse(calc(x)["comparisons"])
        x=row()
        del x["marker"]
        self.assertFalse(calc(x)["comparisons"])
    def test_scope(self):
        a,b=row(),row('two')
        b["course"]="other"
        self.assertEqual(len(calc(a,b)["comparisons"]),2)
        self.assertEqual(len(calc(a,b,course="other")["assignments"]),1)
        self.assertEqual(calc(a,b,term="no")["assignments"],[])
    def test_bad_input(self):
        with self.assertRaises(ValueError): calc(row(),row())
        for v in (21,True,-1,"16"):
            x=row()
            x["grades"][0]["estimate"]=v
            with self.assertRaises(ValueError): calc(x)
    def test_unverified_closure(self):
        x=row()
        x["feedback"]=[dict(id="F01",state="verified")]
        with self.assertRaises(ValueError): calc(x)
        x["feedback"][0].update(proof="checked",location="p2")
        x["feedback"].append(dict(id="F02",state="pending"))
        self.assertEqual(calc(x)["assignments"][0]["unresolved_feedback"],["F02"])
    def test_cli(self):
        for inp,rc in [(b'{"assignments":[]}',0),(b'{"assignments":[],"assignments":[]}',2)]:
            proc=subprocess.run([sys.executable,cr.__file__,"-"],input=inp,capture_output=True)
            self.assertEqual(proc.returncode,rc)
            self.assertIsInstance(json.loads(proc.stdout),dict)
