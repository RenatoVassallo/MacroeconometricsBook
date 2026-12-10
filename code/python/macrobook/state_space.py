"""Linear Gaussian state-space models: Kalman filter, smoother and simulator.

The model, in the notation of the book (chapter 7),

    y_t     = Z alpha_t + e_t,              e_t ~ N(0, R)        (measurement)
    alpha_t = c + F alpha_{t-1} + w_t,      w_t ~ N(0, Q_t)      (transition)

with `y_t` (n x 1), the state `alpha_t` (m x 1) and `alpha_0 ~ N(a0, P0)`.
`Q` may be a single (m, m) matrix or a (T, m, m) sequence, which is what the
pandemic variance scales of chapter 8 need; `Z` may likewise be (n, m) or
(T, n, m), as in a regression with time-varying coefficients. Missing
observations are NaN in `y`: the filter skips the update and the smoother
interpolates them.

Everything is written for clarity over speed: a loop over time with small
dense matrices, which is also the fastest option for the state dimensions of
the book (one to a few dozen).
"""

from __future__ import annotations

import numpy as np


def _as_2d(y) -> np.ndarray:
    y = np.asarray(y, dtype=float)
    return y[:, None] if y.ndim == 1 else y


def _q_at(Q: np.ndarray, t: int) -> np.ndarray:
    return Q[t] if Q.ndim == 3 else Q


def _z_at(Z: np.ndarray, t: int) -> np.ndarray:
    return Z[t] if Z.ndim == 3 else Z


def _psd_sqrt(S: np.ndarray) -> np.ndarray:
    """Square root of a symmetric PSD matrix (eigenvalues clipped at zero)."""
    S = (S + S.T) / 2
    values, vectors = np.linalg.eigh(S)
    return vectors * np.sqrt(np.clip(values, 0.0, None))


# ---------------------------------------------------------------- filtering
def kalman_filter(y, Z, F, R, Q, a0, P0, c=None) -> dict:
    """Forward recursion: predicted and filtered moments plus the likelihood.

    Returns a dict with `a_pred` (T, m) and `P_pred` (T, m, m), the moments of
    alpha_t given y_{1:t-1}; `a_filt` and `P_filt`, given y_{1:t}; the
    innovations `v` (T, n) and their covariances `Omega` (T, n, n); and
    `loglik`, the sum of the per-period contributions `loglik_t` of the
    prediction error decomposition. Periods with a missing observation
    contribute zero to the likelihood.
    """
    y = _as_2d(y)
    Z = np.asarray(Z, dtype=float)
    Z = np.atleast_2d(Z) if Z.ndim < 3 else Z
    F = np.atleast_2d(np.asarray(F, dtype=float))
    R = np.atleast_2d(np.asarray(R, dtype=float))
    Q = np.asarray(Q, dtype=float)
    T, n = y.shape
    m = F.shape[0]
    c = np.zeros(m) if c is None else np.asarray(c, dtype=float)
    a0 = np.asarray(a0, dtype=float).reshape(m)
    P0 = np.atleast_2d(np.asarray(P0, dtype=float))

    a_pred = np.empty((T, m))
    P_pred = np.empty((T, m, m))
    a_filt = np.empty((T, m))
    P_filt = np.empty((T, m, m))
    v = np.full((T, n), np.nan)
    Omega = np.full((T, n, n), np.nan)
    loglik_t = np.zeros(T)
    log2pi = np.log(2 * np.pi)

    a, P = a0, P0
    for t in range(T):
        # prediction: alpha_t | y_{1:t-1}
        a = c + F @ a
        P = F @ P @ F.T + _q_at(Q, t)
        a_pred[t], P_pred[t] = a, P
        observed = ~np.isnan(y[t])
        Zt = _z_at(Z, t)
        if n == 1 and observed[0]:
            # scalar observation: the same formulas without matrix inverses
            PZ = P @ Zt[0]
            v_t = y[t, 0] - Zt[0] @ a
            Om = Zt[0] @ PZ + R[0, 0]
            K = PZ / Om
            a = a + K * v_t
            P = P - np.outer(K, PZ)
            P = (P + P.T) / 2
            loglik_t[t] = -0.5 * (log2pi + np.log(Om) + v_t * v_t / Om)
            v[t, 0] = v_t
            Omega[t, 0, 0] = Om
        elif observed.any():
            Zt = Zt[observed]
            Rt = R[np.ix_(observed, observed)]
            v_t = y[t, observed] - Zt @ a
            Om = Zt @ P @ Zt.T + Rt
            K = P @ Zt.T @ np.linalg.inv(Om)
            a = a + K @ v_t
            P = P - K @ Zt @ P
            P = (P + P.T) / 2
            sign, logdet = np.linalg.slogdet(Om)
            loglik_t[t] = -0.5 * (observed.sum() * log2pi + logdet
                                  + v_t @ np.linalg.solve(Om, v_t))
            v[t, observed] = v_t
            Omega[t][np.ix_(observed, observed)] = Om
        a_filt[t], P_filt[t] = a, P
    return {"a_pred": a_pred, "P_pred": P_pred, "a_filt": a_filt,
            "P_filt": P_filt, "v": v, "Omega": Omega,
            "loglik": float(loglik_t.sum()), "loglik_t": loglik_t,
            "F": F, "c": c, "a0": a0, "P0": P0}


def loglik(y, Z, F, R, Q, a0, P0, c=None) -> float:
    """Log-likelihood by the prediction error decomposition."""
    return kalman_filter(y, Z, F, R, Q, a0, P0, c)["loglik"]


