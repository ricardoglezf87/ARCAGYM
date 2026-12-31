import unittest

from app.services.progression_service import build_target, parse_rep_range


def session(weight, *reps, effort=None):
    return {"date": "2026-12-01", "sets": [(weight, value) for value in reps], "effort": effort}


class ProgressionTest(unittest.TestCase):
    def test_adds_one_rep_before_adding_weight(self):
        target = build_target([session(60, 10, 9, 8)])
        self.assertEqual((target["weight"], target["reps"]), (60, [10, 9, 9]))

    def test_raises_weight_when_every_set_reaches_the_top(self):
        target = build_target([session(60, 12, 12, 12)])
        self.assertEqual((target["weight"], target["reps"]), (62.5, [8, 8, 8]))

    def test_keeps_weight_when_it_was_at_the_limit(self):
        target = build_target([session(60, 12, 12, 12, effort="limite")])
        self.assertEqual(target["weight"], 60)

    def test_stalled_below_range_suggests_deload(self):
        target = build_target([session(60, 7, 7, 6) for _ in range(4)])
        self.assertEqual((target["status"], target["weight"]), ("red", 52.5))

    def test_improvement_turns_green(self):
        target = build_target([session(60, 9, 9), session(60, 10, 9)])
        self.assertEqual(target["status"], "green")

    def test_reads_routine_rep_range(self):
        self.assertEqual(parse_rep_range("6-10"), (6, 10))
        self.assertEqual(parse_rep_range("10"), (8, 12))


if __name__ == "__main__":
    unittest.main()
