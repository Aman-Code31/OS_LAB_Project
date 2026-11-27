import unittest

from osim import deadlock as d, storage as st
from osim.errors import ValidationError
from osim.validation import validate_banker, validate_detection, validate_disk, validate_request_vector

BANKER = {"pids": ["P0", "P1", "P2", "P3", "P4"], "resources": ["A", "B", "C"],
          "available": [3, 3, 2],
          "allocation": [[0, 1, 0], [2, 0, 0], [3, 0, 2], [2, 1, 1], [0, 0, 2]],
          "max": [[7, 5, 3], [3, 2, 2], [9, 0, 2], [2, 2, 2], [4, 3, 3]]}


class TestBanker(unittest.TestCase):
    def setUp(self):
        self.state = validate_banker(BANKER)

    def test_TC36_safe_sequence(self):
        r = d.banker_safety(self.state)
        self.assertTrue(r.safe)
        self.assertEqual(r.sequence, ["P1", "P3", "P4", "P0", "P2"])

    def test_TC37_need_matrix(self):
        self.assertEqual(self.state.need[0], [7, 4, 3])
        self.assertEqual(self.state.need[1], [1, 2, 2])

    def test_TC38_request_granted(self):
        self.assertTrue(d.banker_request(self.state, "P1", [1, 0, 2]).granted)

    def test_TC39_request_exceeds_max(self):
        r = d.banker_request(self.state, "P0", [8, 0, 0])
        self.assertFalse(r.granted)
        self.assertIn("maximum", r.reason)

    def test_TC40_request_exceeds_available(self):
        r = d.banker_request(self.state, "P2", [6, 0, 0])
        self.assertFalse(r.granted)
        self.assertIn("wait", r.reason)

    def test_TC41_request_leads_to_unsafe_state(self):
        r = d.banker_request(self.state, "P4", [3, 3, 0])
        self.assertFalse(r.granted)
        self.assertIn("UNSAFE", r.reason)

    def test_TC42_zero_request_boundary(self):
        self.assertTrue(d.banker_request(self.state, "P0", [0, 0, 0]).granted)

    def test_TC43_state_not_mutated_by_requests(self):
        before = [r[:] for r in self.state.allocation]
        d.banker_request(self.state, "P1", [1, 0, 2])
        self.assertEqual(self.state.allocation, before)
        self.assertEqual(self.state.available, [3, 3, 2])

    def test_TC44_unsafe_initial_state(self):
        bad = dict(BANKER, available=[0, 0, 0])
        r = d.banker_safety(validate_banker(bad))
        self.assertFalse(r.safe)

    def test_TC45_unknown_process(self):
        with self.assertRaises(ValidationError):
            d.banker_request(self.state, "P9", [0, 0, 0])

    def test_TC46_malformed_matrices(self):
        cases = [dict(BANKER, available=[]), dict(BANKER, allocation=[[1, 2]]),
                 dict(BANKER, allocation=[[-1, 0, 0]] * 5),
                 dict(BANKER, max=[[0, 0, 0]] * 5),                 # alloc > max
                 dict(BANKER, pids=["P0", "P0", "P1", "P2", "P3"]),
                 dict(BANKER, resources=["A"]), "not a dict"]
        for c in cases:
            with self.assertRaises(ValidationError, msg=str(c)[:60]):
                validate_banker(c)
        with self.assertRaises(ValidationError):
            validate_request_vector([1, 2], 3)


class TestDetection(unittest.TestCase):
    base = {"pids": ["P0", "P1", "P2", "P3", "P4"], "resources": ["A", "B", "C"],
            "available": [0, 0, 0], "allocation": [[0, 1, 0], [2, 0, 0], [3, 0, 3], [2, 1, 1], [0, 0, 2]]}

    def test_TC47_no_deadlock(self):
        sc = dict(self.base, request=[[0, 0, 0], [2, 0, 2], [0, 0, 0], [1, 0, 0], [0, 0, 2]])
        r = d.detect_deadlock(*validate_detection(sc))
        self.assertFalse(r.has_deadlock)

    def test_TC48_deadlock_found(self):
        sc = dict(self.base, request=[[0, 0, 0], [2, 0, 2], [0, 0, 1], [1, 0, 0], [0, 0, 2]])
        r = d.detect_deadlock(*validate_detection(sc))
        self.assertEqual(r.deadlocked, ["P1", "P2", "P3", "P4"])

    def test_TC49_missing_request_matrix(self):
        with self.assertRaises(ValidationError):
            validate_detection(self.base)


Q = [98, 183, 37, 122, 14, 124, 65, 67]


class TestDisk(unittest.TestCase):
    def mv(self, algo, direction="up", head=53, reqs=Q, size=200):
        return st.run_disk_algorithm(algo, head, reqs, size, direction).total_movement

    def test_TC50_fcfs(self):
        self.assertEqual(self.mv("fcfs"), 640)

    def test_TC51_sstf(self):
        self.assertEqual(self.mv("sstf"), 236)

    def test_TC52_scan_both_directions(self):
        self.assertEqual(self.mv("scan", "up"), 331)
        self.assertEqual(self.mv("scan", "down"), 236)

    def test_TC53_cscan(self):
        self.assertEqual(self.mv("cscan"), 382)

    def test_TC54_look_and_clook(self):
        self.assertEqual(self.mv("look", "up"), 299)
        self.assertEqual(self.mv("look", "down"), 208)
        self.assertEqual(self.mv("clook"), 322)

    def test_TC55_every_request_is_serviced(self):
        for a in st.DISK_ALGOS:
            path = st.run_disk_algorithm(a, 53, Q, 200, "up").path
            for r in Q:
                self.assertIn(r, path, a)

    def test_TC56_single_request_and_head_on_request(self):
        self.assertEqual(self.mv("fcfs", reqs=[50], head=50), 0)
        self.assertEqual(self.mv("sstf", reqs=[50], head=50), 0)
        self.assertEqual(self.mv("look", reqs=[50], head=50), 0)
        self.assertEqual(self.mv("clook", reqs=[50], head=50), 0)
        self.assertEqual(self.mv("scan", reqs=[50], head=50), 149 + 0)  # SCAN always runs to the edge

    def test_TC57_duplicate_requests(self):
        self.assertEqual(self.mv("fcfs", reqs=[10, 10, 10], head=10), 0)

    def test_TC58_edge_cylinders(self):
        self.assertEqual(self.mv("look", reqs=[0, 199], head=0), 199)
        self.assertEqual(self.mv("fcfs", reqs=[199, 0], head=0), 199 + 199)

    def test_TC59_invalid_disk_inputs(self):
        good = {"disk_size": 200, "head": 53, "requests": Q}
        for patch in ({"disk_size": 1}, {"head": 200}, {"head": -1}, {"requests": []},
                      {"requests": [5, 200]}, {"requests": [5, "x"]}, {"direction": "left"},
                      {"disk_size": "big"}):
            with self.assertRaises(ValidationError, msg=str(patch)):
                validate_disk(dict(good, **patch))
        with self.assertRaises(ValidationError):
            validate_disk({"disk_size": 200})

    def test_TC60_unknown_algorithm(self):
        with self.assertRaises(ValidationError):
            st.run_disk_algorithm("elevator9", 0, [1], 10)