# ---------------------------------------------------------------- smoothing
def kalman_smoother(filt: dict) -> dict:
    """Backward recursion (Rauch, Tung and Striebel): alpha_t given y_{1:T}.

    Takes the output of `kalman_filter` and returns `a_smooth` (T, m) and
    `P_smooth` (T, m, m).
    """
    a_filt, P_filt = filt["a_filt"], filt["P_filt"]
    a_pred, P_pred = filt["a_pred"], filt["P_pred"]
    F = filt["F"]
    T, m = a_filt.shape
    a_smooth = np.empty((T, m))
    P_smooth = np.empty((T, m, m))
    a_smooth[-1], P_smooth[-1] = a_filt[-1], P_filt[-1]
    for t in range(T - 2, -1, -1):
        G = _solve_right(P_filt[t] @ F.T, P_pred[t + 1])
        a_smooth[t] = a_filt[t] + G @ (a_smooth[t + 1] - a_pred[t + 1])
        P_smooth[t] = P_filt[t] + G @ (P_smooth[t + 1] - P_pred[t + 1]) @ G.T
    return {"a_smooth": a_smooth, "P_smooth": P_smooth}


def smooth(y, Z, F, R, Q, a0, P0, c=None) -> dict:
    """Filter and smooth in one call; returns both dictionaries merged."""
    filt = kalman_filter(y, Z, F, R, Q, a0, P0, c)
    return {**filt, **kalman_smoother(filt)}


# --------------------------------------------------------------- simulation
def simulation_smoother(filt: dict, Q, rng=None,
                        include_initial: bool = False) -> np.ndarray:
    """One draw of the state path alpha_{1:T} given y_{1:T} (Carter and Kohn).

    Draws alpha_T from its filtered distribution and then, backwards,
    alpha_t from its distribution conditional on alpha_{t+1} and y_{1:t}.
    The conditional covariance can be singular when some element of the
    state is a lag of another (the companion form), so the draw uses a
    symmetric square root instead of a Cholesky factor. Returns (T, m), or
    (T + 1, m) with the draw of alpha_0 in the first row when
    `include_initial` is set.
    """
    rng = np.random.default_rng() if rng is None else rng
    a_filt, P_filt = filt["a_filt"], filt["P_filt"]
    F, c = filt["F"], filt["c"]
    Q = np.asarray(Q, dtype=float)
    T, m = a_filt.shape
    # row t of these arrays holds the moments of alpha_t given y_{1:t};
    # row 0 those of alpha_0
    a_all = np.vstack([filt["a0"][None, :], a_filt])
    P_all = np.concatenate([filt["P0"][None], P_filt])
    draw = np.empty((T + 1, m))
    draw[-1] = a_all[-1] + _psd_sqrt(P_all[-1]) @ rng.standard_normal(m)
    for t in range(T - 1, -1, -1):
        PF = P_all[t] @ F.T
        P_next = F @ PF + _q_at(Q, t)             # Q of the transition to t+1
        G = _solve_right(PF, P_next)              # P_t F' P_{t+1|t}^-1
        mean = a_all[t] + G @ (draw[t + 1] - c - F @ a_all[t])
        cov = P_all[t] - G @ PF.T
        draw[t] = mean + _psd_sqrt(cov) @ rng.standard_normal(m)
    return draw if include_initial else draw[1:]


def _solve_right(A: np.ndarray, B: np.ndarray) -> np.ndarray:
    """A @ inv(B) for symmetric B, with a pseudo-inverse if B is singular."""
    try:
        return np.linalg.solve(B, A.T).T
    except np.linalg.LinAlgError:
        return A @ np.linalg.pinv(B)


# ----------------------------------------------------------------- helpers
def companion_ar(phi) -> np.ndarray:
    """Transition matrix of an AR(p) written in state-space form."""
    phi = np.atleast_1d(np.asarray(phi, dtype=float))
    p = len(phi)
    F = np.zeros((p, p))
    F[0] = phi
    if p > 1:
        F[1:, :-1] = np.eye(p - 1)
    return F


def stationary_covariance(F, Q) -> np.ndarray:
    """Unconditional covariance of a stationary state: vec(P) = (I - F kron F)^-1 vec(Q)."""
    F = np.atleast_2d(np.asarray(F, dtype=float))
    Q = np.atleast_2d(np.asarray(Q, dtype=float))
    m = F.shape[0]
    vec = np.linalg.solve(np.eye(m * m) - np.kron(F, F), Q.flatten(order="F"))
    return vec.reshape((m, m), order="F")


def simulate(Z, F, R, Q, a0, T, c=None, seed=None):
    """Simulate (y, alpha) from the model for `T` periods, starting at `a0`."""
    rng = np.random.default_rng(seed)
    Z = np.asarray(Z, dtype=float)
    Z = np.atleast_2d(Z) if Z.ndim < 3 else Z
    F = np.atleast_2d(np.asarray(F, dtype=float))
    R = np.atleast_2d(np.asarray(R, dtype=float))
    Q = np.asarray(Q, dtype=float)
    n, m = Z.shape[-2:]
    c = np.zeros(m) if c is None else np.asarray(c, dtype=float)
    alpha = np.empty((T, m))
    y = np.empty((T, n))
    a = np.asarray(a0, dtype=float).reshape(m)
    for t in range(T):
        a = c + F @ a + _psd_sqrt(_q_at(Q, t)) @ rng.standard_normal(m)
        alpha[t] = a
        y[t] = _z_at(Z, t) @ a + _psd_sqrt(R) @ rng.standard_normal(n)
    return y.squeeze(), alpha
