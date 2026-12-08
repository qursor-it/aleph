#!/usr/bin/env python3
"""Offline tests for e6confirm.py: synthetic logs only, no model, no hidden tests."""
import json
import os
import tempfile
import unittest

import e6confirm as e

OVERHEAD = 8623


def session(name, rounds=((100, 10, 20, 0.00132645),), solved=True, first=None, position=None):
    rec = {
        "name": name,
        "overhead": OVERHEAD,
        "first": "pass" if (solved if first is None else first) else "wrong",
        "final": "pass" if solved else "wrong",
        "chunk": 0 if position is not None else None,
        "rounds": [],
    }
    for net, out, reas, cost in rounds:
        rec["rounds"].append(
            {
                "usage": {
                    "input": net + OVERHEAD,
                    "output": out,
                    "reasoning": reas,
                    "cache_read": 0,
                    "cache_write": 0,
                    "steps": 1,
                    "cost": cost,
                },
                "wall_s": 1.0,
            }
        )
    if position is not None:
        rec["position"] = position
    return rec


def arm(*records):
    return [e.session_stats(r) for r in records]


class SessionStatsTest(unittest.TestCase):
    def test_overhead_and_rounds_add_up(self):
        rec = session(
            "p1",
            rounds=((100, 10, 20, 0.001), (50, 5, 7, 0.0005)),
        )
        s = e.session_stats(rec)
        self.assertEqual(s["net"], 150)
        self.assertEqual(s["out"], 15)
        self.assertEqual(s["reasoning"], 27)
        self.assertEqual(s["tokens"], 192)
        self.assertAlmostEqual(s["cost"], 0.0015)
        self.assertTrue(s["solved"])
        self.assertEqual(s["rounds"], 2)

    def test_overhead_is_per_step(self):
        rec = session("p1")
        rec["rounds"][0]["usage"]["steps"] = 2
        rec["rounds"][0]["usage"]["input"] = 100 + 2 * OVERHEAD
        self.assertEqual(e.session_stats(rec)["net"], 100)

    def test_unsolved_session_counts_cost_but_no_solve(self):
        s = e.session_stats(session("p1", solved=False))
        self.assertFalse(s["solved"])
        self.assertEqual(s["tokens"], 130)


class ArmMetricsTest(unittest.TestCase):
    def test_rates_and_per_solved(self):
        stats = arm(
            session("a", rounds=((100, 10, 20, 0.002),)),
            session("b", rounds=((300, 30, 60, 0.004),), solved=False),
        )
        m = e.arm_metrics(stats)
        self.assertEqual(m["n"], 2)
        self.assertAlmostEqual(m["pass1"], 0.5)
        self.assertEqual(m["final_pass"], 1)
        self.assertAlmostEqual(m["final"], 0.5)
        self.assertAlmostEqual(m["tokens_solved"], 520.0)
        self.assertAlmostEqual(m["usd_solved"], 0.006)
        self.assertEqual(m["median_reasoning"], 40)


class BootstrapTest(unittest.TestCase):
    def test_identical_arms_ratio_is_one(self):
        a = arm(session("p1"), session("p2", solved=False))
        r1 = e.ratio_bootstrap(a, list(a), "tokens", resamples=200, seed=3)
        r2 = e.ratio_bootstrap(a, list(a), "tokens", resamples=200, seed=3)
        self.assertEqual(r1, r2)
        self.assertAlmostEqual(r1["ratio"], 1.0)
        self.assertEqual(r1["ci95"], [1.0, 1.0])
        self.assertAlmostEqual(r1["delta_pct"], 0.0)

    def test_double_cost_gives_half_ratio(self):
        a = arm(session("p1", rounds=((100, 10, 20, 0.002),)))
        b = arm(session("p1", rounds=((100, 10, 20, 0.001),)))
        r = e.ratio_bootstrap(a, b, "cost", resamples=100, seed=1)
        self.assertAlmostEqual(r["ratio"], 2.0)
        self.assertEqual(r["ci95"], [2.0, 2.0])
        self.assertAlmostEqual(r["a_per_solved"], 0.002)
        self.assertAlmostEqual(r["b_per_solved"], 0.001)

    def test_gap_bootstrap(self):
        a = arm(session("p1", first=True), session("p2", first=False))
        b = arm(session("p1", first=False), session("p2", first=False))
        g = e.gap_bootstrap(a, b, "first", resamples=200, seed=2)
        self.assertAlmostEqual(g["gap"], 0.5)
        self.assertLessEqual(g["ci95"][0], g["gap"])
        self.assertGreaterEqual(g["ci95"][1], g["gap"])

    def test_median_reasoning_ratio(self):
        a = arm(session("p1", rounds=((0, 0, 10, 0.0),)), session("p2", rounds=((0, 0, 30, 0.0),)))
        b = arm(session("p1", rounds=((0, 0, 20, 0.0),)), session("p2", rounds=((0, 0, 60, 0.0),)))
        r = e.median_reasoning_ratio(a, b, resamples=100, seed=4)
        self.assertAlmostEqual(r["ratio"], 0.5)
        self.assertEqual(r["ci95"], [0.5, 0.5])


