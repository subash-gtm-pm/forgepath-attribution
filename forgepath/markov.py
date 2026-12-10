"""Markov removal-effect attribution.

The chain is an absorbing Markov process. Transient states are ``start`` and
the channels. Absorbing states are ``conversion`` and ``null`` (no conversion).

Removal is redirect-to-null: every transition that would have entered the
removed channel is sent to null instead, and the channel's own exits are
dropped. Journeys that needed the channel die. They are not reassigned to
whatever other channel happened to be popular. That choice is monotone: a
removal effect is never negative, aside from floating-point dust.

Shares are the removal effects normalised to 1. See
``docs/attribution-methodology.md``.
"""

from __future__ import annotations

import numpy as np

START = "__start__"
CONV = "__conv__"
NULL = "__null__"


def collapse_consecutive(channels: tuple[str, ...] | list[str]) -> tuple[str, ...]:
    """One visit per run of the same channel. A → A → B becomes A → B."""
    collapsed: list[str] = []
    for channel in channels:
        if not collapsed or collapsed[-1] != channel:
            collapsed.append(channel)
    return tuple(collapsed)


def parse_path(path: str | None) -> tuple[str, ...]:
    """Split a ``' > '`` path. A null path arrives as the string ``nan``.

    ``itertuples`` stringifies a SQL null, and treating that as a channel
    named nan would invent a touch on accounts that had none.
    """
    if path is None:
        return tuple()
    text = str(path).strip()
    if not text or text.lower() == "nan":
        return tuple()
    parts = [part.strip() for part in text.split(">")]
    return collapse_consecutive([part for part in parts if part])


def _states_for(channels: list[str]) -> tuple[list[str], dict[str, int]]:
    states = [START, *channels, CONV, NULL]
    return states, {state: i for i, state in enumerate(states)}


def _count_matrix(
    sequences: list[tuple[tuple[str, ...], bool]],
    channels: list[str],
) -> tuple[np.ndarray, dict[str, int]]:
    states, index = _states_for(channels)
    counts = np.zeros((len(states), len(states)), dtype=float)
    for path, converted in sequences:
        sequence = [START, *path, CONV if converted else NULL]
        for origin, dest in zip(sequence, sequence[1:], strict=False):
            if origin not in index or dest not in index:
                continue
            counts[index[origin], index[dest]] += 1.0
    return counts, index


def _normalize(counts: np.ndarray, index: dict[str, int]) -> np.ndarray:
    out = np.zeros_like(counts)
    null_i = index[NULL]
    conv_i = index[CONV]
    for i in range(len(counts)):
        if i == conv_i:
            out[i, conv_i] = 1.0
            continue
        if i == null_i:
            out[i, null_i] = 1.0
            continue
        total = float(counts[i].sum())
        if total <= 0:
            out[i, null_i] = 1.0
        else:
            out[i] = counts[i] / total
    return out


def _conversion_probability(transition: np.ndarray, index: dict[str, int]) -> float:
    """Probability of being absorbed in conversion, starting from start."""
    absorb = [index[CONV], index[NULL]]
    transient = [i for i in range(transition.shape[0]) if i not in absorb]
    q = transition[np.ix_(transient, transient)]
    r = transition[np.ix_(transient, absorb)]
    eye = np.eye(len(transient))
    try:
        fundamental = np.linalg.inv(eye - q)
    except np.linalg.LinAlgError:
        fundamental = np.linalg.pinv(eye - q)
    absorption = fundamental @ r
    start_local = transient.index(index[START])
    return float(absorption[start_local, 0])


def _without_channel(counts: np.ndarray, index: dict[str, int], channel: str) -> np.ndarray:
    updated = counts.copy()
    channel_i = index[channel]
    null_i = index[NULL]
    inbound = updated[:, channel_i].copy()
    updated[:, channel_i] = 0.0
    updated[:, null_i] += inbound
    updated[channel_i, :] = 0.0
    return updated


def removal_effects(
    sequences: list[tuple[tuple[str, ...], bool]],
    channels: list[str] | None = None,
) -> tuple[dict[str, float], float]:
    """Return ``(channel -> relative removal effect, baseline conversion probability)``.

    The effect is ``(P_full - P_without) / P_full``. Missing channels are omitted.
    """
    present: list[str] = []
    seen: set[str] = set()
    cleaned: list[tuple[tuple[str, ...], bool]] = []
    for path, converted in sequences:
        collapsed = collapse_consecutive(path)
        cleaned.append((collapsed, converted))
        for channel in collapsed:
            if channel not in seen:
                seen.add(channel)
                present.append(channel)
    if channels is not None:
        present = [channel for channel in channels if channel in seen]
    if not present:
        return {}, _baseline_only(cleaned)

    counts, index = _count_matrix(cleaned, present)
    baseline = _conversion_probability(_normalize(counts, index), index)
    effects: dict[str, float] = {}
    for channel in present:
        removed = _without_channel(counts, index, channel)
        probability = _conversion_probability(_normalize(removed, index), index)
        if baseline <= 1e-15:
            effects[channel] = 0.0
        else:
            effects[channel] = max(baseline - probability, 0.0) / baseline
    return effects, baseline


def _baseline_only(sequences: list[tuple[tuple[str, ...], bool]]) -> float:
    if not sequences:
        return 0.0
    return sum(1.0 for _, converted in sequences if converted) / len(sequences)


def removal_shares(
    sequences: list[tuple[tuple[str, ...], bool]],
    channels: list[str] | None = None,
) -> tuple[dict[str, float], float]:
    """Normalise removal effects so the channel shares sum to 1.

    If every effect is zero but channels exist, the channels split the credit
    evenly. Callers that have dollars on empty paths keep those dollars in an
    unattributed bucket; this function only splits the attributed pool.
    """
    effects, baseline = removal_effects(sequences, channels)
    total = sum(effects.values())
    if not effects:
        return {}, baseline
    if total <= 1e-15:
        share = 1.0 / len(effects)
        return {channel: share for channel in effects}, baseline
    return {channel: value / total for channel, value in effects.items()}, baseline
