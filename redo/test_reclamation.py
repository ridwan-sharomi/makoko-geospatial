"""Answer-key test (U10, R17 to R19): synthetic MNDWI stacks with known truth. It must pass on redo/reclaim2.py and fail on five
deliberately wrong versions (wrong sign, no baseline condition, no minimum group size, no persistence, reflectance offset ignored).
Run: python -I redo/test_reclamation.py -v     (from the worktree root)"""
import sys
import unittest
import numpy as np
sys.path.insert(0, ".")
from redo import reclaim2 as R

N = 90
T, DROP, MINC = 0.10, 0.20, 9


def make(seed=11):
    """Truth layout (rows, cols). Land (MNDWI about -0.2) on cols 0-39, water (about +0.35) on cols 40-89.
    F  rows 10-34, cols 45-69: water before, land on all 3 after dates   -> flagged (truth True)
    S  rows 50-70, cols 5-25:  land before and after                      -> not flagged (stable)
    P  rows 45-46, cols 75-77: water -> land, 2 x 3 = 6 cells (below the minimum group of 9)  -> not flagged
    X  rows 75-85, cols 45-60: land-like on the newest date only (a tide)  -> not flagged (not persistent)
    Y  rows 75-85, cols 5-25:  land before, water after                    -> not flagged (wrong direction)
    N  rows 50-70, cols 42-52: water just above T before, just below after (change of 0.07 < drop) -> not flagged
    D  rows 50-70, cols 28-37: land before, lower still after              -> not flagged (was never open water; amendment A2)"""
    rng = np.random.default_rng(seed)

    def scene(m, sd=0.03):
        return m + rng.normal(0, sd, m.shape)
    base = np.full((N, N), -0.20)
    base[:, 40:] = 0.35
    base[50:71, 42:53] = 0.12        # N: just above the threshold before
    after = base.copy()
    after[50:71, 42:53] = 0.05       # and only slightly below it after (small change)
    after[10:35, 45:70] = -0.20
    after[45:47, 75:78] = -0.20
    after[75:86, 5:26] = 0.35
    after[50:71, 28:38] = -0.60      # D: land before (-0.20) and a much lower value after
    truth = np.zeros((N, N), bool)
    truth[10:35, 45:70] = True
    bases = [scene(base) for _ in range(3)]
    afters = [scene(after) for _ in range(3)]
    tide = after.copy()
    tide[75:86, 45:61] = -0.20           # land-like on the newest date only
    afters[2] = scene(tide)
    return bases, afters, truth


def detect_ok(base, afters, t, d, m):
    return R.footprint(base, afters, t, d, m)


def wrong_sign(base, afters, t, d, m):
    return R.footprint(np.nanmedian(np.stack(afters), 0), [base, base], t, d, m)     # arguments swapped


def no_baseline_condition(base, afters, t, d, m):
    return R.footprint(base, afters, t, d, m, need_baseline=False)


def no_min_group(base, afters, t, d, m):
    return R.footprint(base, afters, t, d, 1)


def no_origin_condition(base, afters, t, d, m):
    return R.footprint(base, afters, t, d, m, origin="any")


def no_persistence(base, afters, t, d, m):
    return R.footprint(base, afters, t, d, m, persist=False)


def check(detect):
    """Failed expectations of a detector with the signature of reclaim2.footprint (empty list = all met)."""
    bases, afters, truth = make()
    base = R.baseline(bases)
    f = detect(base, afters, T, DROP, MINC)
    fails = []
    inner = np.zeros((N, N), bool)
    inner[13:32, 48:67] = True
    if not f[inner].all():
        fails.append("misses the interior of the water-to-land block")
    for name, sl in (("stable land", (slice(50, 71), slice(5, 26))), ("small patch", (slice(45, 47), slice(75, 78))),
                     ("tide on the newest date only", (slice(75, 86), slice(45, 61))), ("land to water", (slice(75, 86), slice(5, 26))),
                     ("land decline (never open water)", (slice(50, 71), slice(28, 38))),
                     ("small decline below the drop", (slice(50, 71), slice(42, 53)))):
        if f[sl].any():
            fails.append(f"flags {name}")
    if f[:, :4].any() or f[:, 86:].any():
        fails.append("flags stable cells at the edge")
    # only two usable after dates, the second one land-like over a tide patch: the median of 2 is half way, so only the
    # persistence rule (land-like on both dates) keeps the patch out
    f2 = detect(base, [afters[0], afters[2]], T, DROP, MINC)
    if f2[75:86, 45:61].any():
        fails.append("flags a patch that is land-like on one of two dates (persistence)")
    if not f2[inner].all():
        fails.append("misses the block when only two after dates exist")
    return fails


class ReclaimTests(unittest.TestCase):
    def test_correct_passes(self):
        self.assertEqual(check(detect_ok), [])

    def test_wrong_versions_fail(self):
        for name, fn in (("wrong sign", wrong_sign), ("no baseline condition", no_baseline_condition),
                         ("no minimum group", no_min_group), ("no persistence", no_persistence),
                         ("no open-water-origin condition", no_origin_condition)):
            with self.subTest(name):
                self.assertNotEqual(check(fn), [], f"{name} was not caught by the answer key")

    def test_offset_ignored_fails(self):
        # DN 3000 -> 0.2 and DN 1500 -> 0.05 after the -0.1 offset: MNDWI = 0.15 / 0.25 = 0.6; without the offset it would be 0.333
        self.assertAlmostEqual(float(R.mndwi(np.array([3000]), np.array([1500]))[0]), 0.6, places=6)
        self.assertNotAlmostEqual(float(R.mndwi(np.array([3000]), np.array([1500]), offset=0.0)[0]), 0.6, places=3)

    def test_no_data_is_nan(self):
        self.assertTrue(np.isnan(R.mndwi(np.array([0]), np.array([1500]))[0]))

    def test_baseline_needs_two_values(self):
        a = np.array([[0.3, np.nan], [0.1, 0.2]])
        b = np.array([[0.5, np.nan], [np.nan, 0.4]])
        out = R.baseline([a, b])
        self.assertAlmostEqual(out[0, 0], 0.4)
        self.assertTrue(np.isnan(out[0, 1]) and np.isnan(out[1, 0]))
        self.assertAlmostEqual(out[1, 1], 0.3)

    def test_needs_two_after_dates(self):
        bases, afters, _ = make()
        f = R.footprint(R.baseline(bases), afters[:1], T, DROP, MINC)
        self.assertFalse(f.any())

    def test_month_ends(self):
        self.assertEqual(R.month_ends("2025-11", "2026-02"), ["2025-11", "2025-12", "2026-01", "2026-02"])

    def test_cloudy_cells_are_not_flagged(self):
        bases, afters, _ = make()
        a2 = [x.copy() for x in afters]
        for x in a2:
            x[10:35, 45:70] = np.nan                    # cloud on the whole block on every after date
        f = R.footprint(R.baseline(bases), a2, T, DROP, MINC)
        self.assertFalse(f[10:35, 45:70].any())


if __name__ == "__main__":
    unittest.main()
