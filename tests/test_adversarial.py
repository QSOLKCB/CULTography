"""CULT-009: independent analytical and metamorphic controls.

No production private helper is used to calculate expected results.
"""
import copy
from fractions import Fraction as Q
from itertools import combinations, product
import json
from pathlib import Path
import random
import unittest

from cultography.lab import execute, verify
from cultography.receipt import canonical, digest
from cultography.oracle import infer
from cultography.comparison import compare
from cultography.consistency import audit
from cultography.discourse import diffuse
from cultography.masks import adapt
from cultography.echo import investigate
from cultography.emergence import evolve

ROOT = Path(__file__).resolve().parents[1]


def fixture(name):
    return json.loads((ROOT / "experiments" / (name + ".json")).read_text())


def manual_joint(model):
    """Independent row-index formula; accumulate directly by queried assignment."""
    names = list(model["variables"])
    domains = model["variables"]
    query = model["query"]
    weights = {}
    z = mass = Q(0)
    for states in product(*(domains[v] for v in names)):
        x = dict(zip(names, states))
        w = Q(1)
        for factor in model["factors"]:
            index = 0
            for v in factor["scope"]:
                index = index * len(domains[v]) + domains[v].index(x[v])
            w *= Q(factor["weights"][index])
        z += w
        if all(x[v] == s for v, s in model.get("evidence", {}).items()):
            mass += w
            k = tuple(x[v] for v in query)
            weights[k] = weights.get(k, Q(0)) + w
    return z, mass, {k: weights.get(k, Q(0))/mass for k in
                     product(*(domains[v] for v in query))} if mass else None


def direct_energy(model, state, maps=None):
    energy = Q(0)
    for e in model["edges"]:
        pair = maps[e["id"]] if maps is not None else e
        a, b = ([sum(Q(c)*Q(x) for c, x in zip(row, state[e[side]]))
                 for row in pair[side+"_map"]] for side in ("tail", "head"))
        energy += sum((u-v)**2 for u, v in zip(a, b))/2
    return energy


