"""Trend-cycle decomposition: mechanical filters and unobserved components.

The unobserved-components (UC) model of chapter 8, with `y_t` the log of
output times 100,

    y_t   = tau_t + c_t                                   trend plus cycle
    tau_t = tau_{t-1} + g_{t-1} + eta_t,                  eta_t  ~ N(0, s2_eta)
    g_t   = rho_g g_{t-1} + (1 - rho_g) gbar + zeta_t,    zeta_t ~ N(0, s2_zeta)
    c_t   = phi_1 c_{t-1} + phi_2 c_{t-2} + eps_t,        eps_t  ~ N(0, s2_eps)

is written in state-space form with the state alpha_t = (tau_t, g_t, c_t,
c_{t-1}) and estimated with the tools of `state_space.py`: by maximum
likelihood (Clark, 1987) or by Gibbs sampling with the simulation smoother of
Carter and Kohn (1994). With `rho_g = 1` the trend growth is a random walk
(Clark's specification); with `phi = 0`, no level shock and a fixed variance
ratio `s2_eps / s2_zeta = lam` the smoothed trend is the Hodrick-Prescott
trend (Harvey and Jaeger, 1993). The variances can be scaled period by period
by the pandemic paths of Lenza and Primiceri (2022), sampled on a grid.

Also here: the HP filter solved directly as a penalised regression, the
regression filter of Hamilton (2018), the Beveridge-Nelson decomposition from
an AR(p) in first differences, and the turning-point rules of Harding and
Pagan (2002) for dating cycles.

Parameter dictionaries use the keys `phi` (length 2), `rho_g`, `gbar`,
`s2_eta`, `s2_zeta`, `s2_eps`; `lam_eta`, `lam_zeta`, `lam_eps` are optional
(T,) variance-scale paths.
"""

from __future__ import annotations

import numpy as np
from scipy.optimize import minimize
from scipy.sparse import diags, identity
from scipy.sparse.linalg import spsolve
from scipy.stats import truncnorm

from . import state_space as ss

# ----------------------------------------------------------------- filters


def hp_filter(y, lam: float = 1600.0):
    """Hodrick-Prescott trend and cycle, solving (I + lam D'D) tau = y."""
    y = np.asarray(y, dtype=float).ravel()
    T = len(y)
    D = diags([1.0, -2.0, 1.0], [0, 1, 2], shape=(T - 2, T))
    A = identity(T, format="csc") + lam * (D.T @ D)
    trend = spsolve(A.tocsc(), y)
    return trend, y - trend


def hamilton_filter(y, h: int = 8, p: int = 4):
    """Hamilton (2018): the cycle is the residual of y_{t+h} on y_t..y_{t-p+1}.

    Returns (trend, cycle) aligned with `y`; the first h + p - 1 entries are
    NaN because the regression needs p lags and an h-step-ahead target.
    """
    y = np.asarray(y, dtype=float).ravel()
    T = len(y)
    X = np.column_stack([np.ones(T - h - p + 1)]
                        + [y[p - 1 - j: T - h - j] for j in range(p)])
    target = y[h + p - 1:]
    beta, *_ = np.linalg.lstsq(X, target, rcond=None)
    trend = np.full(T, np.nan)
    trend[h + p - 1:] = X @ beta
    return trend, y - trend


def beveridge_nelson(y, p: int = 2, fit_end: int | None = None):
    """Beveridge-Nelson trend and cycle from an AR(p) for the first difference.

    The trend is the long-run forecast of y net of deterministic growth,
    y_t + sum_{j>=1} (E_t[dy_{t+j}] - mu); with the companion form F of the
    demeaned growth x_t, the cycle is -e_1' F (I - F)^-1 x_t. The AR(p) is
    fitted by OLS on y[:fit_end] (the whole sample by default) and applied
    to every period. Returns (trend, cycle, phi, mu) with the series
    aligned with `y` (NaN for the first p entries).
    """
    y = np.asarray(y, dtype=float).ravel()
    dy = np.diff(y)
    d = dy if fit_end is None else dy[:fit_end - 1]
    X = np.column_stack([np.ones(len(d) - p)]
                        + [d[p - 1 - j: len(d) - 1 - j] for j in range(p)])
    beta, *_ = np.linalg.lstsq(X, d[p:], rcond=None)
    phi = beta[1:]
    mu = beta[0] / (1 - phi.sum())
    F = ss.companion_ar(phi)
    weights = -np.linalg.solve((np.eye(p) - F).T, F[0])   # -e1' F (I - F)^-1
    cycle = np.full(len(y), np.nan)
    for t in range(p, len(y)):
        x = dy[t - p: t][::-1] - mu            # dy_t, ..., dy_{t-p+1}
        cycle[t] = weights @ x
    return y - cycle, cycle, phi, float(mu)


# ------------------------------------------------------------------ dating


