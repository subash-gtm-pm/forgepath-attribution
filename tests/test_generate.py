"""The simulator is deterministic, synthetic, and spends exactly its budget."""

from forgepath.config import MEDIA_BUDGET, OPEX_MONTHLY
from forgepath.generate import build_world


def _world():
    return build_world(42)


def test_two_seeds_match_and_a_different_seed_does_not():
    first = build_world(42)
    second = build_world(42)
    other = build_world(7)
    amounts = [row["amount"] for row in first.opportunities]
    assert amounts == [row["amount"] for row in second.opportunities]
    assert amounts != [row["amount"] for row in other.opportunities]


def test_media_spend_hits_the_budget_exactly():
    world = _world()
    assert abs(sum(row["spend"] for row in world.spend) - sum(MEDIA_BUDGET.values())) < 0.01
    by_campaign: dict[str, float] = {}
    for row in world.spend:
        by_campaign[row["campaign_id"]] = by_campaign.get(row["campaign_id"], 0) + row["spend"]
    for campaign_id, budget in MEDIA_BUDGET.items():
        assert abs(by_campaign[campaign_id] - budget) < 0.01


def test_every_row_is_marked_synthetic_and_domains_are_fake():
    world = _world()
    assert world.accounts
    assert all(row["is_synthetic"] is True for row in world.accounts)
    assert all(row["is_synthetic"] is True for row in world.opportunities)
    assert all(row["domain"].endswith(".example") for row in world.accounts)
    assert len({row["domain"] for row in world.accounts}) == len(world.accounts)
    assert any(row["email"].endswith("@gmail.com") for row in world.contacts)


def test_raw_clicks_contain_duplicate_ids_and_no_account_key():
    world = _world()
    ids = [row["click_id"] for row in world.clicks]
    assert len(ids) > len(set(ids))
    assert all(row["cookie_id"] is None for row in world.clicks)
    assert "account_id" not in world.clicks[0]


def test_open_opps_have_no_close_and_won_opps_do():
    world = _world()
    stages = {row["stage"] for row in world.opportunities}
    assert "closed_won" in stages
    assert "closed_lost" in stages
    for row in world.opportunities:
        assert row["amount"] > 0
        if row["stage"] in {"discovery", "evaluation", "negotiation"}:
            assert row["close_date"] is None
        else:
            assert row["close_date"] >= row["created_at"]


def test_untracked_wins_have_no_digital_events():
    world = _world()
    untracked_accounts = {
        row["account_id"]
        for row in world.opportunities
        if row["simulation_archetype"] == "untracked"
    }
    assert len(untracked_accounts) == 3
    linked = {row["email"] for row in world.links}
    champion = {
        row["email"]
        for row in world.contacts
        if row["account_id"] in untracked_accounts and row["persona"] == "champion"
    }
    assert champion.isdisjoint(linked)
    assert champion.isdisjoint({row["email"] for row in world.emails})
    assert untracked_accounts.isdisjoint({row["account_id"] for row in world.meetings})


def test_opex_is_twelve_months_of_the_published_rates():
    world = _world()
    total = sum(row["amount"] for row in world.costs)
    expected = sum(amount for _, amount in OPEX_MONTHLY.values()) * 12
    assert abs(total - expected) < 0.01


def test_thought_leadership_is_spend_without_a_buyer_click():
    """The campaign is a deliberate wasted-spend example. Buyers never click it."""
    world = _world()
    # Before anonymous fill, buyer clicks are the ones whose gclid/li id is linked.
    linked_ids = {row["gclid"] for row in world.links if row["gclid"]} | {
        row["li_fat_id"] for row in world.links if row["li_fat_id"]
    }
    buyer_clicks = [
        row
        for row in world.clicks
        if row["campaign_id"] == "li_thought_leadership"
        and (row["gclid"] in linked_ids or row["li_fat_id"] in linked_ids)
    ]
    assert buyer_clicks == []
