import unittest

from osim import memory as m
from osim.errors import ValidationError
from osim.validation import validate_frames, validate_refs

REFS = [7, 0, 1, 2, 0, 3, 0, 4, 2, 3, 0, 3, 2, 1, 2, 0, 1, 7, 0, 1]
BELADY = [1, 2, 3, 4, 1, 2, 5, 1, 2, 3, 4, 5]


class TestPageReplacement(unittest.TestCase):
    def test_TC18_fifo_known_faults(self):
        self.assertEqual(m.fifo(REFS, 3).faults, 15)

    def test_TC19_lru_known_faults(self):
        self.assertEqual(m.lru(REFS, 3).faults, 12)

    def test_TC20_optimal_known_faults(self):
        self.assertEqual(m.optimal(REFS, 3).faults, 9)

    def test_TC21_optimal_is_lower_bound(self):
        for f in range(1, 8):
            opt = m.optimal(REFS, f).faults
            for algo in (m.fifo, m.lru, m.clock):
                self.assertLessEqual(opt, algo(REFS, f).faults)

    def test_TC22_belady_anomaly_for_fifo(self):
        self.assertEqual(m.fifo(BELADY, 3).faults, 9)
        self.assertEqual(m.fifo(BELADY, 4).faults, 10)

    def test_TC23_lru_has_no_anomaly(self):
        curve = m.fault_curve(BELADY, "lru", 8)
        self.assertEqual(curve, sorted(curve, reverse=True))

    def test_TC24_single_frame_boundary(self):
        # every change of page is a fault with one frame
        refs = [1, 1, 2, 2, 1]
        for algo in m.PAGE_ALGOS.values():
            self.assertEqual(algo(refs, 1).faults, 3)

    def test_TC25_frames_ge_distinct_pages(self):
        for algo in m.PAGE_ALGOS.values():
            self.assertEqual(algo(REFS, 10).faults, len(set(REFS)))  # compulsory misses only

    def test_TC26_hits_plus_faults(self):
        r = m.clock(REFS, 3)
        self.assertEqual(r.hits + r.faults, len(REFS))
        self.assertAlmostEqual(r.hit_ratio + r.fault_rate, 100.0)

    def test_TC27_invalid_page_inputs(self):
        for bad in ([], [1, -2], [1, "a"], "123", [1.5]):
            with self.assertRaises(ValidationError):
                validate_refs(bad)
        for bad in (0, -1, 65, "x", None):
            with self.assertRaises(ValidationError):
                validate_frames(bad)
        self.assertEqual(validate_frames(1), 1)      # lower boundary
        self.assertEqual(validate_frames(64), 64)    # upper boundary

    def test_TC28_unknown_algorithm(self):
        with self.assertRaises(ValidationError):
            m.run_page_algorithm("mru", REFS, 3)


class TestAllocation(unittest.TestCase):
    parts, sizes = [100, 500, 200, 300, 600], [212, 417, 112, 426]

    def test_TC29_first_fit(self):
        self.assertEqual(m.allocate("first", self.parts, self.sizes).assignment, [1, 4, 2, None])

    def test_TC30_best_fit_places_all(self):
        r = m.allocate("best", self.parts, self.sizes)
        self.assertEqual(r.assignment, [3, 1, 2, 4])
        self.assertEqual(r.unallocated, [])
        self.assertEqual(r.internal_fragmentation, 88 + 83 + 88 + 174)

    def test_TC31_worst_fit(self):
        self.assertEqual(m.allocate("worst", self.parts, self.sizes).assignment, [4, 1, 3, None])

    def test_TC32_external_fragmentation_detected(self):
        r = m.allocate("first", [50, 50], [60])  # 100 free in total but nothing fits
        self.assertEqual(r.unallocated, [0])
        self.assertEqual(r.external_fragmentation, 100)  # 60 <= 100 free in total -> external
        r2 = m.allocate("first", [100, 100], [150])
        self.assertEqual(r2.external_fragmentation, 200)

    def test_TC33_exact_fit_boundary(self):
        r = m.allocate("best", [10], [10])
        self.assertEqual((r.assignment, r.internal_fragmentation), ([0], 0))

    def test_TC34_nothing_fits(self):
        r = m.allocate("first", [5, 5], [6, 7])
        self.assertEqual(r.assignment, [None, None])
        self.assertEqual(r.utilization, 0.0)

    def test_TC35_unknown_strategy(self):
        with self.assertRaises(ValidationError):
            m.allocate("random", [1], [1])