def turning_points(x, k: int = 2):
    """Local peaks and troughs of `x` (Bry-Boschan rule).

    A peak at t is a value higher than every value in the k periods before
    and after it; a trough, lower. Peaks and troughs must alternate: of two
    consecutive peaks only the higher survives. Returns a list of
    (index, +1 for a peak / -1 for a trough).
    """
    x = np.asarray(x, dtype=float)
    T = len(x)
    candidates = []
    for t in range(k, T - k):
        window = x[t - k: t + k + 1]
        if x[t] == window.max() and (window < x[t]).sum() == 2 * k:
            candidates.append((t, 1))
        elif x[t] == window.min() and (window > x[t]).sum() == 2 * k:
            candidates.append((t, -1))
    return _alternate(candidates, x)


def _alternate(points, x):
    out = []
    for t, s in points:
        if out and out[-1][1] == s:
            t_prev = out[-1][0]
            better = (s > 0 and x[t] >= x[t_prev]) or (s < 0 and x[t] <= x[t_prev])
            out[-1] = (t if better else t_prev, s)
        else:
            out.append((t, s))
    return out


def censor(points, x, min_phase: int = 2, min_cycle: int = 5):
    """Harding-Pagan duration censoring: phases of at least `min_phase`
    periods and full cycles of at least `min_cycle`, restoring alternation
    after each removal."""
    x = np.asarray(x, dtype=float)
    points = list(points)
    changed = True
    while changed and len(points) > 1:
        changed = False
        for i in range(len(points) - 1):
            if points[i + 1][0] - points[i][0] < min_phase:
                a, b = points[i], points[i + 1]
                drop = i if abs(x[a[0]]) < abs(x[b[0]]) else i + 1
                points.pop(drop)
                points = _alternate(points, x)
                changed = True
                break
        if not changed:
            for i in range(len(points) - 2):
                if points[i + 2][0] - points[i][0] < min_cycle:
                    points.pop(i + 1)
                    points = _alternate(points, x)
                    changed = True
                    break
    return points


def phases(points, T: int, kind: int = -1):
    """Spans (start, end) of the phases that END at a point of type `kind`:
    with kind = -1, contractions (from a peak to the next trough)."""
    spans = []
    for (t0, s0), (t1, s1) in zip(points[:-1], points[1:]):
        if s1 == kind:
            spans.append((t0, t1))
    return spans


# --------------------------------------------------------- state-space form


def uc_system(params: dict, T: int):
    """Matrices (Z, F, c, R, Q) of the UC model for `T` periods.

    Q is (T, 4, 4) when any variance-scale path is present, (4, 4) otherwise.
    """
    phi1, phi2 = params["phi"]
    rho, gbar = params["rho_g"], params["gbar"]
    Z = np.array([[1.0, 0.0, 1.0, 0.0]])
    F = np.array([[1.0, 1.0, 0.0, 0.0],
                  [0.0, rho, 0.0, 0.0],
                  [0.0, 0.0, phi1, phi2],
                  [0.0, 0.0, 1.0, 0.0]])
    c = np.array([0.0, (1.0 - rho) * gbar, 0.0, 0.0])
    R = np.array([[0.0]])
    scales = [params.get(k) for k in ("lam_eta", "lam_zeta", "lam_eps")]
    variances = [params["s2_eta"], params["s2_zeta"], params["s2_eps"]]
    if all(s is None for s in scales):
        Q = np.diag(variances + [0.0])
    else:
        Q = np.zeros((T, 4, 4))
        for i, (s2, lam) in enumerate(zip(variances, scales)):
            Q[:, i, i] = s2 * (np.ones(T) if lam is None else lam)
    return Z, F, c, R, Q


def uc_initial(y, diffuse: bool = False):
    """Prior moments of alpha_0: the level near the first observation, the
    growth near the median growth, and a zero pre-sample cycle."""
    y = np.asarray(y, dtype=float).ravel()
    a0 = np.array([y[0], np.median(np.diff(y)), 0.0, 0.0])
    big = 1e10 if diffuse else None
    P0 = np.diag([big or 3.0 ** 2, big or 0.5 ** 2, 0.0, 0.0])
    return a0, P0


def uc_filter(y, params: dict, diffuse: bool = False) -> dict:
    """Kalman filter of the UC model; adds the smoothed states too."""
    y = np.asarray(y, dtype=float).ravel()
    Z, F, c, R, Q = uc_system(params, len(y))
    a0, P0 = uc_initial(y, diffuse)
    return ss.smooth(y, Z, F, R, Q, a0, P0, c)


def uc_loglik(y, params: dict, diffuse: bool = False) -> float:
    y = np.asarray(y, dtype=float).ravel()
    Z, F, c, R, Q = uc_system(params, len(y))
    a0, P0 = uc_initial(y, diffuse)
    return ss.loglik(y, Z, F, R, Q, a0, P0, c)


