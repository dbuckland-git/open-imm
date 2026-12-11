"""Exact probability distribution samplers for NASA IMM Monte Carlo simulation."""

from __future__ import annotations

import numpy as np


def sample_beta_pert(
    rng: np.random.Generator,
    low: float | np.ndarray,
    high: float | np.ndarray,
    mode: float | np.ndarray | None = None,
    lambd: float = 4.0,
    size: int | tuple[int, ...] | None = None,
) -> float | np.ndarray:
    """Sample from Beta-PERT(min, mode, max) with shape weight lambda=4.

    When mode is None, uses midpoint (low + high) / 2.0 per ICES-2015-71 and CliFF footnote 2.
    Safely handles degenerate low == high intervals.
    """
    low_arr = np.asarray(low, dtype=np.float64)
    high_arr = np.asarray(high, dtype=np.float64)
    if mode is None:
        mode_arr = 0.5 * (low_arr + high_arr)
    else:
        mode_arr = np.clip(np.asarray(mode, dtype=np.float64), low_arr, high_arr)

    span = high_arr - low_arr
    scalar_out = size is None and low_arr.ndim == 0 and high_arr.ndim == 0 and mode_arr.ndim == 0

    if size is not None:
        low_b = np.broadcast_to(low_arr, size)
        high_b = np.broadcast_to(high_arr, size)
        mode_b = np.broadcast_to(mode_arr, size)
    else:
        low_b, high_b, mode_b = np.broadcast_arrays(low_arr, high_arr, mode_arr)

    span_b = high_b - low_b
    out = np.array(low_b, dtype=np.float64, copy=True)
    mask = span_b > 1e-15
    if np.any(mask):
        l_m = low_b[mask]
        h_m = high_b[mask]
        m_m = mode_b[mask]
        s_m = span_b[mask]
        alpha = 1.0 + lambd * (m_m - l_m) / s_m
        beta = 1.0 + lambd * (h_m - m_m) / s_m
        # Guard numerical edges when mode touches endpoint
        alpha = np.maximum(alpha, 1e-9)
        beta = np.maximum(beta, 1e-9)
        u = rng.beta(alpha, beta)
        out[mask] = l_m + u * s_m

    if scalar_out:
        return float(out.item())
    return out


def sample_lognormal_mean_sd(
    rng: np.random.Generator,
    mean: float | np.ndarray,
    sd: float | np.ndarray,
    size: int | tuple[int, ...] | None = None,
) -> float | np.ndarray:
    """Sample Lognormal parameterized by arithmetic Mean and arithmetic SD."""
    mean_arr = np.asarray(mean, dtype=np.float64)
    sd_arr = np.asarray(sd, dtype=np.float64)
    scalar_out = size is None and mean_arr.ndim == 0 and sd_arr.ndim == 0

    if size is not None:
        m = np.broadcast_to(mean_arr, size)
        s = np.broadcast_to(sd_arr, size)
    else:
        m, s = np.broadcast_arrays(mean_arr, sd_arr)

    out = np.zeros_like(m, dtype=np.float64)
    pos = m > 0.0
    if np.any(pos):
        m_p = m[pos]
        s_p = np.maximum(s[pos], 0.0)
        det = s_p <= 0.0
        vals = np.empty_like(m_p)
        if np.any(det):
            vals[det] = m_p[det]
        stoch = ~det
        if np.any(stoch):
            ms = m_p[stoch]
            ss = s_p[stoch]
            sigma2 = np.log1p((ss * ss) / (ms * ms))
            sigma = np.sqrt(sigma2)
            mu = np.log(ms) - 0.5 * sigma2
            vals[stoch] = rng.lognormal(mean=mu, sigma=sigma)
        out[pos] = vals

    if scalar_out:
        return float(out.item())
    return out


def sample_gamma_conjugate(
    rng: np.random.Generator,
    events: float | np.ndarray,
    person_years: float | np.ndarray,
    alpha_offset: float = 0.5,
    size: int | tuple[int, ...] | None = None,
) -> float | np.ndarray:
    """Sample Poisson rate lambda ~ Gamma(events + alpha_offset, rate=person_years).

    Note NumPy's rng.gamma takes (shape, scale=1/rate).
    """
    ev = np.asarray(events, dtype=np.float64)
    py = np.asarray(person_years, dtype=np.float64)
    shape = np.maximum(ev + alpha_offset, 1e-12)
    scale = 1.0 / np.maximum(py, 1e-12)
    return rng.gamma(shape=shape, scale=scale, size=size)


def sample_beta_conjugate(
    rng: np.random.Generator,
    events: float | np.ndarray,
    persons_at_risk: float | np.ndarray,
    prior_offset: float = 0.5,
    a_prior: float | None = None,
    b_prior: float | None = None,
    size: int | tuple[int, ...] | None = None,
) -> float | np.ndarray:
    """Sample Binomial/Bernoulli probability p ~ Beta(alpha, beta).

    If explicit a_prior/b_prior are supplied (e.g. Processed In-flight Bayesian DCS),
    uses alpha = events + a_prior, beta = (persons_at_risk - events) + b_prior.
    Otherwise uses conjugate offset (Jeffreys=0.5, Uniform=1.0).
    """
    ev = np.asarray(events, dtype=np.float64)
    n = np.asarray(persons_at_risk, dtype=np.float64)
    if a_prior is not None and b_prior is not None:
        alpha = np.maximum(ev + a_prior, 1e-12)
        beta = np.maximum((n - ev) + b_prior, 1e-12)
    else:
        alpha = np.maximum(ev + prior_offset, 1e-12)
        beta = np.maximum((n - ev) + prior_offset, 1e-12)
    return rng.beta(alpha, beta, size=size)


def compute_empirical_ci95(values: np.ndarray) -> tuple[float, float]:
    """2.5th and 97.5th percentiles (ICES-2015-71 empirical 95% CI)."""
    if values.size == 0:
        return (0.0, 0.0)
    lo, hi = np.percentile(values, [2.5, 97.5])
    return (float(lo), float(hi))


def compute_bootstrap_ci95(
    rng: np.random.Generator,
    binary_or_values: np.ndarray,
    n_boot: int = 1000,
) -> tuple[float, float]:
    """Nonparametric bootstrap 95% CI of sample mean (Antonsen et al. 2022)."""
    n = binary_or_values.shape[0]
    if n == 0:
        return (0.0, 0.0)
    if n_boot <= 0:
        m = float(np.mean(binary_or_values))
        return (m, m)
    # Chunked bootstrap to bound memory even at 100k trials x 1000 resamples
    means = np.empty(n_boot, dtype=np.float64)
    chunk = 100
    for start in range(0, n_boot, chunk):
        k = min(chunk, n_boot - start)
        idx = rng.integers(0, n, size=(k, n))
        means[start : start + k] = binary_or_values[idx].mean(axis=1)
    lo, hi = np.percentile(means, [2.5, 97.5])
    return (float(lo), float(hi))
