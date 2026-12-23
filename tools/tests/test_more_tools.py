"""Tests for the six planning and control tools.

Run from the repository root:
    python -m unittest discover -s tools/tests -v
"""
import datetime as dt
import importlib.util
import json
import os
import sys
import tempfile
import unittest

TOOLS = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, TOOLS)


def load(folder, name):
    spec = importlib.util.spec_from_file_location(name, os.path.join(TOOLS, folder, name + ".py"))
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


ev = load("earned-value", "earned_value")
cap = load("capacity-planner", "capacity_planner")
dep = load("dependency-map", "dependency_map")
est = load("estimate-calibration", "estimate_calibration")
les = load("lessons-learned", "lessons_learned")
room = load("control-room", "control_room")
scope = load("scope-change", "scope_change")


def sample(folder, *name):
    return os.path.join(TOOLS, folder, "sample-data", *name)


def D(text):
    return dt.date.fromisoformat(text)


class EarnedValue(unittest.TestCase):
    def task(self, **kw):
        base = {"task": "T", "stream": "S", "start": D("2027-01-04"), "finish": D("2027-01-15"),
                "budget": 1000.0, "pct": 50.0, "ac": 500.0}
        base.update(kw)
        return base

    def test_textbook_case(self):
        # Ten working days, as of the end of day five: half the budget is planned.
        t = ev.totals([self.task(pct=40, ac=500)], D("2027-01-08"))
        self.assertAlmostEqual(t["pv"], 500)
        self.assertAlmostEqual(t["ev"], 400)
        self.assertAlmostEqual(t["spi"], 0.8)
        self.assertAlmostEqual(t["cpi"], 0.8)
        self.assertAlmostEqual(t["eac"], 1250)
        self.assertAlmostEqual(t["vac"], -250)
        self.assertAlmostEqual(t["tcpi"], 1.2)

    def test_planned_value_bounds(self):
        t = self.task()
        self.assertEqual(ev.planned_fraction(t, D("2027-01-01")), 0.0)
        self.assertEqual(ev.planned_fraction(t, D("2027-01-15")), 1.0)
        self.assertEqual(ev.planned_fraction(t, D("2027-03-01")), 1.0)
        self.assertAlmostEqual(ev.planned_fraction(t, D("2027-01-10")), 0.5)   # a Sunday adds nothing

    def test_no_spend_gives_no_cost_index(self):
        t = ev.totals([self.task(pct=0, ac=0)], D("2027-01-08"))
        self.assertIsNone(t["cpi"])
        self.assertIsNone(t["eac"])
        self.assertEqual(ev.rag(None), "n/a")

    def test_status_bands(self):
        self.assertEqual([ev.rag(x) for x in (1.1, 0.95, 0.949, 0.90, 0.85, 0.846, 0.80)],
                         ["GREEN", "GREEN", "GREEN", "AMBER", "AMBER", "AMBER", "RED"])

    def test_sample(self):
        a = ev.analyse(ev.load(sample("earned-value", "plan.csv")), D("2027-01-15"))
        o = a["overall"]
        self.assertEqual(o["bac"], 90000)
        self.assertAlmostEqual(o["ev"], 46250)
        self.assertAlmostEqual(o["ac"], 51900)
        self.assertLess(o["spi"], 1)
        self.assertGreater(a["forecast_finish"], a["finish"])
        self.assertLess(a["forecast_finish"].weekday(), 5)
        self.assertEqual(len(a["late"]), 2)
        self.assertEqual(len(a["overspent"]), 2)

    def test_workday_helpers(self):
        self.assertEqual(ev.workdays_between(D("2027-01-04"), D("2027-01-15")), 10)
        self.assertEqual(ev.add_workdays(D("2027-01-04"), 10), D("2027-01-15"))
        self.assertEqual(ev.add_workdays(D("2027-01-04"), 11), D("2027-01-18"))