def precision_system(y, params: dict) -> ss.BandedGaussian:
    """Banded precision of x = (tau_0, g_0, tau_1, g_1, ..., tau_T, g_T)
    given y and the parameters (Chan and Jeliazkov; Grant and Chan).

    The cycle is eliminated with c_t = y_t - tau_t, so Q stays nonsingular
    and the model is three sets of independent innovations, each a sparse
    linear map of x: eta_t = tau_t - tau_{t-1} - g_{t-1}, zeta_t = g_t -
    rho_g g_{t-1} - (1 - rho_g) gbar and eps_t = c_t - phi_1 c_{t-1} - phi_2
    c_{t-2}, plus the prior on (tau_0, g_0) of `uc_initial` and a zero
    pre-sample cycle. The precision is the sum of A'diag(1/v)A over the
    blocks, interleaved so that its bandwidth is four.
    """
    from scipy import sparse

    y = np.asarray(y, dtype=float).ravel()
    T = len(y)
    n = 2 * (T + 1)
    phi1, phi2 = params["phi"]
    rho, gbar = params["rho_g"], params["gbar"]
    a0, P0 = uc_initial(y)
    tau_idx = 2 * np.arange(T + 1)           # columns of tau_0 ... tau_T
    g_idx = tau_idx + 1
    t = np.arange(1, T + 1)

    def rows(*terms):
        """Sparse (T, n) map from (row, column, coefficient) triplets."""
        r = np.concatenate([np.asarray(term[0]) for term in terms])
        cols = np.concatenate([np.asarray(term[1]) for term in terms])
        vals = np.concatenate([np.broadcast_to(term[2], len(term[0]))
                               for term in terms])
        return sparse.csr_matrix((vals, (r, cols)), shape=(T, n))

    def variances(key):
        s2 = params[f"s2_{key}"]
        lam = params.get(f"lam_{key}")
        return s2 * (np.ones(T) if lam is None else np.asarray(lam))

    all_t = np.arange(T)
    # eta_t = tau_t - tau_{t-1} - g_{t-1}
    A_eta = rows((all_t, tau_idx[t], 1.0), (all_t, tau_idx[t - 1], -1.0),
                 (all_t, g_idx[t - 1], -1.0))
    m_eta = np.zeros(T)
    # zeta_t = g_t - rho g_{t-1} - (1 - rho) gbar
    A_zeta = rows((all_t, g_idx[t], 1.0), (all_t, g_idx[t - 1], -rho))
    m_zeta = np.full(T, (1.0 - rho) * gbar)
    # eps_t = c_t - phi1 c_{t-1} - phi2 c_{t-2}, c = y - tau, c_0 = c_-1 = 0
    A_eps = rows((all_t, tau_idx[t], -1.0),
                 (all_t[1:], tau_idx[t[1:] - 1], phi1),
                 (all_t[2:], tau_idx[t[2:] - 2], phi2))
    m_eps = -(y - phi1 * np.r_[0.0, y[:-1]] - phi2 * np.r_[0.0, 0.0, y[:-2]])
    # prior on (tau_0, g_0)
    A_0 = sparse.csr_matrix(([1.0, 1.0], ([0, 1], [0, 1])), shape=(2, n))
    m_0, v_0 = a0[:2], np.diag(P0)[:2]

    K = sparse.csr_matrix((n, n))
    b = np.zeros(n)
    for A, m, v in ((A_eta, m_eta, variances("eta")),
                    (A_zeta, m_zeta, variances("zeta")),
                    (A_eps, m_eps, variances("eps")), (A_0, m_0, v_0)):
        W = sparse.diags(1.0 / v)
        K = K + A.T @ W @ A
        b = b + A.T @ (W @ m)
    return ss.BandedGaussian(K, b, u=4)


def precision_states(y, params: dict, rng) -> np.ndarray:
    """One draw of (tau_t, g_t, c_t) for t = 0, ..., T, shaped (T + 1, 3),
    with c_0 = 0; the same distribution the Carter-Kohn smoother targets."""
    y = np.asarray(y, dtype=float).ravel()
    x = precision_system(y, params).draw(rng)
    path = np.empty((len(y) + 1, 3))
    path[:, 0], path[:, 1] = x[0::2], x[1::2]
    path[:, 2] = np.r_[0.0, y - path[1:, 0]]
    return path


def hp_as_state_space(y, lam: float = 1600.0) -> dict:
    """The HP filter as the smoothed trend of a UC model with a white-noise
    cycle, no level shock and s2_eps / s2_zeta = lam (Harvey and Jaeger).

    The smoothed trend depends only on the ratio; the common scale of the
    two variances is estimated by maximum likelihood so that the bands of
    the smoother are in the units of the data.
    """
    from scipy.optimize import minimize_scalar

    y = np.asarray(y, dtype=float).ravel()

    def params_for(scale):
        return {"phi": (0.0, 0.0), "rho_g": 1.0, "gbar": 0.0,
                "s2_eta": 0.0, "s2_zeta": scale / lam, "s2_eps": scale}

    fit = minimize_scalar(
        lambda s: -uc_loglik(y, params_for(np.exp(s)), diffuse=True),
        bounds=(-10.0, 10.0), method="bounded")
    params = params_for(float(np.exp(fit.x)))
    out = uc_filter(y, params, diffuse=True)
    out["params"] = params
    out["loglik"] = -float(fit.fun)
    return out


# --------------------------------------------------------- maximum likelihood


