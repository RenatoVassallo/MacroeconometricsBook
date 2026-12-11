"""Forecast construction and evaluation (chapter 6).

* Point forecasts of an AR(p) for the average of the next h periods,
  iterated (fit the one-step model, iterate it) or direct (regress the
  h-step target on the information at the origin).
* Comparison of point forecasts: the Diebold-Mariano statistic with the
  Harvey-Leybourne-Newbold correction, and the Clark-West adjustment for
  nested models.
* Evaluation of density forecasts: PIT, log score and CRPS.
* Asymmetric densities: the two-piece normal of fan charts and the skewed t
  of Azzalini and Capitanio that growth-at-risk fits to quantiles.
* Conditional forecasts of a VAR: Waggoner and Zha with every shock, and the
  structural version that lets only some shocks deliver the path.

Series are one-dimensional NumPy arrays; the VAR conventions are those of
`var.py` (B is k x n with the constant in the first row).
"""

from __future__ import annotations

import numpy as np
from scipy import optimize, stats

from .var import lag_matrix


# Point forecasts
def average_target(x, h: int) -> np.ndarray:
    """z_t = mean(x_{t+1}, ..., x_{t+h}), aligned with the origin t.

    The last h entries are NaN: their future is not in the sample.
    """
    x = np.asarray(x, dtype=float)
    z = np.full(len(x), np.nan)
    for t in range(len(x) - h):
        z[t] = x[t + 1: t + h + 1].mean()
    return z


def _lags(x, p: int, t: int) -> np.ndarray:
    """Regressors (1, x_t, ..., x_{t-p+1}) of the origin t."""
    return np.r_[1.0, x[t - p + 1: t + 1][::-1]]


def iterated(x, p: int, h: int) -> float:
    """Average of the next h values from an AR(p) fitted by OLS on the
    one-step equation and iterated forward from the end of `x`."""
    x = np.asarray(x, dtype=float)
    Y, X = lag_matrix(x[:, None], p)
    beta, *_ = np.linalg.lstsq(X, Y[:, 0], rcond=None)
    history = list(x[-p:])
    path = []
    for _ in range(h):
        nxt = beta[0] + beta[1:] @ np.array(history[::-1])
        path.append(nxt)
        history = history[1:] + [nxt]
    return float(np.mean(path))


def direct(x, p: int, h: int) -> float:
    """Average of the next h values from the projection of that average
    on (1, x_t, ..., x_{t-p+1}), fitted by OLS with the origins whose
    target is already observed."""
    x = np.asarray(x, dtype=float)
    z = average_target(x, h)
    rows = range(p - 1, len(x) - h)
    X = np.array([_lags(x, p, t) for t in rows])
    beta, *_ = np.linalg.lstsq(X, z[list(rows)], rcond=None)
    return float(_lags(x, p, len(x) - 1) @ beta)


def pseudo_out_of_sample(x, origins, h: int, method, window=None):
    """Forecasts made at each origin with data up to it, and the errors.

    `method(sample, h)` returns the forecast of the average of the next h
    values; `window=None` is a recursive (expanding) scheme and an integer
    a rolling one with that many observations. Returns (forecasts,
    targets) aligned with `origins`.
    """
    x = np.asarray(x, dtype=float)
    z = average_target(x, h)
    forecasts = []
    for t in origins:
        start = 0 if window is None else t + 1 - window
        forecasts.append(method(x[start: t + 1], h))
    return np.array(forecasts), z[np.asarray(origins)]


# Comparing forecasts
def long_run_variance(d, lags: int) -> float:
    """Newey-West (Bartlett) estimate of the long-run variance of d."""
    d = np.asarray(d, dtype=float)
    n = len(d)
    dc = d - d.mean()
    lrv = dc @ dc / n
    for k in range(1, lags + 1):
        lrv += 2 * (1 - k / (lags + 1)) * (dc[k:] @ dc[:-k]) / n
    return float(lrv)