class Capacity(unittest.TestCase):
    def setUp(self):
        self.people, self.allocs, self.off = cap.load(sample("capacity-planner"))

    def test_over_allocation(self):
        a = cap.analyse(self.people, self.allocs, self.off, D("2027-01-18"), 6)
        over = {o["person"]: o for o in a["over"]}
        self.assertEqual(set(over), {"Dev A", "Dev B", "AI Eng A", "QA A"})
        self.assertEqual(over["Dev A"]["excess"], 3)
        self.assertEqual(over["Dev B"]["weeks"], [D("2027-01-25")])      # the week with three days off

    def test_any_day_in_the_week_gives_the_same_grid(self):
        a = cap.analyse(self.people, self.allocs, self.off, D("2027-01-18"), 2)
        b = cap.analyse(self.people, self.allocs, self.off, D("2027-01-21"), 2)
        self.assertEqual(a["weeks"], b["weeks"])

    def test_what_if_does_not_fit_then_finds_a_start(self):
        with open(sample("capacity-planner", "new-project.json"), encoding="utf-8") as f:
            wi = cap.what_if(self.people, self.allocs, self.off, json.load(f))
        self.assertFalse(wi["fits"])
        self.assertEqual(wi["by_team"], {"Development": 6, "AI": 4})
        self.assertEqual(wi["earliest"], D("2027-02-08"))

    def test_what_if_fits(self):
        req = {"project": "Small", "start": "2027-03-01", "weeks": 2,
               "needs": [{"team": "QA", "days_per_week": 2}]}
        self.assertTrue(cap.what_if(self.people, self.allocs, self.off, req)["fits"])

    def test_what_if_impossible(self):
        req = {"project": "Huge", "start": "2027-03-01", "weeks": 2,
               "needs": [{"team": "QA", "days_per_week": 50}]}
        self.assertIsNone(cap.what_if(self.people, self.allocs, self.off, req)["earliest"])


class Dependencies(unittest.TestCase):
    def items(self, rows):
        return {r[0]: {"id": r[0], "item": r[0], "team": r[1], "deps": r[2], "status": r[3],
                       "due": D(r[4]) if r[4] else None} for r in rows}

    def test_sample(self):
        items = dep.load(sample("dependency-map", "dependencies.csv"))
        a = dep.analyse(items, D("2027-01-15"))
        self.assertEqual(a["cycles"], [])
        self.assertEqual(a["date_conflicts"], [("D7", "D6")])
        self.assertEqual(a["at_risk"], {"D3": ["D4", "D9", "D11"]})
        self.assertEqual(a["spof"][0], ("D5", 5))
        self.assertEqual(a["chain"], ["D1", "D2", "D5", "D7", "D9", "D11"])
        self.assertEqual(a["handoffs"][("Development", "QA")], 3)

    def test_cycle_is_found_and_does_not_hang(self):
        items = self.items([("A", "X", ["C"], "To Do", ""), ("B", "X", ["A"], "To Do", ""),
                            ("C", "Y", ["B"], "To Do", ""), ("Z", "Y", [], "To Do", "")])
        a = dep.analyse(items, D("2027-01-15"))
        self.assertEqual(len(a["cycles"]), 1)
        self.assertEqual(set(a["cycles"][0]), {"A", "B", "C"})
        self.assertIn("flowchart LR", dep.render(items, a, "T"))

    def test_done_work_is_not_at_risk(self):
        items = self.items([("A", "X", [], "Blocked", ""), ("B", "X", ["A"], "Done", "")])
        self.assertEqual(dep.analyse(items, D("2027-01-15"))["at_risk"], {})

    def test_unknown_dependency_is_rejected(self):
        with tempfile.TemporaryDirectory() as tmp:
            p = os.path.join(tmp, "d.csv")
            with open(p, "w", encoding="utf-8") as f:
                f.write("ID,Item,Team,Depends on,Status,Due\nA,a,X,NOPE,To Do,\n")
            with self.assertRaises(SystemExit):
                dep.load(p)


