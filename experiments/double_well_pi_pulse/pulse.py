"""Double-well pi-pulse, with a regime check before the calibration is trusted.

Jonathan's script is beside this file, unchanged, as ``original.py``. This
version keeps his physics and his calibration formula and changes three things:

1. ``sigma_t`` is a parameter (default 10.0, his was 3.0). With his value the
   carrier makes about one cycle over the whole pulse, the pulse's spread in
   frequency (1/sigma = 0.33) is wider than the transition (dE = 0.261), and the
   pi-pulse formula, which assumes many cycles, transfers about half:
   P1 = 0.465 measured on the full grid (2026-12-16).
2. ``regime_check`` reports dE*sigma before the calibration is used, and says
   plainly when the formula is outside the range it assumes.
3. ``propagate_eigenbasis`` runs the same drive in the lowest k eigenstates,
   which reproduces the full grid (0.464 against 0.465) in seconds. The
   full-grid Crank-Nicolson propagation is kept for checking.

Stock parts, said plainly: finite differences, ``eigsh`` with shift-invert,
Crank-Nicolson, and the rotating-wave pi-pulse area. All textbook.

Nothing runs on import. ``python experiments/double_well_pi_pulse/pulse.py``
prints the full-grid run; add ``--fast`` for the eigenbasis version, and
``--sigma 3`` to reproduce the original result.
"""
from __future__ import annotations

import argparse
from dataclasses import dataclass

import numpy as np
from scipy import sparse
from scipy.linalg import expm
from scipy.sparse.linalg import eigsh, spsolve

# Below this, the carrier makes too few cycles under the pulse for the
# rotating-wave calibration to be trusted. The scan in README.md shows
# dE*sigma = 0.8 -> P1 0.46, 2.6 -> 0.995, 5.2 -> 0.998.
MIN_CYCLES_PRODUCT = 2.5


@dataclass
class DoubleWell:
    L_max: float = 6.0
    Nx: int = 90
    Ny: int = 80
    alpha: float = 0.25
    a: float = 1.5
    omega_y: float = 1.0
    eps: float = 0.005

    def build(self):
        x = np.linspace(-self.L_max, self.L_max, self.Nx)
        y = np.linspace(-self.L_max, self.L_max, self.Ny)
        dx, dy = x[1] - x[0], y[1] - y[0]
        self.dA = dx * dy
        X, Y = np.meshgrid(x, y, indexing="ij")
        self.x_flat = X.ravel()

        def d2(n, h):
            off = np.ones(n - 1) / h ** 2
            return sparse.diags([off, np.full(n, -2.0 / h ** 2), off], [-1, 0, 1], format="csc")

        T = -0.5 * (sparse.kron(d2(self.Nx, dx), sparse.eye(self.Ny), format="csc")
                    + sparse.kron(sparse.eye(self.Nx), d2(self.Ny, dy), format="csc"))
        V = (self.alpha * (X ** 2 - self.a ** 2) ** 2 + 0.5 * self.omega_y ** 2 * Y ** 2
             - self.eps * X).ravel()
        self.H = (T + sparse.diags(V, format="csc")).tocsc()
        return self

    def eigenstates(self, k: int = 4):
        # Shift-invert near the bottom of the spectrum (stock; more robust than
        # which="SM" on larger grids, same answer here).
        vals, vecs = eigsh(self.H, k=k, sigma=0.0, which="LM")
        o = np.argsort(vals)
        vals, vecs = vals[o], vecs[:, o]
        vecs = vecs / np.sqrt(np.sum(np.abs(vecs) ** 2, axis=0) * self.dA)
        return vals, vecs


def regime_check(delta_E: float, sigma_t: float) -> dict:
    """Is the rotating-wave pi-pulse calibration inside the range it assumes?"""
    product = delta_E * sigma_t
    ok = product >= MIN_CYCLES_PRODUCT
    return {
        "delta_E_times_sigma": round(product, 3),
        "carrier_cycles_in_window": round(delta_E * 8 * sigma_t / (2 * np.pi), 2),
        "pulse_bandwidth": round(1.0 / sigma_t, 4),
        "calibration_trusted": ok,
        "note": ("ok" if ok else
                 f"dE*sigma = {product:.2f} < {MIN_CYCLES_PRODUCT}: the pulse is too short "
                 f"for the rotating-wave calibration; expect incomplete transfer"),
    }


def pi_amplitude(mu_01: float, sigma_t: float) -> float:
    return float(np.pi / (abs(mu_01) * sigma_t * np.sqrt(2.0 * np.pi)))


def drive(t, A, sigma_t, delta_E):
    t0 = 4.0 * sigma_t
    return -A * np.exp(-0.5 * ((t - t0) / sigma_t) ** 2) * np.cos(delta_E * t)


