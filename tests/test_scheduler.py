import unittest

from osim import scheduler as s
from osim.errors import ValidationError
from osim.models import Process
from osim.validation import validate_processes


def P(*rows):
    return [Process(f"P{i + 1}", *r) for i, r in enumerate(rows)]


class TestScheduling(unittest.TestCase):
    classic = P((0, 24), (0, 3), (0, 3))

    def test_TC01_fcfs_known_answer(self):
        r = s.fcfs(self.classic)
        self.assertAlmostEqual(r.avg_waiting, 17.0)
        self.assertEqual([m.waiting for m in r.metrics], [0, 24, 27])

    def test_TC02_sjf_known_answer(self):
        self.assertAlmostEqual(s.sjf(self.classic).avg_waiting, 3.0)

    def test_TC03_round_robin_known_answer(self):
        r = s.round_robin(self.classic, 4)
        self.assertAlmostEqual(r.avg_waiting, 17 / 3, places=4)
        self.assertEqual([m.waiting for m in r.metrics], [6, 4, 7])

    def test_TC04_srtf_preempts(self):
        r = s.srtf(P((0, 8), (1, 4), (2, 9), (3, 5)))
        self.assertAlmostEqual(r.avg_waiting, 6.5)  # classic textbook value

    def test_TC05_priority_np_order(self):
        r = s.priority_np([Process("A", 0, 5, 3), Process("B", 0, 5, 1), Process("C", 0, 5, 2)])
        self.assertEqual([g[0] for g in r.gantt], ["B", "C", "A"])

    def test_TC06_priority_preemptive(self):
        r = s.priority_p([Process("L", 0, 10, 5), Process("H", 2, 3, 1)])
        self.assertEqual(r.gantt, [("L", 0, 2), ("H", 2, 5), ("L", 5, 13)])

    def test_TC07_idle_gap_is_recorded(self):
        r = s.fcfs(P((0, 2), (10, 2)))
        self.assertIn((s.IDLE, 2, 10), r.gantt)
        self.assertAlmostEqual(r.cpu_utilization, 4 / 12 * 100)

    def test_TC08_single_process_boundary(self):
        for algo in s.ALGORITHMS:
            r = s.run_algorithm(algo, P((3, 1)), 1)
            self.assertEqual(r.metrics[0].waiting, 0)
            self.assertEqual(r.metrics[0].completion, 4)

    def test_TC09_rr_quantum_larger_than_burst_equals_fcfs(self):
        a, b = s.round_robin(self.classic, 100), s.fcfs(self.classic)
        self.assertEqual(a.gantt, b.gantt)

    def test_TC10_rr_quantum_one_boundary(self):
        r = s.round_robin(P((0, 3), (0, 3)), 1)
        self.assertEqual(r.context_switches, 5)

    def test_TC11_invariants_all_algorithms(self):
        procs = P((0, 7), (2, 4), (4, 1), (5, 4), (30, 2))
        for r in s.run_all(procs, 3):
            self.assertEqual(sum(e - st for p, st, e in r.gantt if p != s.IDLE),
                             sum(p.burst for p in procs), r.algorithm)
            for m in r.metrics:
                self.assertGreaterEqual(m.waiting, 0)
                self.assertEqual(m.turnaround, m.waiting + m.burst)
                self.assertGreaterEqual(m.start, m.arrival)

    def test_TC12_unknown_algorithm(self):
        with self.assertRaises(ValidationError):
            s.run_algorithm("lottery", self.classic)

    def test_TC13_bad_quantum(self):
        for q in (0, -1, None, 2.5):
            with self.assertRaises(ValidationError):
                s.round_robin(self.classic, q)

    def test_TC14_empty_workload(self):
        with self.assertRaises(ValidationError):
            s.run_algorithm("fcfs", [])


class TestProcessValidation(unittest.TestCase):
    def test_TC15_valid_strings_accepted(self):
        p = validate_processes([{"pid": "A", "arrival": "0", "burst": "5"}])
        self.assertEqual((p[0].arrival, p[0].burst), (0, 5))

    def test_TC16_invalid_inputs_rejected(self):
        bad = [
            [],
            "text",
            [{"pid": "A", "arrival": 0}],                                    # missing burst
            [{"pid": "A", "arrival": 0, "burst": 0}],                        # burst boundary
            [{"pid": "A", "arrival": -1, "burst": 1}],                       # negative arrival
            [{"pid": "A", "arrival": 0, "burst": "x"}],                      # not numeric
            [{"pid": "A", "arrival": 0, "burst": 2.5}],                      # fractional
            [{"pid": "A", "arrival": 0, "burst": True}],                     # bool
            [{"pid": "A", "arrival": 0, "burst": 1}] * 2,                    # duplicate pid
            [{"pid": " ", "arrival": 0, "burst": 1}],                        # empty pid
            [{"pid": "A", "arrival": 0, "burst": 10 ** 7}],                  # above max
        ]
        for rows in bad:
            with self.assertRaises(ValidationError, msg=str(rows)):
                validate_processes(rows)

    def test_TC17_too_many_processes(self):
        rows = [{"pid": f"P{i}", "arrival": 0, "burst": 1} for i in range(201)]
        with self.assertRaises(ValidationError):
            validate_processes(rows)
        self.assertEqual(len(validate_processes(rows[:200])), 200)  # upper boundary OK