class Estimates(unittest.TestCase):
    def setUp(self):
        self.a = est.analyse(est.load(sample("estimate-calibration", "history.csv")))
        self.f = est.factors(self.a)

    def test_percentile(self):
        self.assertEqual(est.percentile([1, 2, 3, 4, 5], 50), 3)
        self.assertAlmostEqual(est.percentile([1, 2, 3, 4, 5], 80), 4.2)
        self.assertEqual(est.percentile([7], 80), 7)

    def test_types(self):
        t = self.a["types"]
        self.assertAlmostEqual(t["Integration"]["median"], 1.55, places=2)
        self.assertTrue(t["Integration"]["reliable"])
        self.assertFalse(t["AI model"]["reliable"])
        self.assertEqual(t["Feature"]["accurate"], 1.0)

    def test_small_samples_use_the_overall_factor(self):
        self.assertEqual(self.f["types"]["AI model"]["based_on"], "overall")
        self.assertEqual(self.f["types"]["AI model"]["likely"], self.f["overall"]["likely"])

    def test_calibrate(self):
        c = est.calibrate(self.f, 10, "Integration")
        self.assertAlmostEqual(c["likely"], 15.5)
        self.assertGreaterEqual(c["cautious"], c["likely"])
        self.assertEqual(est.calibrate(self.f, 10, "Unknown type")["based_on"], "overall")

    def test_factors_feed_the_scope_change_analyzer(self):
        with open(sample("scope-change", "baseline.json"), encoding="utf-8") as f:
            base = json.load(f)
        with open(sample("scope-change", "change-request.json"), encoding="utf-8") as f:
            cr = json.load(f)
        cr["work_type"] = "Integration"
        plain = scope.analyse(base, cr)
        tuned = scope.analyse(base, cr, self.f)
        self.assertAlmostEqual(tuned["effort"], plain["effort"] * 1.55)
        self.assertEqual(tuned["factor_from"], "Integration")
        self.assertIsNone(plain["factor_from"])


class Lessons(unittest.TestCase):
    def setUp(self):
        self.retros = les.load(sample("lessons-learned", "retros"))
        with open(os.path.join(TOOLS, "lessons-learned", "themes.json"), encoding="utf-8") as f:
            self.themes = json.load(f)
        self.a = les.analyse(self.retros, self.themes)

    def test_retros_are_read_in_date_order(self):
        self.assertEqual([r["date"].month for r in self.retros], [9, 10, 11, 12])
        self.assertEqual(len(self.retros[0]["wrong"]), 3)
        self.assertEqual(len(self.retros[0]["action"]), 2)

    def test_recurring_theme(self):
        top = self.a["themes"][0]
        self.assertEqual(top["theme"], "Dependency on another team or vendor")
        self.assertEqual(top["retros"], 3)
        self.assertTrue(top["recurring"] and top["in_latest"])

    def test_trend(self):
        by = {t["theme"]: t["trend"] for t in self.a["themes"]}
        self.assertEqual(by["Testing squeezed at the end"], "Improving")
        self.assertEqual(by["People stretched or unavailable"], "Seen once")

    def test_repeated_actions(self):
        self.assertEqual(len(self.a["repeated"]), 3)
        for group in self.a["repeated"]:
            self.assertEqual(len({i for i, _ in group}), 2)

    def test_unmatched_and_kept_working(self):
        self.assertEqual([line for _, line in self.a["unmatched"]], ["The office move cost two days."])
        self.assertIn("Daily written updates kept everyone informed", self.a["kept_working"])


class ControlRoom(unittest.TestCase):
    def setUp(self):
        self.path = sample("control-room", "project.json")
        with open(self.path, encoding="utf-8") as f:
            self.cfg = json.load(f)
        self.root = os.path.dirname(self.path)

    def test_full_brief(self):
        r = room.gather(self.cfg, self.root)
        self.assertEqual(room.overall(r)[0], "RED")
        brief = room.render(self.cfg, r)
        for heading in ("Needs a decision or escalation", "Progress", "Schedule and cost", "Top risks",
                        "Actions from meetings", "People", "Dependencies"):
            self.assertIn("## " + heading, brief)
        self.assertIn("CR-007", brief)
        self.assertIn("Past date: Confirm acceptance thresholds", brief)

    def test_sections_are_optional(self):
        cfg = {"project": "P", "as_of": "2027-01-18", "issues": self.cfg["issues"]}
        brief = room.render(cfg, room.gather(cfg, self.root))
        self.assertIn("## Progress", brief)
        self.assertNotIn("## Top risks", brief)
        self.assertNotIn("## People", brief)

    def test_empty_config(self):
        cfg = {"project": "P", "as_of": "2027-01-18"}
        r = room.gather(cfg, self.root)
        self.assertEqual(room.overall(r)[0], "n/a")
        self.assertIn("Nothing this week", room.render(cfg, r))


if __name__ == "__main__":
    unittest.main()