def stationary_ar2(phi, margin: float = 0.0, max_modulus: float = 1.0) -> bool:
    """Inside the stationarity triangle (with a margin) and dominant root
    of modulus at most `max_modulus`."""
    p1, p2 = float(phi[0]), float(phi[1])
    lim = 1.0 - margin
    if not (p1 + p2 < lim and p2 - p1 < lim and abs(p2) < lim):
        return False
    roots = np.roots([1.0, -p1, -p2])
    return bool(np.max(np.abs(roots)) <= max_modulus)


def fit_mle(y, drift: str = "rw", start: dict | None = None,
            multistart: bool = True) -> dict:
    """Clark's UC model by maximum likelihood.

    `drift="rw"` fixes rho_g = 1 (Clark, 1987); `drift="ar1"` also estimates
    rho_g and gbar. Variances are optimised in logs; the AR(2) coefficients
    are restricted to the stationary region. The likelihood of this model
    has several local maxima along a ridge that trades trend variance for
    cycle persistence, so by default the search starts from four points
    (an HP-based decomposition, a persistent cycle with a smooth trend, a
    volatile trend with a small cycle, and a deterministic trend) and keeps
    the best; `local_optima` lists all of them. Returns the parameters, the maximised log-likelihood
    and the filtered and smoothed states.
    """
    y = np.asarray(y, dtype=float).ravel()
    trend0, cycle0 = hp_filter(y, 1600.0)
    X0 = np.column_stack([cycle0[1:-1], cycle0[:-2]])
    phi0, *_ = np.linalg.lstsq(X0, cycle0[2:], rcond=None)
    if not stationary_ar2(phi0, 0.05, 0.97):
        phi0 = np.array([1.2, -0.4])
    s2_eps0 = float(np.var(cycle0[2:] - X0 @ phi0))
    gmed = float(np.median(np.diff(y)))
    s2_dy = float(np.var(np.diff(y)))
    starts = [[phi0[0], phi0[1], np.log(s2_eps0), np.log(0.05 ** 2),
               np.log(0.5 ** 2)]]
    if multistart:
        starts += [[1.4, -0.5, np.log(s2_dy), np.log(1e-6),
                    np.log(0.003 * s2_dy)],
                   [0.5, 0.0, np.log(0.1 * s2_dy), np.log(s2_dy),
                    np.log(1e-6)],
                   [1.3, -0.4, np.log(s2_dy), np.log(1e-8),
                    np.log(1e-8)]]
    bounds = [(-1.99, 1.99), (-0.99, 0.99), (-25, 10), (-25, 10), (-25, 10)]
    if drift == "ar1":
        starts = [x + [0.9, gmed] for x in starts]
        bounds += [(-0.95, 0.995), (gmed - 5, gmed + 5)]
    names = ["phi1", "phi2", "log_s2_eps", "log_s2_eta", "log_s2_zeta",
             "rho_g", "gbar"]
    if start:
        starts = [[start.get(k, v) for k, v in zip(names, starts[0])]]

    def unpack(x):
        params = {"phi": (x[0], x[1]), "s2_eps": np.exp(x[2]),
                  "s2_eta": np.exp(x[3]), "s2_zeta": np.exp(x[4]),
                  "rho_g": 1.0, "gbar": 0.0}
        if drift == "ar1":
            params["rho_g"], params["gbar"] = x[5], x[6]
        return params

    def objective(x):
        if not stationary_ar2(x[:2], 0.0, 1 - 1e-6):
            return 1e10
        try:
            return -uc_loglik(y, unpack(x))
        except np.linalg.LinAlgError:
            return 1e10

    polish = {"xatol": 1e-6, "fatol": 1e-9, "maxiter": 4000, "maxfev": 4000}

    def clean(params):
        return {k: (tuple(float(v) for v in val) if k == "phi"
                    else float(val)) for k, val in params.items()}

    optima = []
    for x0 in starts:
        res = minimize(objective, np.array(x0), method="L-BFGS-B",
                       bounds=bounds)
        local = res
        for _ in range(2):
            res2 = minimize(objective, local.x, method="Nelder-Mead",
                            bounds=bounds, options=polish)
            if res2.fun < local.fun:
                local = res2
        optima.append(local)
    best = min(optima, key=lambda r: r.fun)
    params = unpack(best.x)
    out = uc_filter(y, params)
    out["params"] = clean(params)
    out["loglik"] = -float(best.fun)
    out["n_params"] = len(starts[0])
    out["local_optima"] = [{"loglik": -float(r.fun), **clean(unpack(r.x))}
                           for r in optima]
    return out


# ------------------------------------------------------------------ priors


def moving_average(x, window: int = 13) -> np.ndarray:
    """Centred moving average with shrinking windows at the edges."""
    x = np.asarray(x, dtype=float)
    half = window // 2
    return np.array([x[max(0, i - half): i + half + 1].mean()
                     for i in range(len(x))])


def ig_from_mean(mean: float, nu: float):
    """Shape and scale of an inverse-gamma with the given mean, IG(nu, S)
    with S = mean (nu - 1)."""
    return float(nu), float(mean * (nu - 1.0))


