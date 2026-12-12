import copy
import hashlib
import json
import sys
import tempfile
import unittest
from pathlib import Path

root=Path(__file__).resolve().parent.parent
for module in ("ma-project","ma-memory","ma-evaluate"):
    sys.path.insert(0,str(root/"skills"/module/"scripts"))
import board
import recall
import metrics
from datetime import date

class Snapshot(unittest.TestCase):
    def setUp(self):
        self.board=json.loads((root/"skills/ma-project/assets/example-board.json").read_text())
        self.a,self.b,self.c,self.d=self.board["tasks"]

    def inspect(self):
        return board.inspect(self.board)

    def test_partial(self):
        output=self.inspect()
        self.assertEqual(output["candidate_batch"],["C"])
        self.assertEqual(output["tasks"]["A"]["recorded_review"],"partial")
        self.assertEqual(output["tasks"]["B"]["recorded_review"],"failed")

    def test_gate(self):
        self.a["gates"]=["accuracy"]
        self.assertEqual(self.inspect()["candidate_batch"],[])

    def test_dependency_pins(self):
        edge=self.c["deps"][0]
        edge.update(contract_revision="c1",run_id="A1")
        self.assertEqual(self.inspect()["candidate_batch"],["C"])
        for key, old in [("contract_revision","c0"),("run_id","old")]:
            current=self.a[key]
            self.a[key]=self.a["review"][key]=old
            self.assertEqual(self.inspect()["candidate_batch"],[])
            self.a[key]=self.a["review"][key]=current

    def test_unknown_edge_key(self):
        self.c["deps"][0]["run"]="obsolete"
        with self.assertRaises(ValueError):
            self.inspect()

    def test_blank_pin(self):
        self.c["deps"][0]["contract_revision"]=""
        with self.assertRaises(ValueError):
            self.inspect()

    def test_stale(self):
        for key in ("contract_revision","artifact","run_id"):
            old=self.a["review"][key]
            self.a["review"][key]="obsolete"
            self.assertEqual(self.inspect()["candidate_batch"],[])
            self.a["review"][key]=old

    def test_independent(self):
        self.a["verifier"]=self.a["owner"]
        self.a["review"]["by"]=self.a["owner"]
        self.assertEqual(self.inspect()["candidate_batch"],[])

    def test_approver(self):
        self.a["review"]["by"]="someone"
        self.assertEqual(self.inspect()["candidate_batch"],[])

    def test_outdated_consumer(self):
        self.c.update(phase="submitted",run_id="C1",artifact="client-v1")
        self.c["review"]=dict(by="qa",run_id="C1",artifact="client-v1",contract_revision="c1",
                              items={"parse":{"verdict":"verified","evidence":"E4"}})
        self.d["deps"]=self.d["deps"][2:]
        self.assertEqual(self.inspect()["candidate_batch"],["D"])
        self.a["artifact"]="api-v3"
        self.assertEqual(self.inspect()["candidate_batch"],[])
        self.assertFalse(self.inspect()["tasks"]["C"]["usable_checks"])

    def test_duplicate(self):
        self.board["tasks"].append(self.a)
        with self.assertRaises(ValueError):
            self.inspect()

    def test_cycle(self):
        self.a["deps"]=[dict(task="C",artifact="client-v1",checks=["parse"])]
        with self.assertRaises(ValueError):
            self.inspect()

    def test_unknown_dep(self):
        self.c["deps"][0]["task"]="ZZ"
        with self.assertRaises(ValueError):
            self.inspect()

    def test_evidence(self):
        self.a["review"]["items"]["schema"]["evidence"]=""
        with self.assertRaises(ValueError):
            self.inspect()

    def test_write_collision(self):
        self.d["deps"]=[]
        self.d["writes"]=self.c["writes"]
        self.assertEqual(self.inspect()["candidate_batch"],["C"])
        self.c.update(phase="running",run_id="C1")
        self.d.update(phase="running",run_id="D1")
        self.assertEqual(self.inspect()["write_conflicts"],["client"])

    def test_slots(self):
        self.board["free_slots"]=0
        self.assertEqual(self.inspect()["candidate_batch"],[])

    def test_reserve(self):
        self.board["reserved_writes"]=["client"]
        self.assertEqual(self.inspect()["candidate_batch"],[])

class Memory(unittest.TestCase):
    path=root/"skills/ma-memory/assets/example-memory.jsonl"
    def get(self, path=path,project="demo",version="export-v2",when="2026-12-13"):
        return recall.lookup(path,project,version,date.fromisoformat(when),{"零值"},5)

    def test_revocation(self):
        self.assertEqual({k:[r["id"] for r in v] for k,v in self.get().items()},
                         {"relevant":["K1"],"hypotheses":["K2"],"recheck":["K3"]})

    def test_project(self):
        self.assertFalse(any(self.get(project="unrelated").values()))

    def test_version(self):
        self.assertFalse(self.get(version="export-v3")["relevant"])

    def test_expiry(self):
        self.assertFalse(self.get(when="2027-03-01")["relevant"])

    def test_conflict(self):
        with tempfile.TemporaryDirectory() as tmp:
            path=Path(tmp)/"data.jsonl"
            row=json.loads(self.path.read_text().splitlines()[0])
            row["status"]="retired"
            path.write_text(self.path.read_text().strip()+chr(10)+json.dumps(row))
            with self.assertRaises(ValueError):
                self.get(path)

class Cohort(unittest.TestCase):
    def setUp(self):
        self.batch=json.loads((root/"skills/ma-evaluate/assets/example-cohort.json").read_text())
        self.a,self.b,self.c=self.batch["tasks"]

    def test_counts(self):
        results=metrics.summarize(self.batch)
        self.assertEqual(results["first_pass"]["ratio"],.5)
        self.assertEqual(results["on_time"]["ratio"],1/3)
        self.assertEqual(results["accepted"],2)
        self.assertEqual(results["costs"]["tokens"]["per_accepted"],2000)
        self.assertIsNone(results["costs"]["fee"]["per_accepted"])

    def test_duplicate(self):
        self.batch["tasks"].append(self.a)
        with self.assertRaises(ValueError):
            metrics.summarize(self.batch)

    def test_zero(self):
        self.batch["tasks"]=[]
        results=metrics.summarize(self.batch)
        self.assertIsNone(results["first_pass"]["ratio"])
        self.assertIsNone(results["costs"]["fee"]["per_accepted"])

    def test_missing(self):
        self.b["intervention"]=None
        self.assertIsNone(metrics.summarize(self.batch)["intervention"]["ratio"])

    def test_revoke(self):
        self.a["reviews"].append(dict(at="2026-12-08T01:00:00Z",verdict="failed"))
        data=metrics.summarize(self.batch)
        self.assertEqual(data["accepted"],1)
        self.assertEqual(data["on_time"]["n"],0)

    def test_baddate(self):
        self.c["started"]="2026-12-13T10:00:00"
        with self.assertRaises(ValueError):
            metrics.summarize(self.batch)

    def test_cost(self):
        self.a["tokens"]=-100
        with self.assertRaises(ValueError):
            metrics.summarize(self.batch)

if __name__=="__main__":
    unittest.main()
