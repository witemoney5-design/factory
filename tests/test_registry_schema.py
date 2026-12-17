"""Registry metadata: 270 skills, schema, unique ids, agent cross references, dependencies (T-051)."""
import json, unittest
from pathlib import Path
from skills import registry as R

ROOT = Path(__file__).resolve().parent.parent


class Schema(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        R.clear_cache()
        cls.skills = R.load_all()
        cls.agents = {a["id"]: a for a in R.agents()}

    def test_count_and_ids(self):
        ids = [s["id"] for s in self.skills]
        self.assertEqual(len(ids), 270)
        self.assertEqual(len(set(ids)), 270)
        self.assertEqual(ids, [f"S{n:03d}" for n in range(1, 271)])
        self.assertEqual(len({s["slug"] for s in self.skills}), 270)

    def test_fifteen_departments_of_expected_size(self):
        sizes = {}
        for s in self.skills:
            sizes[s["department"]] = sizes.get(s["department"], 0) + 1
        self.assertEqual(sorted(sizes), sorted(R.DEPARTMENT_FOLDERS))
        self.assertTrue(all(v == 18 for v in sizes.values()), sizes)
        for f in R.DEPARTMENT_FOLDERS:
            self.assertTrue((ROOT / "skills" / f / "skills.json").exists())

    def test_every_skill_has_all_fields(self):
        for s in self.skills:
            for k in R.REQUIRED:
                self.assertIn(k, s, f"{s['id']} lacks {k}")
            self.assertRegex(s["id"], r"^S\d{3}$")
            self.assertIn(s["status"], R.STATUSES)
            self.assertTrue(1 <= s["phase"] <= 8)
            self.assertTrue(s["agents"] and s["procedure"] and s["quality_standards"] and s["error_handling"] and s["recovery"])
            self.assertIn(s["resources"]["model_tier"], R.TIERS)
            self.assertIn(s["resources"]["pool"], R.POOLS)
            for k in ("cpu", "ram_gb", "gpu", "heavy_lock"):
                self.assertIn(k, s["resources"])
            self.assertIsInstance(s["permissions"], list)
            if s["implementation"]:
                self.assertRegex(s["implementation"], r"^(py|file|glob|handler):")

    def test_owner_names_and_numbers_exact(self):
        by = {s["id"]: s["name"] for s in self.skills}
        self.assertEqual(by["S001"], "Channel Architecture")
        self.assertEqual(by["S109"], "Image Generation")
        self.assertEqual(by["S199"], "YouTube API Integration")
        self.assertEqual(by["S270"], "Autonomous Operational Governance")

    def test_validate_has_no_errors(self):
        errors, _ = R.validate()
        self.assertEqual(errors, [])

    def test_agents_counts_and_cross_references(self):
        groups = {}
        for a in self.agents.values():
            groups[a["group"]] = groups.get(a["group"], 0) + 1
        self.assertEqual(groups, {"mandatory": 25, "growth": 17, "business": 7, "universe": 10})
        self.assertIn("community-manager", self.agents)           # merged duplicate
        self.assertEqual(sum(1 for a in self.agents.values() if "COMMUNITY" in a["name"]), 1)
        by = {s["id"]: s for s in self.skills}
        for aid, a in self.agents.items():
            self.assertTrue(a["skills"], f"{aid} has no skills")
            self.assertTrue(a["mission"] and a["triggers"] and a["worker_pools"])
            self.assertIn(a["model_tier"], R.TIERS)
            self.assertIsInstance(a["backed_by_code"], bool)
            for p in a["worker_pools"]:
                self.assertIn(p, R.POOLS)
            for sid in a["skills"]:
                self.assertIn(aid, by[sid]["agents"])
        for s in self.skills:
            for aid in s["agents"]:
                self.assertIn(s["id"], self.agents[aid]["skills"])

    def test_dependencies_exist_and_are_acyclic(self):
        ids = {s["id"] for s in self.skills}
        graph = {s["id"]: s["dependencies"] for s in self.skills}
        for sid, deps in graph.items():
            self.assertNotIn(sid, deps)
            self.assertTrue(set(deps) <= ids, sid)
        self.assertIsNone(R.find_cycle(graph))
        self.assertIsNotNone(R.find_cycle({"A": ["B"], "B": ["A"]}))   # the detector works

    def test_routing_covers_every_skill(self):
        r = R.routing()
        self.assertEqual(set(r["skills"]), {s["id"] for s in self.skills})
        self.assertIn("T-012", r["hosted_tiers_need"])
        for s in self.skills:
            self.assertEqual(r["skills"][s["id"]]["tier"], s["resources"]["model_tier"])
        deterministic = r["counts"]["deterministic"]
        self.assertGreater(deterministic, r["counts"]["large-hosted-model"])   # deterministic code preferred

    def test_task_kinds_resolve(self):
        self.assertIn("S127", R.for_task("render.scene"))
        self.assertIn("S055", R.for_task("story.write", with_deps=True))
        self.assertTrue(R.for_task("render"))                      # prefix: every render.* kind


if __name__ == "__main__":
    unittest.main()