def calibrate_priors(y, covid_t0: int | None = None,
                     kappa_zeta: float = 0.35, eta_ratio: float = 0.10,
                     max_modulus: float = 0.95) -> dict:
    """Prior hyperparameters of the Bayesian UC model, scaled to the data.

    The two rules for the trend ("kappa rules") use the pre-pandemic sample:
    the growth shock has prior sd kappa_zeta times the sd of the 13-quarter
    moving average of dy, and the level shock eta_ratio times that. The cycle
    variance gets a weak prior centred on the variance of y around its
    13-quarter moving average. The AR(2) prior is N((1.5, -0.6), 0.25^2 I)
    restricted to roots of modulus at most `max_modulus`; the drift
    persistence is N(0.9, 0.2^2) truncated to (-0.95, 0.995); the mean growth
    is N(median dy, 0.5^2). The pandemic grids scale with the standardised
    size of the first 2020 growth surprises.
    """
    y = np.asarray(y, dtype=float).ravel()
    dy = np.diff(y)
    t_pre = len(y) if covid_t0 is None else covid_t0
    y_pre = y[:t_pre]
    dy_pre = np.diff(y_pre)
    sd_growth = float(np.std(moving_average(dy_pre, 13), ddof=1))
    var_cycle = float(max(np.var(y_pre - moving_average(y_pre, 13), ddof=1),
                          1e-8))
    sd_zeta = kappa_zeta * sd_growth
    sd_eta = eta_ratio * sd_zeta
    pri = {
        "phi_mean": np.array([1.5, -0.6]), "phi_prec": 16.0 * np.eye(2),
        "phi_margin": 0.01, "phi_max_modulus": max_modulus,
        "gbar_mean": float(np.median(dy)), "gbar_var": 0.5 ** 2,
        "rho_g_mean": 0.90, "rho_g_var": 0.2 ** 2,
        "rho_g_min": -0.95, "rho_g_max": 0.995,
        "s2_eps": ig_from_mean(max(0.5, var_cycle), 3),
        "s2_eta": ig_from_mean(sd_eta ** 2, 12),
        "s2_zeta": ig_from_mean(sd_zeta ** 2, 8),
        "calibration": {"sd_growth": sd_growth, "sd_zeta": sd_zeta,
                        "sd_eta": sd_eta, "var_cycle": var_cycle},
    }

    def grid(lam_max, n, tau):
        return {"lambda_min": 1.0, "lambda_max": float(lam_max), "ngrid": n,
                "rho_min": 0.02, "rho_max": 0.98, "tau": tau}

    lam_eps, lam_eta, lam_zeta = 5000.0, 2000.0, 100.0
    if covid_t0 is not None:
        g_med = float(np.median(dy_pre))
        surprises = (dy[covid_t0 - 1: covid_t0 + 1] - g_med) ** 2
        r2020 = float(surprises.max() / var_cycle)
        raw = 50.0 * r2020
        magnitude = 10.0 ** np.floor(np.log10(raw))
        lam_eps = max(500.0, float(np.ceil(raw / magnitude) * magnitude))
        lam_eta, lam_zeta = round(0.40 * lam_eps), round(0.02 * lam_eps)
        pri["calibration"]["r2020"] = r2020
    pri["cov_eps"] = grid(lam_eps, 250, np.inf)
    pri["cov_eta"] = grid(lam_eta, 250, 2.5)
    pri["cov_zeta"] = grid(lam_zeta, 200, 1.0)
    return pri


# ----------------------------------------------------- pandemic variance scales


def covid_path(T: int, t0: int, lam1: float, lam2: float, lam3: float,
               rho: float) -> np.ndarray:
    """Lenza-Primiceri variance scales: lam1 at t0, lam2 at t0 + 1 and the
    geometric tail 1 + (lam3 - 1) rho^(t - t0 - 2) from t0 + 2 on."""
    lam = np.ones(T)
    lam[t0] = lam1
    if t0 + 1 < T:
        lam[t0 + 1] = lam2
    if t0 + 2 < T:
        lam[t0 + 2:] = 1.0 + (lam3 - 1.0) * rho ** np.arange(T - t0 - 2)
    return np.maximum(lam, np.finfo(float).eps)


def _grid_draw(grid, logp, rng):
    p = np.exp(logp - logp.max())
    return float(rng.choice(grid, p=p / p.sum()))