def dm_test(e_model, e_bench, h: int = 1):
    """Diebold-Mariano test of equal mean squared error.

    d_t = e_model^2 - e_bench^2; its mean divided by a HAC standard error
    with max(h - 1, Newey-West rule) lags, times the small-sample factor of
    Harvey, Leybourne and Newbold, compared with a t(n - 1). Negative
    statistics favour the model. Returns (statistic, two-sided p-value).
    """
    d = np.asarray(e_model) ** 2 - np.asarray(e_bench) ** 2
    n = len(d)
    lags = max(h - 1, int(np.floor(4 * (n / 100) ** (2 / 9))))
    stat = d.mean() / np.sqrt(long_run_variance(d, lags) / n)
    stat *= np.sqrt((n + 1 - 2 * h + h * (h - 1) / n) / n)
    return float(stat), float(2 * stats.t.sf(abs(stat), df=n - 1))


def clark_west(e_small, e_big, f_small, f_big, h: int = 1):
    """Clark and West test for nested models (one-sided).

    The larger model's squared error is credited with (f_small - f_big)^2,
    the noise that estimating parameters that are zero under the null adds.
    Returns (statistic, p-value) for H0: equal accuracy against the larger
    model being more accurate; large positive statistics reject.
    """
    adj = (np.asarray(e_small) ** 2
           - (np.asarray(e_big) ** 2
              - (np.asarray(f_small) - np.asarray(f_big)) ** 2))
    n = len(adj)
    lags = max(h - 1, int(np.floor(4 * (n / 100) ** (2 / 9))))
    stat = adj.mean() / np.sqrt(long_run_variance(adj, lags) / n)
    return float(stat), float(stats.norm.sf(stat))


# Density forecasts
def crps_normal(y, mu, sigma):
    """Continuous ranked probability score of N(mu, sigma^2) at y
    (closed form of Gneiting and Raftery, 2007). Lower is better."""
    z = (np.asarray(y) - mu) / sigma
    return sigma * (z * (2 * stats.norm.cdf(z) - 1)
                    + 2 * stats.norm.pdf(z) - 1 / np.sqrt(np.pi))


def crps_draws(y: float, draws) -> float:
    """CRPS from simulated draws: E|X - y| - E|X - X'| / 2, with the
    second expectation computed exactly from the sorted draws."""
    x = np.sort(np.asarray(draws, dtype=float))
    m = len(x)
    first = np.mean(np.abs(x - y))
    weights = 2 * np.arange(1, m + 1) - m - 1
    second = 2 * (weights @ x) / m ** 2
    return float(first - second / 2)


def pit_draws(y: float, draws) -> float:
    """Probability integral transform: the share of draws below y."""
    return float(np.mean(np.asarray(draws) <= y))


def log_score_draws(y: float, draws) -> float:
    """Log predictive density at y from draws (Gaussian kernel)."""
    kde = stats.gaussian_kde(np.asarray(draws, dtype=float))
    return float(np.log(kde(y)[0]))


