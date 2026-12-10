"""Shapley attribution on the set of channels present in an account journey.

The characteristic function ``v(S)`` is the empirical conversion rate of
accounts whose channel set contains ``S``. Order does not enter ``v``. Within
one account the Shapley value is the average marginal gain of each channel
over every permutation of that account's channels.

Negative marginals are clipped to zero and the account is renormalised so its
dollars are fully allocated (efficiency). If every marginal clips to zero, the
account falls back to an even split. Accounts that share a channel set share
a Shapley vector; it is computed once per distinct set.
"""

from __future__ import annotations

from collections.abc import Callable, Iterable
from itertools import permutations

RateFn = Callable[[frozenset[str]], float]


def make_rate(
    records: Iterable[tuple[frozenset[str], bool]],
) -> RateFn:
    """Conversion rate among accounts whose channels are a superset of ``S``."""
    stored = [(channels, bool(converted)) for channels, converted in records]
    cache: dict[frozenset[str], float] = {}

    def rate(coalition: frozenset[str]) -> float:
        key = frozenset(coalition)
        if key not in cache:
            numerator = 0
            denominator = 0
            for channels, converted in stored:
                if key <= channels:
                    denominator += 1
                    numerator += int(converted)
            cache[key] = (numerator / denominator) if denominator else 0.0
        return cache[key]

    return rate


def shapley_for_set(channel_set: frozenset[str], rate: RateFn) -> dict[str, float]:
    """Shapley shares for one channel set. Shares are non-negative and sum to 1."""
    channels = sorted(channel_set)
    n = len(channels)
    if n == 0:
        return {}
    if n == 1:
        return {channels[0]: 1.0}

    marginals = {channel: 0.0 for channel in channels}
    n_perms = 0
    for perm in permutations(channels):
        n_perms += 1
        previous: frozenset[str] = frozenset()
        previous_value = rate(previous)
        for channel in perm:
            current = previous | {channel}
            current_value = rate(current)
            marginals[channel] += current_value - previous_value
            previous = current
            previous_value = current_value
    for channel in marginals:
        marginals[channel] /= n_perms
        # A negative marginal would make a channel owe money back. Credit has
        # to stay non-negative so the later renormalisation can still assign
        # every dollar of the account to someone.
        if marginals[channel] < 0:
            marginals[channel] = 0.0
    total = sum(marginals.values())
    if total <= 1e-15:
        even = 1.0 / n
        return {channel: even for channel in channels}
    return {channel: marginals[channel] / total for channel in channels}


def shapley_shares_by_set(
    records: Iterable[tuple[frozenset[str], bool]],
) -> dict[frozenset[str], dict[str, float]]:
    """Compute one share vector per distinct non-empty channel set."""
    stored = [(frozenset(channels), bool(converted)) for channels, converted in records]
    rate = make_rate(stored)
    distinct = {channels for channels, _ in stored if channels}
    return {channel_set: shapley_for_set(channel_set, rate) for channel_set in distinct}
