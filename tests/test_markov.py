"""Removal-effect cases with hand-computed probabilities."""

from forgepath.markov import collapse_consecutive, removal_effects, removal_shares


def test_collapse_consecutive_channels():
    assert collapse_consecutive(("paid_search", "paid_search", "sdr", "sdr")) == (
        "paid_search",
        "sdr",
    )
    assert collapse_consecutive(("paid_search", "sdr", "paid_search")) == (
        "paid_search",
        "sdr",
        "paid_search",
    )


def test_simple_two_channel_removal_matches_conversion_counts():
    # 30 converting A paths, 20 converting B paths, 10_000 dead A paths.
    # Relative removal is 30/50 and 20/50. The dead paths cancel out.
    sequences = (
        [(("paid_search",), True)] * 30
        + [(("paid_social",), True)] * 20
        + [(("paid_search",), False)] * 10_000
    )
    effects, baseline = removal_effects(sequences)
    shares, _ = removal_shares(sequences)
    assert abs(baseline - (50 / 10050)) < 1e-9
    assert abs(effects["paid_search"] - 0.6) < 1e-9
    assert abs(effects["paid_social"] - 0.4) < 1e-9
    assert abs(shares["paid_search"] - 0.6) < 1e-9
    assert abs(shares["paid_social"] - 0.4) < 1e-9


def test_chain_makes_both_channels_essential():
    sequences = [(("content", "sdr"), True)] * 10
    shares, baseline = removal_shares(sequences)
    assert abs(baseline - 1.0) < 1e-9
    assert abs(shares["content"] - 0.5) < 1e-9
    assert abs(shares["sdr"] - 0.5) < 1e-9


def test_channel_that_never_converts_gets_no_share():
    sequences = (
        [(("outbound_email",), True)] * 10
        + [(("outbound_email",), False)] * 10
        + [(("partner",), False)] * 50
    )
    shares, _ = removal_shares(sequences)
    assert abs(shares["outbound_email"] - 1.0) < 1e-9
    assert shares["partner"] < 1e-9


def test_only_channel_on_converting_paths_takes_full_share():
    sequences = [(("webinar",), True)] * 5 + [(("webinar",), False)] * 5
    shares, baseline = removal_shares(sequences)
    assert abs(baseline - 0.5) < 1e-9
    assert abs(shares["webinar"] - 1.0) < 1e-9


def test_shares_are_non_negative_and_sum_to_one():
    sequences = [
        (("paid_search", "content", "sdr"), True),
        (("paid_social", "content"), True),
        (("paid_search",), False),
        (("direct", "sdr"), False),
        (("webinar",), True),
    ]
    shares, _ = removal_shares(sequences)
    assert abs(sum(shares.values()) - 1) < 1e-9
    assert all(value >= -1e-12 for value in shares.values())
