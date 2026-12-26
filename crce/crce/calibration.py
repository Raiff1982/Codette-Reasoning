"""Adaptive Epistemic Doubt Calibration. Jonathan Harrison's proposal, 2026-12-26: learn from past errors how much to trust a stated doubt.

calibrated doubt = g(stated doubt, x), where x describes the situation. His list of what x could hold, and what is used here:
  dependency history                    how often the thing changed without the answer moving, and how often this conclusion's named things moved it
  novelty                               how little has been seen of this conclusion so far
  contradiction frequency               how often its answer moved and the cause stayed unclear
  previous dependency discovery failures  how often something unnamed turned out to matter, for this conclusion and overall
  evidence reliability                  not used yet: nothing here measures it
  consequences of a wrong conclusion    deliberately NOT part of x. How bad a mistake would be does not make it more likely. It belongs in how much
                                        doubt is accepted, which can be set for each conclusion, and safety accepts none

DID NOT PASS ITS TEST (trials/README.md): still too confident, and worse than no calibration in a world with more left unnamed.

g is logistic regression, a stock method, chosen because its few weights can be read. It learns only from spot checks: things picked at random, tested on
purpose by changing them. Checks made only where doubt was already high would teach it nothing about its blind spots.
"""
import math

FEATURES = ("stated doubt", "times silent", "own things move it", "seen little", "unclear moves", "found here", "found overall")


def features(doubt, name: str, thing: str) -> list:
    """What the calibrator sees about one unnamed thing. `doubt` is a CalibratedDoubt."""
    p = min(max(doubt.stated(name, thing), 1e-4), 1 - 1e-4)
    own = [(m, n) for (c, _), (m, n) in doubt._named.items() if c == name]
    moves, seen = sum(m for m, _ in own), sum(n for _, n in own)
    here = sum(c == name for c, _ in doubt._found)
    return [math.log(p / (1 - p)), math.log1p(doubt._silent[name, thing]), (moves + 1) / (seen + 2), 1 / (1 + seen), math.log1p(doubt._unclear.get(name, 0)),
            math.log1p(here), len(doubt._found) / max(1, len(doubt._silent))]


class Calibrator:
    def __init__(self):
        self.weights = None

    def fit(self, rows, matters, keep_small: float = 1.0) -> "Calibrator":
        """rows: features() of things that were spot-checked. matters: whether the check moved the answer. Newton's method with a small ridge."""
        n, k = len(rows), len(rows[0])
        if n < 50 or not 5 <= sum(matters) <= n - 5:
            raise ValueError("too few spot checks to learn from: at least 50, with 5 of each outcome")
        self.mean = [sum(r[j] for r in rows) / n for j in range(k)]
        self.spread = [math.sqrt(sum((r[j] - self.mean[j]) ** 2 for r in rows) / n) or 1.0 for j in range(k)]
        X, w = [[1.0] + self._scale(r) for r in rows], [0.0] * (k + 1)
        for _ in range(30):
            P = [self._share(sum(a * b for a, b in zip(w, x))) for x in X]
            g = [sum((p - y) * x[i] for p, y, x in zip(P, matters, X)) + (keep_small * w[i] if i else 0) for i in range(k + 1)]
            H = [[sum(p * (1 - p) * x[i] * x[j] for p, x in zip(P, X)) + (keep_small if i == j and i else 1e-9 if i == j else 0) for j in range(k + 1)] for i in range(k + 1)]
            step = self._solve(H, g)
            w = [a - b for a, b in zip(w, step)]
            if max(map(abs, step)) < 1e-6:
                break
        self.weights = w
        return self

    def __call__(self, row) -> float:
        if self.weights is None:
            raise ValueError("not fitted")
        return self._share(sum(a * b for a, b in zip(self.weights, [1.0] + self._scale(row))))

    def _scale(self, r):
        return [(v - m) / s for v, m, s in zip(r, self.mean, self.spread)]

    @staticmethod
    def _share(z):
        return 1 / (1 + math.exp(-max(-35, min(35, z))))

    @staticmethod
    def _solve(H, g):
        A = [row[:] + [b] for row, b in zip(H, g)]
        n = len(A)
        for i in range(n):
            p = max(range(i, n), key=lambda r: abs(A[r][i]))
            A[i], A[p] = A[p], A[i]
            for r in range(n):
                if r != i:
                    f = A[r][i] / A[i][i]
                    A[r] = [a - f * b for a, b in zip(A[r], A[i])]
        return [A[i][n] / A[i][i] for i in range(n)]
