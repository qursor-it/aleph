"""Offline tests for report.py: synthetic logs only, no model, no hidden tests.

Run with system python3:
  cd experiments/tools/e9 && python3 -m unittest -v test_report
"""
import sys
import unittest
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import report as r  # noqa: E402

OVERHEAD = 1987


def session(name, rep=1, rounds=((100, 10, 20, 0.002),), solved=True, first=None):
    rec = {
        "name": name,
        "rep": rep,
        "model": "claude:claude-haiku-5-5",
        "overhead": OVERHEAD,
        "first": "pass" if (solved if first is None else first) else "wrong",
        "final": "pass" if solved else "wrong",
        "llms_sha256": "abc",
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
                    "retries": 0,
                },
                "wall_s": 1.0,
            }
        )
    return rec


def stats(*records):
    return [r.session_stats(x) for x in records]


class SessionStatsTest(unittest.TestCase):
    def test_overhead_rounds_and_tokens(self):
        rec = session("p1", rounds=((100, 10, 20, 0.001), (50, 5, 7, 0.0005)))
        s = r.session_stats(rec)
        self.assertEqual(s["net"], 150)
        self.assertEqual(s["out"], 15)
        self.assertEqual(s["reasoning"], 27)
        self.assertEqual(s["tokens"], 192)
        self.assertAlmostEqual(s["cost"], 0.0015)
        self.assertEqual(s["rounds"], 2)

    def test_overhead_is_per_step(self):
        rec = session("p1")
        rec["rounds"][0]["usage"]["steps"] = 2
        rec["rounds"][0]["usage"]["input"] = 100 + 2 * OVERHEAD
        self.assertEqual(r.session_stats(rec)["net"], 100)

    def test_unsolved_session_counts_cost_but_no_solve(self):
        s = r.session_stats(session("p1", solved=False))
        self.assertFalse(s["solved"])
        self.assertEqual(s["tokens"], 130)


class ArmMetricsTest(unittest.TestCase):
    def test_rates_and_per_solved(self):
        m = r.arm_metrics(stats(
            session("a", rounds=((100, 10, 20, 0.002),)),
            session("b", rounds=((300, 30, 60, 0.004),), solved=False),
        ))
        self.assertEqual(m["n"], 2)
        self.assertEqual(m["pass1_count"], 1)
        self.assertEqual(m["final_pass"], 1)
        self.assertAlmostEqual(m["tokens_solved"], 520.0)
        self.assertAlmostEqual(m["usd_solved"], 0.006)
        self.assertEqual(m["rounds"], 2)
        self.assertEqual(m["round_counts"], {"1": 2})


class BootstrapTest(unittest.TestCase):
    def test_identical_arms_ratio_is_one(self):
        a = stats(session("p1"), session("p2", solved=False))
        r1 = r.ratio_bootstrap(a, list(a), "tokens", resamples=200, seed=3)
        r2 = r.ratio_bootstrap(a, list(a), "tokens", resamples=200, seed=3)
        self.assertEqual(r1, r2)
        self.assertAlmostEqual(r1["ratio"], 1.0)
        self.assertEqual(r1["ci95"], [1.0, 1.0])

    def test_double_cost_gives_half_ratio(self):
        a = stats(session("p1", rounds=((100, 10, 20, 0.002),)))
        b = stats(session("p1", rounds=((100, 10, 20, 0.001),)))
        res = r.ratio_bootstrap(a, b, "cost", resamples=100, seed=1)
        self.assertAlmostEqual(res["ratio"], 2.0)
        self.assertEqual(res["ci95"], [2.0, 2.0])

    def test_gap_bootstrap_points(self):
        a = stats(session("p1", first=True), session("p2", first=False))
        b = stats(session("p1", first=False), session("p2", first=False))
        g = r.gap_bootstrap(a, b, "first", resamples=200, seed=2)
        self.assertAlmostEqual(g["gap_points"], 50.0)
        self.assertLessEqual(g["ci95_points"][0], g["gap_points"])
        self.assertGreaterEqual(g["ci95_points"][1], g["gap_points"])


class CriterionTest(unittest.TestCase):
    def metrics(self, final):
        return {"final": final}

    def test_card_carries_value(self):
        c = r.criterion(
            self.metrics(0.90), self.metrics(0.91),
            {"ci95": [0.20, 0.40]},
        )
        self.assertTrue(c["card_carries_value"])
        self.assertFalse(c["language_carries_value"])
        self.assertEqual(c["verdict"], "the card carries the value")

    def test_language_carries_value(self):
        c = r.criterion(
            self.metrics(0.90), self.metrics(0.91),
            {"ci95": [1.20, 1.50]},
        )
        self.assertFalse(c["card_carries_value"])
        self.assertTrue(c["language_carries_value"])
        self.assertEqual(c["verdict"], "the language carries the value")

    def test_final_outside_3_points_or_inconclusive(self):
        c = r.criterion(
            self.metrics(0.96), self.metrics(0.90),
            {"ci95": [0.20, 0.40]},
        )
        self.assertFalse(c["card_carries_value"])
        self.assertEqual(c["verdict"], "inconclusive")
        c = r.criterion(
            self.metrics(0.90), self.metrics(0.91),
            {"ci95": [0.95, 1.15]},
        )
        self.assertFalse(c["card_carries_value"])
        self.assertFalse(c["language_carries_value"])
        self.assertEqual(c["verdict"], "inconclusive")


class BuildReportTest(unittest.TestCase):
    def test_build_report_structure(self):
        logs = {}
        for arm in r.ARM_ORDER:
            logs[arm] = [
                session("p1", rep=1, rounds=((100, 10, 20, 0.002),)),
                session("p2", rep=1, solved=(arm != "python")),
                session("p1", rep=2, rounds=((100, 10, 20, 0.002),)),
                session("p2", rep=2, solved=True),
            ]
        rep = r.build_report(logs, resamples=50, seed=0)
        self.assertEqual(set(rep["arms"]), set(r.ARM_ORDER))
        self.assertEqual(rep["arms"]["python"]["n"], 4)
        self.assertEqual(rep["per_rep"]["racket-card"]["1"]["n"], 2)
        self.assertIn("racket-card_vs_aleph", rep["comparisons"])
        self.assertIn("verdict", rep["criterion"])
        self.assertEqual(rep["meta"]["common_problems"], 2)
        text = r.render_text(rep)
        self.assertIn("E9 card criterion", text)
        self.assertIn("the card carries the value", text)


if __name__ == "__main__":
    unittest.main()