class PositionTest(unittest.TestCase):
    def test_positions_normalised_by_same_problem_fresh(self):
        fresh = arm(
            session("p1", rounds=((0, 0, 10, 0.0),)),
            session("p2", rounds=((0, 0, 20, 0.0),)),
        )
        batch = arm(
            session("p1", rounds=((0, 0, 5, 0.0),), position=0),
            session("p2", rounds=((0, 0, 10, 0.0),), position=0),
            session("p1", rounds=((0, 0, 2, 0.0),), position=1),
            session("p2", rounds=((0, 0, 4, 0.0),), position=1),
        )
        rows = e.position_table(batch, fresh)
        self.assertEqual([r["position"] for r in rows], [1, 2])
        self.assertEqual(rows[0]["median_reasoning"], 7.5)
        self.assertAlmostEqual(rows[0]["median_ratio_to_fresh"], 0.5)
        self.assertEqual(rows[1]["n"], 2)
        self.assertAlmostEqual(rows[1]["median_ratio_to_fresh"], 0.2)

    def test_zero_fresh_reasoning_is_skipped_in_ratio(self):
        fresh = arm(session("p1", rounds=((0, 0, 0, 0.0),)))
        batch = arm(session("p1", rounds=((0, 0, 5, 0.0),), position=0))
        rows = e.position_table(batch, fresh)
        self.assertIsNone(rows[0]["median_ratio_to_fresh"])
        self.assertEqual(rows[0]["n_ratio"], 0)


class AbandonTest(unittest.TestCase):
    def metrics(self, usd, final):
        return {"usd_solved": usd, "final": final}

    def test_cheaper_with_equal_final_does_not_fire(self):
        r = e.abandon_rule(self.metrics(0.0034, 151 / 156), self.metrics(0.0050, 151 / 156))
        self.assertFalse(r["fires"])
        self.assertAlmostEqual(r["usd_ratio"], 0.68)

    def test_less_than_15_percent_falls_fires(self):
        r = e.abandon_rule(self.metrics(0.009, 1.0), self.metrics(0.01, 1.0))
        self.assertTrue(r["fires"])
        self.assertFalse(r["cost_ok"])

    def test_final_loss_over_three_points_fires(self):
        r = e.abandon_rule(self.metrics(0.001, 0.90), self.metrics(0.002, 0.94))
        self.assertTrue(r["fires"])
        self.assertTrue(r["cost_ok"])
        self.assertFalse(r["final_ok"])


class CostCheckTest(unittest.TestCase):
    def test_recomputed_cost_matches(self):
        rec = session("p1", rounds=((1000, 10, 20, 0.00146145),))
        # 1000 new input * 0.15 + 30 output/reasoning * 0.60, per million
        self.assertEqual(e.cost_mismatches([rec]), 0)

    def test_wrong_cost_is_counted(self):
        rec = session("p1", rounds=((1000, 10, 20, 0.5),))
        self.assertEqual(e.cost_mismatches([rec]), 1)


class BuildReportTest(unittest.TestCase):
    def test_arms_and_sections(self):
        logs = {
            "aleph-batch": [session("p1", position=0), session("p2", position=1, solved=False)],
            "aleph-fresh": [session("p1"), session("p2", solved=False)],
            "python-batch": [session("p1", position=0), session("p2", position=1)],
            "python-fresh": [session("p1"), session("p2")],
        }
        r = e.build_report(logs, resamples=50, seed=0)
        self.assertEqual(sorted(r["arms"]), sorted(logs))
        self.assertIn("aleph", r["comparisons"])
        self.assertIn("batch", r["aleph_python"])
        self.assertEqual(len(r["positions"]["aleph"]), 2)
        self.assertIn("fires", r["abandon"])
        self.assertEqual(r["cost_check"]["mismatches"], 0)
        self.assertEqual(r["meta"]["n"], 2)


class LoadLogTest(unittest.TestCase):
    def test_jsonl_round_trip(self):
        with tempfile.TemporaryDirectory() as d:
            path = os.path.join(d, "log.jsonl")
            with open(path, "w") as f:
                f.write(json.dumps(session("p1")) + "\n")
                f.write("\n")
            self.assertEqual(len(e.load_log(path)), 1)


if __name__ == "__main__":
    unittest.main()
