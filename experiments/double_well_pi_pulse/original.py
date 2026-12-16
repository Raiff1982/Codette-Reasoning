import numpy as np
from scipy import sparse
from scipy.sparse.linalg import eigsh, spsolve

# 1. 2D spatial grid
L_max = 6.0
Nx, Ny = 90, 80
x = np.linspace(-L_max, L_max, Nx)
y = np.linspace(-L_max, L_max, Ny)
dx = x[1] - x[0]
dy = y[1] - y[0]
dA = dx * dy
X, Y = np.meshgrid(x, y, indexing="ij")
x_flat = X.ravel()

# 2. Sparse 1D second-derivative helper
def d2_1d(n: int, h: float) -> sparse.csc_matrix:
    main = np.full(n, -2.0 / (h ** 2))
    off = np.ones(n - 1) / (h ** 2)
    return sparse.diags([off, main, off], offsets=[-1, 0, 1], format="csc")

D2x = d2_1d(Nx, dx)
D2y = d2_1d(Ny, dy)
Ix = sparse.eye(Nx, format="csc")
Iy = sparse.eye(Ny, format="csc")

# 3. Base 2D double-well + weak static tilt (eps)
alpha = 0.25
a = 1.5
omega_y = 1.0
eps = 0.005  # small tilt keeps eigenstates well-coupled across the barrier

T_2d = -0.5 * (sparse.kron(D2x, Iy, format="csc") + sparse.kron(Ix, D2y, format="csc"))
V_static = (alpha * ((X ** 2 - a ** 2) ** 2) + 0.5 * (omega_y ** 2) * (Y ** 2) - eps * X).ravel()
H_static = (T_2d + sparse.diags(V_static, format="csc")).tocsc()

# 4. Solve lowest eigenstates and normalize on the 2D grid (integral |psi|^2 dx dy = 1)
evals, evecs = eigsh(H_static, k=4, which="SM")
order = np.argsort(evals)
evals = evals[order]
evecs = evecs[:, order]

psi_0 = evecs[:, 0] / np.sqrt(np.sum(np.abs(evecs[:, 0]) ** 2) * dA)
psi_1 = evecs[:, 1] / np.sqrt(np.sum(np.abs(evecs[:, 1]) ** 2) * dA)
delta_E = float(evals[1] - evals[0])

# Transition dipole matrix element <psi_0 | x | psi_1> and permanent dipoles
mu_01 = float(np.real(np.vdot(psi_0, x_flat * psi_1)) * dA)
mu_00 = float(np.real(np.vdot(psi_0, x_flat * psi_0)) * dA)
mu_11 = float(np.real(np.vdot(psi_1, x_flat * psi_1)) * dA)

print(f"E0 = {evals[0]:.6f}, E1 = {evals[1]:.6f}, Delta_E = {delta_E:.6f}")
print(f"Transition dipole <psi_0|x|psi_1>: {mu_01:.6f}")
print(f"Permanent dipoles <0|x|0>={mu_00:.6f}, <1|x|1>={mu_11:.6f}")

# 5. Calibrate Gaussian pi-pulse amplitude for two-level transition |psi_0> <-> |psi_1>
sigma_t = 3.0
t0 = 4.0 * sigma_t
T_total = 8.0 * sigma_t
dt = 0.02

A_pi = np.pi / (abs(mu_01) * sigma_t * np.sqrt(2.0 * np.pi))
print(f"Calibrated pi-pulse amplitude A_pi: {A_pi:.6f} (sigma_t={sigma_t}, T_total={T_total})")

# 6. Propagate starting in |psi_0> (or left-localized superposition (|psi_0> - |psi_1>)/sqrt(2))
n_steps = int(round(T_total / dt))
I_2d = sparse.eye(Nx * Ny, format="csc", dtype=np.complex128)
x_op = sparse.diags(x_flat, format="csc")

# Start in ground state |psi_0> to verify clean inversion into |psi_1>
psi = psi_0.astype(np.complex128).copy()

for step in range(n_steps):
    t_mid = (step + 0.5) * dt
    envelope = np.exp(-0.5 * ((t_mid - t0) / sigma_t) ** 2)
    drive_factor = -A_pi * envelope * np.cos(delta_E * t_mid)
    H_mid = H_static + drive_factor * x_op

    A_lhs = (I_2d + 0.5j * dt * H_mid).tocsc()
    A_rhs = (I_2d - 0.5j * dt * H_mid).tocsc()
    psi = spsolve(A_lhs, A_rhs @ psi)

p0_final = float(np.abs(np.vdot(psi_0, psi) * dA) ** 2)
p1_final = float(np.abs(np.vdot(psi_1, psi) * dA) ** 2)
norm_final = float(np.sum(np.abs(psi) ** 2) * dA)

print(f"Post-pulse populations: P0(T)={p0_final:.4f}, P1(T)={p1_final:.4f}, Norm={norm_final:.8f}")