def sample_covid_scales(block: dict, resid, s2: float, prior: dict,
                        t0: int, rng) -> dict:
    """Griddy Gibbs for (lam1, lam2, lam3, rho) of one shock.

    Each scale is drawn from its full conditional evaluated on a grid: the
    standardised squared residuals from t0 on enter as a normal likelihood
    with variance s2 * lam_t, and a log-normal prior with sd `tau` shrinks
    the scales toward one (tau = inf: flat).
    """
    s = np.asarray(resid, dtype=float)[t0:] ** 2 / s2
    n = len(s)
    lam_grid = np.exp(np.linspace(np.log(prior["lambda_min"]),
                                  np.log(prior["lambda_max"]), prior["ngrid"]))
    rho_grid = np.linspace(prior["rho_min"], prior["rho_max"], prior["ngrid"])
    tau = prior["tau"]
    logprior = (np.zeros_like(lam_grid) if np.isinf(tau)
                else -0.5 * (np.log(lam_grid) / tau) ** 2)
    k = np.arange(max(n - 2, 0))
    tail = s[2:]
    lam3, rho = block["lam3"], block["rho"]

    logp = -0.5 * (np.log(lam_grid) + s[0] / lam_grid) + logprior
    lam1 = _grid_draw(lam_grid, logp, rng)
    logp = logprior.copy()
    if n >= 2:
        logp = logp - 0.5 * (np.log(lam_grid) + s[1] / lam_grid)
    lam2 = _grid_draw(lam_grid, logp, rng)
    logp = logprior.copy()
    if n >= 3:
        w = np.maximum(1.0 + (lam_grid[:, None] - 1.0) * rho ** k, 1e-300)
        logp = logp - 0.5 * np.sum(np.log(w) + tail / w, axis=1)
    lam3 = _grid_draw(lam_grid, logp, rng)
    logp = np.zeros_like(rho_grid)
    if n >= 3:
        w = np.maximum(1.0 + (lam3 - 1.0) * rho_grid[:, None] ** k, 1e-300)
        logp = -0.5 * np.sum(np.log(w) + tail / w, axis=1)
    rho = _grid_draw(rho_grid, logp, rng)
    T = len(resid)
    return {"lam1": lam1, "lam2": lam2, "lam3": lam3, "rho": rho,
            "path": covid_path(T, t0, lam1, lam2, lam3, rho)}


# ------------------------------------------------------------------- Gibbs


