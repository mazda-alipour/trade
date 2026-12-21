"""Anti-overfitting validation utilities: walk-forward, purged CV, DSR, PBO, trial registry."""

from __future__ import annotations

import itertools
import json
import math
import statistics
from datetime import datetime, timezone
from pathlib import Path
from statistics import NormalDist
from typing import Any, Sequence


def walk_forward_splits(
    n: int, train_size: int, test_size: int, step: int | None = None
) -> list[tuple[list[int], list[int]]]:
    if train_size <= 0 or test_size <= 0:
        raise ValueError("sizes must be positive")
    step = step or test_size
    splits: list[tuple[list[int], list[int]]] = []
    start = 0
    while start + train_size + test_size <= n:
        train = list(range(start, start + train_size))
        test = list(range(start + train_size, start + train_size + test_size))
        splits.append((train, test))
        start += step
    return splits


def purged_kfold_splits(n: int, k: int, purge: int = 0) -> list[tuple[list[int], list[int]]]:
    if k < 2 or n < k:
        raise ValueError("invalid k/n")
    folds = [list(range(i * n // k, (i + 1) * n // k)) for i in range(k)]
    splits: list[tuple[list[int], list[int]]] = []
    for test in folds:
        test_start, test_end = test[0], test[-1]
        train = [
            i
            for i in range(n)
            if (i < test_start - purge or i > test_end + purge) and i not in test
        ]
        splits.append((train, test))
    return splits


def combinatorial_purged_splits(
    n: int, k: int, n_test_groups: int = 2, purge: int = 0
) -> list[tuple[list[int], list[int]]]:
    if k < 2 or n < k or not (1 <= n_test_groups < k):
        raise ValueError("invalid k/n_test_groups")
    groups = [list(range(i * n // k, (i + 1) * n // k)) for i in range(k)]
    splits: list[tuple[list[int], list[int]]] = []
    for combo in itertools.combinations(range(k), n_test_groups):
        test = sorted(i for g in combo for i in groups[g])
        test_set = set(test)
        lo, hi = test[0], test[-1]
        train: list[int] = []
        for g_idx, group in enumerate(groups):
            if g_idx in combo:
                continue
            for i in group:
                if i < lo - purge or i > hi + purge:
                    train.append(i)
        splits.append((sorted(train), test))
    return splits


def _raw_kurtosis(values: Sequence[float], mean: float, std: float) -> float:
    if std == 0:
        return 3.0
    m4 = sum(((x - mean) / std) ** 4 for x in values) / len(values)
    return m4


def _skewness(values: Sequence[float], mean: float, std: float) -> float:
    if std == 0:
        return 0.0
    return sum(((x - mean) / std) ** 3 for x in values) / len(values)


def deflated_sharpe_ratio(
    returns: Sequence[float],
    trials: int = 1,
    trial_sr_std: float = 0.0,
    periods_per_year: int = 252,
) -> float:
    """Probability that the observed Sharpe exceeds the best expected from `trials` tests."""
    clean = [r for r in returns if isinstance(r, (int, float))]
    n = len(clean)
    if n < 3:
        return 0.0
    mean = statistics.fmean(clean)
    std = statistics.pstdev(clean)
    if std == 0:
        return 0.0
    sr = mean / std
    skew = _skewness(clean, mean, std)
    kurt = _raw_kurtosis(clean, mean, std)
    trials = max(1, int(trials))
    if trials > 1:
        gamma = 0.5772156649
        z1 = NormalDist().inv_cdf(1 - 1 / trials)
        z2 = NormalDist().inv_cdf(1 - 1 / (trials * math.e))
        expected_max = trial_sr_std * ((1 - gamma) * z1 + gamma * z2)
    else:
        expected_max = 0.0
    denom_sq = 1 - skew * sr + ((kurt - 1) / 4) * sr * sr
    if denom_sq <= 0:
        return 0.0
    stat = (sr - expected_max) * math.sqrt(n - 1) / math.sqrt(denom_sq)
    return NormalDist().cdf(stat)


def _strategy_perf(block: list[list[float]]) -> list[float]:
    n_strats = len(block[0]) if block else 0
    perf = [0.0] * n_strats
    for row in block:
        for j, value in enumerate(row):
            perf[j] += value
    return perf


def pbo_cscv(returns_matrix: Sequence[Sequence[float]], n_splits: int = 8) -> float:
    """Probability of backtest overfitting via CSCV. Returns value in [0, 1]."""
    n = len(returns_matrix)
    if n < 2 * n_splits or n_splits < 2 or n_splits % 2 != 0:
        raise ValueError("need at least 2*n_splits rows and even n_splits")
    n_strats = len(returns_matrix[0])
    if n_strats < 2:
        return 0.0
    block_size = n // n_splits
    blocks = [list(returns_matrix[i * block_size : (i + 1) * block_size]) for i in range(n_splits)]
    half = n_splits // 2
    logits: list[float] = []
    for is_idx in itertools.combinations(range(n_splits), half):
        is_set = set(is_idx)
        is_rows = [row for i in is_idx for row in blocks[i]]
        oos_rows = [row for i in range(n_splits) if i not in is_set for row in blocks[i]]
        is_perf = _strategy_perf(is_rows)
        oos_perf = _strategy_perf(oos_rows)
        best = max(range(n_strats), key=lambda j: is_perf[j])
        best_oos = oos_perf[best]
        rank = 1 + sum(1 for value in oos_perf if value > best_oos)
        omega = rank / (n_strats + 1)
        omega = min(max(omega, 1e-6), 1 - 1e-6)
        logits.append(math.log(omega / (1 - omega)))
    return sum(1 for value in logits if value <= 0) / len(logits)


class TrialRegistry:
    """Append-only JSONL ledger of every backtest trial."""

    def __init__(self, path: Path | str) -> None:
        self.path = Path(path)
        self.path.parent.mkdir(parents=True, exist_ok=True)

    def record(self, trial_id: str, metric: float, params: dict[str, Any] | None = None) -> None:
        entry = {
            "trial_id": trial_id,
            "metric": metric,
            "params": params or {},
            "recorded_at": datetime.now(timezone.utc).isoformat(),
        }
        with self.path.open("a", encoding="utf-8") as handle:
            handle.write(json.dumps(entry, ensure_ascii=False, sort_keys=True) + "\n")

    def entries(self) -> list[dict[str, Any]]:
        if not self.path.exists():
            return []
        return [json.loads(line) for line in self.path.read_text(encoding="utf-8").splitlines() if line.strip()]

    def count(self) -> int:
        return len(self.entries())
