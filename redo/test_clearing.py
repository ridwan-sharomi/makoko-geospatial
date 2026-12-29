"""Answer-key test (U10, R17 to R19): a synthetic scene stack with known truth. It must pass on redo/clearing.py and fail on
three deliberately wrong detectors (wrong sign, no built-up condition, no minimum group size).
Run: python -I redo/test_clearing.py -v     (from the worktree root)"""
import sys
import unittest
import numpy as np
sys.path.insert(0, ".")
from redo import clearing as C

N = 90
DROP, MINC = 3, 9


def make(seed=5):
    """Truth layout (rows, cols): built-up land everywhere except a water strip (cols 60-89).
    Block K (rows 10-34, cols 10-34): built before, water after            -> cleared (truth True)
    Strip W2 (rows 50-80, cols 62-88): water before, 5 dB darker after      -> NOT cleared (was never built)
    Holes: six 3 x 3-cell holes in built land (a few houses) -> NOT cleared (group below the minimum size of 9)
    Block R (rows 40-65, cols 5-30): built before and after                  -> NOT cleared (stable)"""
    rng = np.random.default_rng(seed)
    base = np.full((N, N), 0.30)
    base[:, 60:] = 0.012
    after = base.copy()
    truth = np.zeros((N, N), bool)
    after[10:35, 10:35] = 0.012
    truth[10:35, 10:35] = True
    after[50:80, 62:88] *= 0.316
    for r, c in [(45, 8), (45, 20), (58, 8), (58, 20), (70, 8), (70, 40)]:   # small holes 3 x 3 cells, well apart
        after[r:r + 3, c:c + 3] = 0.012
    def scenes(m):
        out = []
        for _ in range(3):
            speckle = rng.gamma(shape=4.0, scale=0.25, size=(N, N))     # unit-mean multiplicative noise, 4 looks
            out.append(m * speckle)
        return out
    mask = [np.ones((N, N), bool)] * 3
    return scenes(base), scenes(after), mask, truth


def wrong_sign(b, a, t, d, m):
    return C.cleared(a, b, t, d, m)                    # arguments swapped: flags brightening, not loss


def no_built_condition(b, a, t, d, m):
    return C.cleared(b, a, -99.0, d, m)               # every cell counts as built-up before


def no_min_group(b, a, t, d, m):
    return C.cleared(b, a, t, d, 1)


def check(detect):
    """Return a list of failed expectations for a detector with the signature of clearing.cleared."""
    bs, as_, mask, truth = make()
    b = C.to_db(C.composite_linear(bs, mask))
    a = C.to_db(C.composite_linear(as_, mask))
    t = C.t_built(b)
    flag = detect(b, a, t, DROP, MINC)
    fails = []
    inner = np.zeros((N, N), bool); inner[13:32, 13:32] = True
    if flag[inner].mean() < 0.9:
        fails.append(f"missed: only {flag[inner].mean():.2f} of the cleared block interior found")
    outside = ~np.zeros((N, N), bool)
    outside[5:40, 5:40] = False                            # ignore block K and its edge
    fp = flag[outside].sum()
    if fp > 0:
        fails.append(f"false detections outside the cleared block: {int(fp)} cells")
    return fails


class AnswerKey(unittest.TestCase):
    def test_correct_code_passes(self):
        self.assertEqual(check(C.cleared), [])

    def test_wrong_sign_fails(self):
        self.assertNotEqual(check(wrong_sign), [])

    def test_no_built_condition_fails(self):
        self.assertNotEqual(check(no_built_condition), [])

    def test_no_min_group_fails(self):
        self.assertNotEqual(check(no_min_group), [])

    def test_grouping(self):
        g = C.group_by_n(list(range(10)), 3)
        self.assertEqual([len(x) for x in g], [3, 3, 4])
        self.assertEqual(sum(g, []), list(range(10)))
        self.assertEqual(C.group_by_n([1, 2], 3), [[1, 2]])

    def test_data_mask_excludes_cells(self):
        bs, _, mask, _ = make()
        m2 = [x.copy() for x in mask]; m2[1][20, 20] = False
        lin = C.composite_linear(bs, m2)
        self.assertTrue(np.isnan(lin[19:22, 19:22]).all())     # the whole 3 x 3 neighbourhood is invalid
        self.assertTrue(np.isfinite(lin[40, 40]))


if __name__ == "__main__":
    unittest.main()
