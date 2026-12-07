import sys, unittest, subprocess, json
from pathlib import Path
root=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(root/'scripts'))
import bench_score as bs
def group(c="pass",flag=True):
    return {"cases":{"C01":c},"triggers":{"T01":flag}}

class TestEval(unittest.TestCase):
    def test_baseline(self):
        self.key=bs.load(root/"evals"/"key.json")
        data=bs.load(root/"evals"/"cases.json")
        for k,v in self.key.items():
            self.assertEqual(set(v),{z["id"] for z in data[k]})
            self.assertEqual(len(v),len(data[k]))
        out=bs.score(dict(old=group("partial",False),new=group()),self.key)
        self.assertEqual(out["paired_cases"]["improved"],["C01"])
        self.assertEqual(out["old"]["false_negative"],["T01"])
        self.assertEqual(set(out["not_tested"]["cases"]),set(self.key["cases"])-{"C01"})
    def test_invalid(self):
        k=bs.load(root/"evals"/"key.json")
        for bad in (group("OK"),group(flag=1),{"cases":{},"triggers":{}},{"cases":{"X":"pass"},"triggers":{}}):
            with self.assertRaises(ValueError):
                bs.score(dict(old=group(),new=bad),k)
    def test_regression(self):
        k=bs.load(root/"evals"/"key.json")
        res=bs.score(dict(old=group(),new=group("fail")),k)
        self.assertEqual(res["paired_cases"]["regressed"],["C01"])
