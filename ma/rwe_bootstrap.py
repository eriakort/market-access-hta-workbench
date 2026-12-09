"""Patient-level bootstrap uncertainty for RWE estimators.

Percentile intervals resample patients, refit nuisance models in every draw,
and therefore capture more model-fitting uncertainty than a plug-in influence
curve. This remains an educational bootstrap: it does not repair bias,
positivity failures, misspecification, or an inappropriate study design.
"""
from __future__ import annotations

from dataclasses import dataclass
import math
import random
from typing import Callable

import numpy as np

from ma.rwe import Patient
from ma.rwe_ipcw import analyse_ipcw
from ma.rwe_weighting import analyse_doubly_robust


@dataclass(frozen=True)
class BootstrapResult:
    estimate: float
    standard_error: float
    ci_lower: float
    ci_upper: float
    requested_replicates: int
    successful_replicates: int
    failed_replicates: int


def _bootstrap(
    cohort: list[Patient],
    estimator: Callable[[list[Patient]], float],
    n_bootstrap: int,
    seed: int,
) -> BootstrapResult:
    if n_bootstrap < 20:
        raise ValueError("n_bootstrap must be at least 20.")
    if len(cohort) < 20:
        raise ValueError("At least 20 patients are required for bootstrap inference.")
    estimate = float(estimator(cohort))
    rng = random.Random(seed)
    values: list[float] = []
    for _ in range(n_bootstrap):
        sample = [cohort[rng.randrange(len(cohort))] for _ in cohort]
        try:
            value = float(estimator(sample))
            if math.isfinite(value):
                values.append(value)
        except (ValueError, ArithmeticError, np.linalg.LinAlgError):
            continue
    minimum = max(20, math.ceil(0.8 * n_bootstrap))
    if len(values) < minimum:
        raise ValueError(
            f"Only {len(values)} of {n_bootstrap} bootstrap replicates were estimable; "
            f"at least {minimum} are required. Review arm sizes, overlap, and model stability."
        )
    draws = np.asarray(values, dtype=float)
    return BootstrapResult(
        estimate=estimate,
        standard_error=float(np.std(draws, ddof=1)),
        ci_lower=float(np.quantile(draws, 0.025)),
        ci_upper=float(np.quantile(draws, 0.975)),
        requested_replicates=n_bootstrap,
        successful_replicates=len(values),
        failed_replicates=n_bootstrap - len(values),
    )


def bootstrap_aipw(
    cohort: list[Patient],
    n_bootstrap: int = 100,
    seed: int = 20261210,
) -> BootstrapResult:
    """Patient-level percentile bootstrap for the AIPW risk difference (pp)."""
    return _bootstrap(
        cohort,
        lambda sample: analyse_doubly_robust(sample).risk_difference,
        n_bootstrap,
        seed,
    )


def bootstrap_ipcw(
    cohort: list[Patient],
    n_bootstrap: int = 100,
    seed: int = 20261211,
) -> BootstrapResult:
    """Patient-level percentile bootstrap for the fixed-horizon IPCW RD (pp)."""
    return _bootstrap(
        cohort,
        lambda sample: analyse_ipcw(sample).risk_difference,
        n_bootstrap,
        seed,
    )