def gibbs(y, priors: dict, draws: int = 6000, burn: int = 3000,
          drift: str = "ar1", covid_t0: int | None = None,
          seed: int | None = None, thin: int = 1,
          state_sampler: str = "precision") -> dict:
    """Gibbs sampler for the Bayesian UC model.

    Each sweep draws (1) the state path, by default with the precision
    sampler of `precision_states` and with `state_sampler="carter-kohn"`
    with the simulation smoother of chapter 7 (same distribution, see the
    text), (2) the AR(2) coefficients from their normal conditional,
    restricted to the stationary region, (3) with `drift="ar1"` the mean
    growth and the drift persistence (normal and truncated normal), (4) the
    three shock variances from inverse-gammas, with the residuals deflated by
    the pandemic scales, and (5) with `covid_t0` the scale parameters of each
    shock by griddy Gibbs. Returns a dict of arrays with one row per kept
    draw: `trend`, `drift`, `cycle`, `phi`, `rho_g`, `gbar`, `s2_eta`,
    `s2_zeta`, `s2_eps`, `loglik_t` (per-period predictive densities for the
    WAIC, from one Kalman filter per kept draw) and, with pandemic scales,
    `lam_*` paths and `cov_*` parameters.
    """
    y = np.asarray(y, dtype=float).ravel()
    T = len(y)
    rng = np.random.default_rng(seed)
    pri = priors
    a0, P0 = uc_initial(y)
    covid = ("eps", "eta", "zeta") if covid_t0 is not None else ()

    # current state of the chain
    st = {"phi": pri["phi_mean"].copy(),
          "rho_g": 1.0 if drift == "rw" else pri["rho_g_mean"],
          "gbar": 0.0 if drift == "rw" else pri["gbar_mean"],
          "s2_eps": pri["s2_eps"][1] / (pri["s2_eps"][0] - 1),
          "s2_eta": pri["s2_eta"][1] / (pri["s2_eta"][0] - 1),
          "s2_zeta": pri["s2_zeta"][1] / (pri["s2_zeta"][0] - 1)}
    lam = {k: np.ones(T) for k in ("eps", "eta", "zeta")}
    blocks = {k: {"lam1": 1.0, "lam2": 1.0, "lam3": 1.0, "rho": 0.5}
              for k in covid}

    kept = list(range(burn, draws, thin))
    n_keep = len(kept)
    out = {"trend": np.empty((n_keep, T)), "drift": np.empty((n_keep, T)),
           "cycle": np.empty((n_keep, T)), "phi": np.empty((n_keep, 2)),
           "rho_g": np.empty(n_keep), "gbar": np.empty(n_keep),
           "s2_eta": np.empty(n_keep), "s2_zeta": np.empty(n_keep),
           "s2_eps": np.empty(n_keep), "loglik_t": np.empty((n_keep, T))}
    for k in covid:
        out[f"lam_{k}"] = np.empty((n_keep, T))
        out[f"cov_{k}"] = np.empty((n_keep, 4))
    if state_sampler not in ("precision", "carter-kohn"):
        raise ValueError("state_sampler must be 'precision' or 'carter-kohn'")

    def params_now():
        p = dict(st)
        for k in covid:
            p[f"lam_{k}"] = lam[k]
        return p

    def predictive_loglik(params):
        """Per-period log p(y_t | y_{1:t-1}, theta) from the Kalman filter."""
        Z, F, c, R, Q = uc_system(params, T)
        return ss.kalman_filter(y, Z, F, R, Q, a0, P0, c)["loglik_t"]

    s = 0
    for sweep in range(draws):
        params = params_now()

        # 1) states, including alpha_0
        if state_sampler == "precision":
            path = precision_states(y, params, rng)
        else:
            Z, F, c, R, Q = uc_system(params, T)
            filt = ss.kalman_filter(y, Z, F, R, Q, a0, P0, c)
            path = ss.simulation_smoother(filt, Q, rng, include_initial=True)
        tau, g, cyc = path[1:, 0], path[1:, 1], path[1:, 2]
        tau_lag, g_lag = path[:-1, 0], path[:-1, 1]
        c_lag1 = np.r_[0.0, cyc[:-1]]
        c_lag2 = np.r_[0.0, 0.0, cyc[:-2]]

        # 2) AR(2) of the cycle, weighted by the variance scales
        w = 1.0 / (lam["eps"] * st["s2_eps"])
        Xc = np.column_stack([c_lag1, c_lag2])
        prec = pri["phi_prec"] + Xc.T @ (Xc * w[:, None])
        mean = np.linalg.solve(prec, pri["phi_prec"] @ pri["phi_mean"]
                               + Xc.T @ (w * cyc))
        chol = np.linalg.cholesky(np.linalg.inv(prec))
        for _ in range(200):
            cand = mean + chol @ rng.standard_normal(2)
            if stationary_ar2(cand, pri["phi_margin"], pri["phi_max_modulus"]):
                st["phi"] = cand
                break

        # 3) drift parameters
        if drift == "ar1":
            wz = 1.0 / (lam["zeta"] * st["s2_zeta"])
            a = 1.0 - st["rho_g"]
            resid = g - st["rho_g"] * g_lag
            prec_g = 1.0 / pri["gbar_var"] + a * a * wz.sum()
            mean_g = (pri["gbar_mean"] / pri["gbar_var"] + a * (wz @ resid)) / prec_g
            st["gbar"] = mean_g + rng.standard_normal() / np.sqrt(prec_g)
            u, v = g - st["gbar"], g_lag - st["gbar"]
            prec_r = 1.0 / pri["rho_g_var"] + wz @ (v * v)
            mean_r = (pri["rho_g_mean"] / pri["rho_g_var"] + wz @ (v * u)) / prec_r
            sd_r = 1.0 / np.sqrt(prec_r)
            st["rho_g"] = float(truncnorm.rvs(
                (pri["rho_g_min"] - mean_r) / sd_r,
                (pri["rho_g_max"] - mean_r) / sd_r,
                loc=mean_r, scale=sd_r, random_state=rng))

        # 4) shock variances
        eps = cyc - st["phi"][0] * c_lag1 - st["phi"][1] * c_lag2
        eta = tau - tau_lag - g_lag
        zeta = g - st["rho_g"] * g_lag - (1.0 - st["rho_g"]) * st["gbar"]
        innovations = {"eps": eps, "eta": eta, "zeta": zeta}
        for k, resid in innovations.items():
            nu, S = pri[f"s2_{k}"]
            r = resid / np.sqrt(lam[k])
            st[f"s2_{k}"] = (S + 0.5 * r @ r) / rng.gamma(nu + T / 2.0)

        # 5) pandemic variance scales
        for k in covid:
            blocks[k] = sample_covid_scales(blocks[k], innovations[k],
                                            st[f"s2_{k}"], pri[f"cov_{k}"],
                                            covid_t0, rng)
            lam[k] = blocks[k]["path"]

        if sweep in kept:
            out["trend"][s], out["drift"][s], out["cycle"][s] = tau, g, cyc
            out["phi"][s] = st["phi"]
            out["rho_g"][s], out["gbar"][s] = st["rho_g"], st["gbar"]
            for k in ("eta", "zeta", "eps"):
                out[f"s2_{k}"][s] = st[f"s2_{k}"]
            for k in covid:
                out[f"lam_{k}"][s] = lam[k]
                out[f"cov_{k}"][s] = [blocks[k][key]
                                      for key in ("lam1", "lam2", "lam3", "rho")]
            out["loglik_t"][s] = predictive_loglik(params_now())
            s += 1
    out["covid_t0"] = covid_t0
    return out


# ------------------------------------------------------------- model choice


def waic(loglik_t) -> dict:
    """Widely applicable information criterion from per-period predictive
    log-densities (draws x T): lppd, the effective number of parameters
    p_waic and WAIC = -2 (lppd - p_waic). Lower is better."""
    ll = np.asarray(loglik_t, dtype=float)
    m = ll.max(axis=0)
    lppd = float(np.sum(m + np.log(np.mean(np.exp(ll - m), axis=0))))
    p_waic = float(np.sum(ll.var(axis=0, ddof=1)))
    return {"lppd": lppd, "p_waic": p_waic, "waic": -2.0 * (lppd - p_waic)}


# --------------------------------------------------------------- forecasts


def _extended_scales(draws: dict, T: int, H: int) -> dict:
    n = draws["trend"].shape[0]
    out = {}
    for k in ("eta", "zeta", "eps"):
        if f"cov_{k}" in draws:
            out[k] = np.stack([covid_path(T + H, draws["covid_t0"], *draws[f"cov_{k}"][i])
                               for i in range(n)])[:, T:]
        else:
            out[k] = np.ones((n, H))
    return out


