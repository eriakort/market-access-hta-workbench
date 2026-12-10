"""Patient-level bootstrap inference for time-varying Fine–Gray treatment effects.

Each replicate resamples patients and refits the proportional and interaction
Fine–Gray models, including the censoring-survival weights. Percentile limits
are calculated on the log-sHR scale at the prespecified 90-, 180- and 365-day
horizons. This is an exploratory teaching implementation for synthetic data.
"""
from __future__ import annotations

from dataclasses import dataclass
import random
from math import log

import numpy as np

from ma.rwe import Patient
from ma.rwe_fine_gray import analyse_fine_gray_time_varying_treatment


@dataclass(frozen=True)
class FineGrayTimeVaryingBootstrapEstimate:
    day: int
    estimate: float
    ci_lower: float
    ci_upper: float
    standard_error_log_sahr: float


@dataclass(frozen=True)
class FineGrayTimeVaryingBootstrapResult:
    estimates: tuple[FineGrayTimeVaryingBootstrapEstimate, ...]
    requested_replicates: int
    successful_replicates: int
    failed_replicates: int


def bootstrap_fine_gray_time_varying_treatment(
    cohort: list[Patient],
    n_bootstrap: int = 100,
    seed: int = 20261216,
) -> FineGrayTimeVaryingBootstrapResult:
    """Bootstrap time-specific treatment sHRs by resampling patients.

    The full model is refitted in every replicate. At least 80% of requested
    replicates (and at least 20) must converge. The same successful replicates
    contribute to all three horizon-specific intervals.
    """
    if n_bootstrap < 20:
        raise ValueError("n_bootstrap must be at least 20.")
    if len(cohort) < 60:
        raise ValueError("At least 60 patients are required for time-varying Fine–Gray bootstrap inference.")

    point = analyse_fine_gray_time_varying_treatment(cohort)
    point_by_day = {item.day: item.subdistribution_hazard_ratio for item in point.estimates}
    days = (90, 180, 365)
    if set(point_by_day) != set(days):
        raise ValueError("Time-varying Fine–Gray model did not return all prespecified horizons.")

    rng = random.Random(seed)
    draws: dict[int, list[float]] = {day: [] for day in days}
    for _ in range(n_bootstrap):
        sample = [cohort[rng.randrange(len(cohort))] for _ in cohort]
        try:
            fitted = analyse_fine_gray_time_varying_treatment(sample)
            values = {item.day: item.subdistribution_hazard_ratio for item in fitted.estimates}
            if set(values) != set(days) or any(
                not np.isfinite(values[day]) or values[day] <= 0 for day in days
            ):
                continue
            for day in days:
                draws[day].append(log(float(values[day])))
        except (ValueError, ArithmeticError, np.linalg.LinAlgError):
            continue

    successful = len(draws[90])
    minimum = max(20, int(np.ceil(0.8 * n_bootstrap)))
    if successful < minimum:
        raise ValueError(
            f"Only {successful} of {n_bootstrap} time-varying Fine–Gray bootstrap replicates "
            f"were estimable; at least {minimum} are required. Review arm sizes, event support, "
            "and model stability."
        )

    estimates = []
    for day in days:
        values = np.asarray(draws[day], dtype=float)
        lower, upper = np.quantile(values, [0.025, 0.975])
        estimates.append(FineGrayTimeVaryingBootstrapEstimate(
            day=day,
            estimate=float(point_by_day[day]),
            ci_lower=float(np.exp(lower)),
            ci_upper=float(np.exp(upper)),
            standard_error_log_sahr=float(np.std(values, ddof=1)),
        ))
    return FineGrayTimeVaryingBootstrapResult(
        estimates=tuple(estimates),
        requested_replicates=n_bootstrap,
        successful_replicates=successful,
        failed_replicates=n_bootstrap - successful,
    )