# Two-piece normal
class TwoPieceNormal:
    """Two-piece normal with mode `mode`, left scale s1 and right scale s2.

    The density is a normal of scale s1 to the left of the mode and of scale
    s2 to the right, rescaled to be continuous: the fan-chart distribution
    of the Bank of England (Britton, Fisher and Whitley, 1998) and of the
    BCRP (Vega, 2003). P(X < mode) = s1 / (s1 + s2).
    """

    def __init__(self, mode: float, s1: float, s2: float):
        self.mode, self.s1, self.s2 = float(mode), float(s1), float(s2)
        self.c = 2.0 / (s1 + s2)

    @classmethod
    def from_balance(cls, mode: float, sd: float, prob_below: float):
        """Scales such that P(X < mode) = prob_below and the variance is
        sd^2: the balance of risks moves probability without changing the
        overall uncertainty."""
        r = prob_below / (1 - prob_below)          # s1 / s2
        k = (1 - 2 / np.pi) * (1 - r) ** 2 + r
        s2 = sd / np.sqrt(k)
        return cls(mode, r * s2, s2)

    def pdf(self, x):
        x = np.asarray(x, dtype=float)
        s = np.where(x < self.mode, self.s1, self.s2)
        return self.c * s * stats.norm.pdf((x - self.mode) / s) / s

    def cdf(self, x):
        x = np.asarray(x, dtype=float)
        left = self.c * self.s1 * stats.norm.cdf((x - self.mode) / self.s1)
        right = 1 - self.c * self.s2 * stats.norm.sf((x - self.mode)
                                                     / self.s2)
        return np.where(x < self.mode, left, right)

    def ppf(self, q):
        q = np.asarray(q, dtype=float)
        split = self.c * self.s1 / 2               # P(X < mode)
        left = self.mode + self.s1 * stats.norm.ppf(q / (self.c * self.s1))
        right = self.mode - self.s2 * stats.norm.ppf(
            (1 - q) / (self.c * self.s2))
        return np.where(q < split, left, right)

    def mean(self) -> float:
        return self.mode + np.sqrt(2 / np.pi) * (self.s2 - self.s1)

    def var(self) -> float:
        return ((1 - 2 / np.pi) * (self.s2 - self.s1) ** 2
                + self.s1 * self.s2)


# Skewed t
def skew_t_pdf(y, mu, sigma, alpha, nu):
    """Skewed t of Azzalini and Capitanio (2003): location mu, scale
    sigma, shape alpha (alpha < 0 fattens the left tail), nu degrees of
    freedom."""
    z = (np.asarray(y, dtype=float) - mu) / sigma
    tail = stats.t.cdf(alpha * z * np.sqrt((nu + 1) / (nu + z ** 2)),
                       df=nu + 1)
    return 2 / sigma * stats.t.pdf(z, df=nu) * tail


def _skew_t_grid(alpha, nu, points: int = 4001):
    """Standardised skewed-t CDF on a grid z = tan(theta), theta uniform
    in (-pi/2, pi/2): the change of variable puts the heavy tails on a
    bounded interval, and the trapezoid rule does the rest."""
    theta = np.linspace(-np.pi / 2, np.pi / 2, points + 2)[1:-1]
    z = np.tan(theta)
    dens = skew_t_pdf(z, 0.0, 1.0, alpha, nu) * (1 + z ** 2)
    cdf = np.r_[0.0, np.cumsum((dens[1:] + dens[:-1]) / 2
                               * np.diff(theta))]
    return z, cdf / cdf[-1]


def skew_t_cdf(y, mu, sigma, alpha, nu):
    """CDF of the skewed t (numerical, accurate to about 1e-6)."""
    z, cdf = _skew_t_grid(alpha, nu)
    return np.interp((np.asarray(y, dtype=float) - mu) / sigma, z, cdf)


def skew_t_ppf(q, mu, sigma, alpha, nu):
    """Quantiles of the skewed t, by inverting the gridded CDF."""
    z, cdf = _skew_t_grid(alpha, nu)
    return mu + sigma * np.interp(np.asarray(q, dtype=float), cdf, z)


def fit_skew_t(quantiles: dict) -> dict:
    """Skewed t whose quantiles are closest, in squared distance, to the
    given ones ({probability: value}), as in Adrian, Boyarchenko and
    Giannone (2019). With four quantiles the fit is exact up to numerical
    error; degrees of freedom are restricted to [2, 30]."""
    probs = np.array(sorted(quantiles))
    target = np.array([quantiles[p] for p in probs])
    scale0 = (target[-1] - target[0]) / 3.3

    def residuals(theta):
        mu, log_sigma, alpha, log_nu = theta
        return (skew_t_ppf(probs, mu, np.exp(log_sigma), alpha,
                           np.exp(log_nu)) - target)

    lower = [-np.inf, -np.inf, -30.0, np.log(2.0)]
    upper = [np.inf, np.inf, 30.0, np.log(30.0)]
    best = None
    for alpha0 in (-1.0, 0.0, 1.0):
        start = [np.median(target), np.log(scale0), alpha0, np.log(5.0)]
        res = optimize.least_squares(residuals, start,
                                     bounds=(lower, upper))
        if best is None or res.cost < best.cost:
            best = res
    mu, log_sigma, alpha, log_nu = best.x
    return {"mu": float(mu), "sigma": float(np.exp(log_sigma)),
            "alpha": float(alpha), "nu": float(np.exp(log_nu)),
            "loss": float(2 * best.cost)}