def propagate_grid(w: DoubleWell, psi0, delta_E, A, sigma_t, dt=0.02):
    """Crank-Nicolson on the full grid, as in the original. Slow (minutes)."""
    n = int(round(8.0 * sigma_t / dt))
    I = sparse.eye(w.H.shape[0], format="csc", dtype=np.complex128)
    xo = sparse.diags(w.x_flat, format="csc")
    psi = psi0.astype(np.complex128).copy()
    for s in range(n):
        Hm = w.H + drive((s + 0.5) * dt, A, sigma_t, delta_E) * xo
        psi = spsolve((I + 0.5j * dt * Hm).tocsc(), (I - 0.5j * dt * Hm) @ psi)
    return psi


def propagate_eigenbasis(vals, vecs, x_flat, dA, delta_E, A, sigma_t, steps=4000):
    """Same drive in the lowest len(vals) eigenstates. Returns final amplitudes."""
    Xm = (vecs.T * x_flat) @ vecs * dA
    dt = 8.0 * sigma_t / steps
    c = np.zeros(len(vals), complex)
    c[0] = 1.0
    E = np.diag(vals)
    for s in range(steps):
        c = expm(-1j * dt * (E + drive((s + 0.5) * dt, A, sigma_t, delta_E) * Xm)) @ c
    return c


def fast_check(sigma_t: float = 10.0, eps: float = 0.005, k: int = 12) -> dict:
    """The whole check in one call: eigenstates, calibration, regime, transfer.

    Used by the benchmark question set and by her ``physics_check`` tool
    (both added 2026-12-16). Eigenbasis propagation, which reproduces the full
    grid within 0.001 at sigma 3 and 10.
    """
    w = DoubleWell(eps=eps).build()
    vals, vecs = w.eigenstates(k=k)
    dE = float(vals[1] - vals[0])
    mu = float(np.real(np.vdot(vecs[:, 0], w.x_flat * vecs[:, 1])) * w.dA)
    A = pi_amplitude(mu, sigma_t)
    c = propagate_eigenbasis(vals, vecs, w.x_flat, w.dA, dE, A, sigma_t)
    p0, p1 = float(abs(c[0]) ** 2), float(abs(c[1]) ** 2)
    return {
        "inputs": {"sigma_t": sigma_t, "eps": eps},
        "delta_E": round(dE, 6),
        "mu_01": round(abs(mu), 6),
        "A_pi": round(A, 6),
        "regime": regime_check(dE, sigma_t),
        "P0": round(p0, 4),
        "P1": round(p1, 4),
        "leak": float(f"{max(0.0, 1 - p0 - p1):.1e}"),
        "method": "12-state eigenbasis; matches the full grid within 0.001 at sigma 3 and 10",
    }


def main(argv=None):
    p = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    p.add_argument("--sigma", type=float, default=10.0)
    p.add_argument("--fast", action="store_true", help="eigenbasis propagation (12 states)")
    p.add_argument("--eps", type=float, default=0.005, help="static tilt")
    p.add_argument("--json", action="store_true", help="print fast_check() as JSON and exit")
    args = p.parse_args(argv)
    if args.json:
        import json
        print(json.dumps(fast_check(args.sigma, args.eps)))
        return

    w = DoubleWell(eps=args.eps).build()
    vals, vecs = w.eigenstates(k=12 if args.fast else 4)
    dE = float(vals[1] - vals[0])
    mu = float(np.real(np.vdot(vecs[:, 0], w.x_flat * vecs[:, 1])) * w.dA)
    A = pi_amplitude(mu, args.sigma)
    print(f"Delta_E = {dE:.6f}  mu_01 = {mu:.6f}  A_pi = {A:.6f}  sigma_t = {args.sigma}")
    print("regime:", regime_check(dE, args.sigma))

    if args.fast:
        c = propagate_eigenbasis(vals, vecs, w.x_flat, w.dA, dE, A, args.sigma)
        p0, p1 = abs(c[0]) ** 2, abs(c[1]) ** 2
        print(f"eigenbasis: P0 = {p0:.4f}  P1 = {p1:.4f}  leak = {1 - p0 - p1:.1e}")
    else:
        psi = propagate_grid(w, vecs[:, 0], dE, A, args.sigma)
        p0 = abs(np.vdot(vecs[:, 0], psi) * w.dA) ** 2
        p1 = abs(np.vdot(vecs[:, 1], psi) * w.dA) ** 2
        norm = float(np.sum(np.abs(psi) ** 2) * w.dA)
        print(f"full grid: P0 = {p0:.4f}  P1 = {p1:.4f}  Norm = {norm:.8f}")


if __name__ == "__main__":
    main()