def _constrained_shocks(A, b, rng):
    """u ~ N(0, I) subject to A u = b (Waggoner and Zha): mean A^+ b and
    noise in the null space of A, via the SVD. rng=None returns the mean."""
    m = A.shape[1]
    if A.shape[0] == 0:
        return rng.standard_normal(m) if rng is not None else np.zeros(m)
    U, sv, Vt = np.linalg.svd(A, full_matrices=True)
    r = int(np.sum(sv > max(A.shape) * np.finfo(float).eps * sv[0]))
    u = Vt[:r].T @ ((U[:, :r].T @ b) / sv[:r])
    if rng is not None and r < m:
        u = u + Vt[r:].T @ rng.standard_normal(m - r)
    return u


def forecast(draws: dict, y, H: int, restrictions=None,
             shock_uncertainty: bool = True, anchor_states: bool = False,
             seed: int | None = None) -> dict:
    """Predictive draws of y, trend, drift and cycle, H periods ahead.

    `restrictions` is a list of (coefficients, value) pairs: each imposes
    coefficients @ y_future = value, where `coefficients` has length H. Per
    draw the future path is linear in the standardised shocks, y = d + M u,
    so the restrictions become A u = b and the shocks are drawn from their
    exact conditional. With `anchor_states` every path starts from the
    posterior median of the final state, the central-bank convention for fan
    charts of unobserved components.
    """
    y = np.asarray(y, dtype=float).ravel()
    T = len(y)
    n = draws["trend"].shape[0]
    rng = np.random.default_rng(seed)
    rows = [np.asarray(r[0], dtype=float) for r in (restrictions or [])]
    A_y = np.array(rows).reshape(len(rows), H)
    b_y = np.array([r[1] for r in (restrictions or [])], dtype=float)
    scales = _extended_scales(draws, T, H)
    Z = np.array([1.0, 0.0, 1.0, 0.0])
    Rsel = np.zeros((4, 3))
    Rsel[0, 0] = Rsel[1, 1] = Rsel[2, 2] = 1.0
    if anchor_states:
        tau_T = float(np.median(draws["trend"][:, -1]))
        tau_T1 = float(np.median(draws["trend"][:, -2]))
        anchor = np.array([tau_T, float(np.median(draws["drift"][:, -1])),
                           y[-1] - tau_T, y[-2] - tau_T1])
    sims = {k: np.empty((n, H)) for k in ("y", "trend", "drift", "cycle")}
    for i in range(n):
        phi1, phi2 = draws["phi"][i]
        rho, gbar = draws["rho_g"][i], draws["gbar"][i]
        F = np.array([[1.0, 1.0, 0.0, 0.0], [0.0, rho, 0.0, 0.0],
                      [0.0, 0.0, phi1, phi2], [0.0, 0.0, 1.0, 0.0]])
        c = np.array([0.0, (1.0 - rho) * gbar, 0.0, 0.0])
        sds = np.stack([np.sqrt(draws["s2_eta"][i] * scales["eta"][i]),
                        np.sqrt(draws["s2_zeta"][i] * scales["zeta"][i]),
                        np.sqrt(draws["s2_eps"][i] * scales["eps"][i])])
        state = anchor.copy() if anchor_states else np.array(
            [draws["trend"][i, -1], draws["drift"][i, -1],
             draws["cycle"][i, -1], draws["cycle"][i, -2]])
        det = np.empty((H, 4))
        for h in range(H):
            state = c + F @ state
            det[h] = state
        M = np.zeros((H, 4, 3 * H))
        for j in range(H):
            B = Rsel * sds[:, j]
            for h in range(j, H):
                M[h, :, 3 * j: 3 * j + 3] = B
                B = F @ B
        My = np.einsum("k,hkm->hm", Z, M)
        d_y = det @ Z
        u = _constrained_shocks(A_y @ My, b_y - A_y @ d_y,
                                rng if shock_uncertainty else None)
        sims["y"][i] = d_y + My @ u
        sims["trend"][i] = det[:, 0] + M[:, 0, :] @ u
        sims["drift"][i] = det[:, 1] + M[:, 1, :] @ u
        sims["cycle"][i] = det[:, 2] + M[:, 2, :] @ u
    return sims


def annual_growth_restriction(periods, future_start: int, y, year: int,
                              growth: float, H: int):
    """Restriction row for an average year-over-year growth in a calendar
    year: mean over its four quarters of (y_t - y_{t-4}) = growth.

    `periods` is the PeriodIndex of the sample followed by the H forecast
    periods and `future_start` the position of the first forecast period.
    Quarters already observed move to the right-hand side as data.
    """
    import pandas as pd

    coef = np.zeros(H)
    const = 0.0
    for q in range(1, 5):
        pos = periods.get_loc(pd.Period(f"{year}Q{q}", freq="Q"))
        for p, sign in ((pos, 0.25), (pos - 4, -0.25)):
            if p >= future_start:
                coef[p - future_start] += sign
            else:
                const += sign * y[p]
    return coef, growth - const