class AdversarialTests(unittest.TestCase):
    def test_generated_oracle_and_tree_bp(self):
        rng = random.Random(9001)
        for trial in range(64):
            variables = {"C": ["0","1"], "A": ["z","a","m"], "B": ["0","1"]}
            scopes = [[], ["B","A"], ["C","B"], ["A"]]
            factors = [{"scope": scope, "weights": [
                str(Q(rng.randrange(1, 10), rng.randrange(1, 7)))
                for _ in product(*(variables[v] for v in scope))]}
                for scope in scopes]
            model = {"variables": variables, "factors": factors,
                     "query": list("CAB"), "evidence": {"A": "m"} if trial % 2 else {}}
            before = copy.deepcopy(model)
            z, mass, expected = manual_joint(model)
            actual = infer(model)
            self.assertEqual(Q(actual["partition"]), z)
            self.assertEqual(Q(actual["evidence_weight"]), mass)
            self.assertEqual({tuple(r["states"]): Q(r["probability"])
                              for r in actual["marginal"]}, expected)
            bp = compare(model)
            self.assertEqual(bp["propagation"]["status"], "fixed_point")
            for i, v in enumerate(model["query"]):
                for row in bp["propagation"]["beliefs"][v]:
                    self.assertEqual(Q(row["probability"]), sum(
                        p for s,p in expected.items() if s[i] == row["state"]))
            self.assertEqual(model, before)
            # A positive constant changes mass but cannot change conditional marginals.
            scaled = copy.deepcopy(model)
            scaled["factors"].append({"scope": [], "weights": ["7/3"]})
            self.assertEqual(infer(scaled)["marginal"], actual["marginal"])
            self.assertEqual(Q(infer(scaled)["partition"]), z*Q(7,3))

    def test_triangle_feasibility_boundary(self):
        # For symmetric binary pair marginals, disagreement d must be <= 2/3.
        # At d=0 or 2/3 the joint is unique; inside, parity can be perturbed.
        for d in (Q(0), Q(1,12), Q(1,3), Q(1,2), Q(7,12), Q(2,3), Q(3,4), Q(1)):
            m = fixture("consistency/parity")
            for ctx in m["contexts"]:
                ctx["probabilities"] = [str((1-d)/2),str(d/2),str(d/2),str((1-d)/2)]
            r = audit(m)
            expected = ("globally_infeasible" if d>Q(2,3) else
                        "unique" if d in (0,Q(2,3)) else "nonunique")
            self.assertTrue(r["local_compatible"])
            self.assertEqual(r["status"], expected, str(d))
            for witness in r["witnesses"]:
                self.assertEqual(sum(Q(row["probability"]) for row in witness), 1)
                for ctx in m["contexts"]:
                    indices = [r["variables"].index(v) for v in ctx["scope"]]
                    for local,p in zip(product("01", repeat=2),ctx["probabilities"]):
                        self.assertEqual(sum(Q(row["probability"]) for row in witness
                            if tuple(row["states"][i] for i in indices)==local),Q(p))

    def test_direct_energy_and_pinned_state(self):
        for family, runner in (("discourse", diffuse), ("masks", adapt)):
            for path in sorted((ROOT/"experiments"/family).glob("*.json")):
                model = json.loads(path.read_text())
                result = runner(model)
                for h in result["history"]:
                    self.assertEqual(Q(h["energy"]),
                                     direct_energy(model,h["opinions"],h.get("maps")))
                    for v in model.get("pinned",[]):
                        self.assertEqual(list(map(Q,h["opinions"][v])),
                                         list(map(Q,model["vertices"][v])))
                    if family=="masks":
                        cost = Q(model.get("regularization",0))*Q(h["map_drift_squared"])/2
                        self.assertEqual(Q(h["objective"]), Q(h["energy"])+cost)
                        for edge in model["edges"]:
                            for side in ("tail","head"):
                                if not edge.get("adapt_"+side, True) or not Q(model["map_step"]):
                                    self.assertEqual([[Q(v) for v in row] for row in h["maps"][edge["id"]][side+"_map"]],
                                                     [[Q(v) for v in row] for row in edge[side+"_map"]])

    def test_scalar_holonomy_closed_walk(self):
        for name in ("flat-cycle","signed-cycle"):
            model=fixture("echo/"+name)
            r=investigate(model)
            edges={e["id"]:e for e in model["edges"]}
            for comp in r["components"]:
                for cycle in comp["cycles"]:
                    value=Q(1)
                    node=comp["root"]
                    for hop in cycle["walk"]:
                        e=edges[hop["edge"]]
                        forward=hop["direction"]==1
                        start,end=(e["tail"],e["head"]) if forward else (e["head"],e["tail"])
                        self.assertEqual(node,start)
                        node=end
                        ratio=Q(e["tail_map"][0][0])/Q(e["head_map"][0][0])
                        value*=ratio if forward else 1/ratio
                    self.assertEqual(node,comp["root"])
                    self.assertEqual(Q(cycle["transport"][0][0]),value)

    def test_evidence_path_enumeration(self):
        for name in ("diamond","single-source-ring","counterevidence","shared-id","independent-sources"):
            m=fixture("echo/"+name)
            r=investigate(m)
            # Enumerate individual walks instead of aggregating packet counts.
            paths=[(event["id"],[v]) for event in m["events"] for v in event["seeds"]]
            counts={(v,e["id"]):0 for v in m["nodes"] for e in m["events"]}
            for h in r["history"]:
                for eid,path in paths:
                    counts[path[-1],eid]+=1
                for v,row in h["nodes"].items():
                    for e in m["events"]:
                        self.assertEqual(row["counts"][e["id"]],counts[v,e["id"]])
                    odds=Q(m["nodes"][v])
                    for e in m["events"]:
                        if counts[v,e["id"]]:
                            odds*=Q(e["likelihood_ratio"])
                    self.assertEqual(Q(row["deduplicated_posterior"]), odds/(1+odds))
                paths=[(eid,path+[b]) for eid,path in paths
                       for a,b in m["links"] if a==path[-1]]

    def test_population_reachability_and_pair_variance(self):
        for name in ("fragmentation","formation","reconnection","masked-agreement","oscillation"):
            m=fixture("emergence/"+name)
            for h in evolve(m)["history"]:
                names=list(m["agents"])
                for v in names:
                    reachable={v}
                    while True:
                        expanded=reachable|{b for a,b in h["edges"] if a in reachable}|{a for a,b in h["edges"] if b in reachable}
                        if expanded==reachable:
                            break
                        reachable=expanded
                    self.assertIn(sorted(reachable),h["components"])
                for field in ("private","public"):
                    values=[Q(h[field][v]) for v in names]
                    variance=sum((a-b)**2 for a,b in combinations(values,2))/len(values)**2
                    self.assertEqual(Q(h[field+"_variance"]["total"]),variance)

    def test_pinned_legacy_receipts_and_rehashed_tampering(self):
        controls = [
            ("run","correlated-pair","62246fb3c9f1b25aaabc346e778477e461e53a26f8c5346b42c1351df0e212b6"),
            ("propagate","correlated-pair","b38cfcab9e461d223999743e6bd6c820381853308f28e2da157468c8b5aae27e"),
            ("discourse","discourse/consensus","3d04f718037a1dc9463336953541ccecfc456c08a87881c2dc4a5b5609315f5e"),
            ("audit","consistency/parity","fb23efb3a96cb63b2ee865a51ee82f28a3fa7b8457e91dbd2019e935728de23b"),
            ("masks","masks/expression-reversal","45a8259741e9c502f3280a8c544eae52b9ec0872706ec31439caed3def7b22a2"),
            ("echo","echo/signed-cycle","74843f992d02a22e2bc85058620debfbf42c8ac4a336d5512ec07f6fc6ab0280"),
            ("emerge","emergence/fragmentation","c6023d5afd6783889d4280ee9b10135c2fc456453eb836f58c0d77b8022a267d"),
        ]
        for command,name,sha in controls:
            r=execute(command,fixture(name))
            self.assertEqual(r["sha256"],sha)
            self.assertTrue(verify(json.loads(canonical(r))))
            for key,value in (("result",{}),("engine","9.9.9"),("schema","unknown")):
                changed=copy.deepcopy(r)
                changed["payload"][key]=value
                changed["sha256"]=digest(changed["payload"])
                self.assertFalse(verify(changed),(command,key))