# Conditional forecasts
def structural_responses(B, Sigma, p: int, h: int) -> np.ndarray:
    """Theta_0, ..., Theta_{h-1}: responses to the Cholesky shocks
    (Theta_j = Psi_j S with S S' = Sigma), shape (h, n, n)."""
    from .var import ma_weights

    n = Sigma.shape[0]
    S = np.linalg.cholesky(Sigma)
    psi = ma_weights(B, n, p, h - 1)
    return np.array([psi[j] @ S for j in range(h)])


def path_without_shocks(y, B, p: int, h: int) -> np.ndarray:
    """Forecast with every future shock at zero, shape (h, n)."""
    y = np.asarray(y, dtype=float)
    history = y[-p:].copy()
    out = []
    for _ in range(h):
        x = np.concatenate([[1.0], history[::-1].ravel()])
        nxt = x @ B
        out.append(nxt)
        history = np.vstack([history[1:], nxt])
    return np.array(out)


def conditional_draw(y, B, Sigma, p: int, h: int, var: int, path,
                     shocks=None, rng=None):
    """One draw of the future conditional on var following `path`.

    Stacking the structural shocks eps (h * n), the future is
    y_{T+j} = base_j + sum_{i<=j} Theta_{j-i} eps_{T+i}, so the path of
    `var` is A eps = path - base. With `shocks=None` every shock may
    deliver the path and eps is drawn from N(A+ b, I - A+ A) (Waggoner and
    Zha, 1999). With a list of shock indices only those shocks are
    restricted; the others are drawn from N(0, I), as in the structural
    scenarios of Antolin-Diaz, Petrella and Rubio-Ramirez (2021).
    `rng=None` returns the mean path instead of a draw. Returns the
    (h, n) future and the (h, n) shocks.
    """
    n = Sigma.shape[0]
    theta = structural_responses(B, Sigma, p, h)
    base = path_without_shocks(y, B, p, h)
    M = np.zeros((h * n, h * n))           # y_future = base + M eps
    for j in range(h):
        for i in range(j + 1):
            M[j * n:(j + 1) * n, i * n:(i + 1) * n] = theta[j - i]
    A = M[var::n]                          # rows of the conditioned var
    b = np.asarray(path, dtype=float) - base[:, var]
    free = np.ones(h * n, dtype=bool)
    if shocks is not None:
        chosen = np.zeros(n, dtype=bool)
        chosen[list(shocks)] = True
        free = ~np.tile(chosen, h)
    eps = np.zeros(h * n)
    if (~free).all() or shocks is None:
        U, sv, Vt = np.linalg.svd(A, full_matrices=True)
        r = int(np.sum(sv > max(A.shape) * np.finfo(float).eps * sv[0]))
        eps = Vt[:r].T @ ((U[:, :r].T @ b) / sv[:r])
        if rng is not None:
            eps = eps + Vt[r:].T @ rng.standard_normal(h * n - r)
    else:
        if rng is not None:
            eps[free] = rng.standard_normal(free.sum())
        A_r = A[:, ~free]
        rest = b - A[:, free] @ eps[free]
        eps[~free] = np.linalg.lstsq(A_r, rest, rcond=None)[0]
    future = base + (M @ eps).reshape(h, n)
    return future, eps.reshape(h, n)
