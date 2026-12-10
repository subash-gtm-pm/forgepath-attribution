"""Simulate a year of Lumenforge's go-to-market extracts.

The output is shaped like source-system files (ads, web, webinars, sequencer,
CRM), not like an attribution model. Identity is incomplete on purpose: ad
clicks carry a click id and no account, and the warehouse has to stitch them
through cookies and gclids.

Every row is synthetic. See ``forgepath.SYNTHETIC_BANNER``.
"""

from __future__ import annotations

import json
import random
from collections import Counter, defaultdict
from dataclasses import dataclass, field
from datetime import datetime, timedelta
from pathlib import Path

import pandas as pd

from forgepath import SYNTHETIC_BANNER, __version__
from forgepath.config import (
    AS_OF,
    CREDITS_PATH,
    FY_START,
    MEDIA_BUDGET,
    OPEX_MONTHLY,
    RAW_DIR,
    SEED,
)
from forgepath.score import OUTPUT_COLUMNS

PREFIXES = [
    "Bright",
    "Cinder",
    "Harbor",
    "Silver",
    "Cedar",
    "Vesper",
    "Kindle",
    "Marrow",
    "Fathom",
    "Bramble",
    "Lark",
    "Quill",
    "Sable",
    "Weld",
    "Plover",
    "Hearth",
    "Nimbus",
    "Oak",
    "Peregrine",
    "Ivy",
]
SUFFIXES = [
    "loom",
    "well",
    "field",
    "works",
    "line",
    "ridge",
    "meter",
    "spire",
    "holt",
    "lane",
    "ford",
    "glass",
    "mint",
    "dale",
    "point",
    "craft",
    "base",
    "haven",
    "mark",
    "shore",
]
LEGAL = ["Inc", "Ltd", "Group", "Corp", "Holdings"]
INDUSTRIES = [
    "Healthcare",
    "Financial Services",
    "Manufacturing",
    "Logistics",
    "Software",
    "Energy",
    "Retail",
    "Professional Services",
]
REGIONS = ["North America", "EMEA", "APAC"]
BANDS = ["200-499", "500-1999", "2000-9999", "10000+"]
FIRST_NAMES = [
    "Alex",
    "Jordan",
    "Riley",
    "Casey",
    "Quinn",
    "Avery",
    "Morgan",
    "Taylor",
    "Reese",
    "Drew",
    "Samir",
    "Priya",
    "Elena",
    "Marcus",
    "Noah",
    "Hana",
    "Leah",
    "Owen",
    "Maya",
    "Jonah",
    "Imani",
    "Felix",
    "Nora",
    "Hugo",
    "Ruth",
    "Ade",
    "Sable",
    "Vera",
    "Nico",
    "Willa",
]
LAST_NAMES = [
    "Adler",
    "Brooks",
    "Cho",
    "Das",
    "Ellison",
    "Farooq",
    "Garcia",
    "Hoff",
    "Ibarra",
    "Johal",
    "Klein",
    "Lawal",
    "Meyer",
    "Nair",
    "Okoye",
    "Patel",
    "Quintero",
    "Rossi",
    "Sato",
    "Tran",
    "Ueda",
    "Voss",
    "Walker",
    "Xu",
    "Yilmaz",
    "Zimmer",
]
SDR_NAMES = ["Riley Chen", "Avery Quinn", "Jordan Hale", "Samir Blake"]
TITLES = {
    "champion": ["Director of RevOps", "Head of IT", "Director of Automation"],
    "economic_buyer": ["VP Operations", "CIO", "CFO"],
    "user": ["Operations Manager", "Systems Analyst", "Program Manager"],
}

CAMPAIGNS = {
    "srch_brand": {
        "campaign_name": "Search | Brand",
        "platform": "google_ads",
        "cpc": 9.0,
        "target_clicks": 10_000,
        "landing_page": "/pricing",
        "utm_source": "google",
        "utm_medium": "cpc",
        "utm_term": "lumenforge",
    },
    "srch_nonbrand_workflow": {
        "campaign_name": "Search | Nonbrand workflow",
        "platform": "google_ads",
        "cpc": 28.0,
        "target_clicks": 10_000,
        "landing_page": "/platform/workflow-automation",
        "utm_source": "google",
        "utm_medium": "cpc",
        "utm_term": "workflow automation software",
    },
    "srch_competitor": {
        "campaign_name": "Search | Competitor",
        "platform": "google_ads",
        "cpc": 35.0,
        "target_clicks": 2_000,
        "landing_page": "/compare/legacy-suite",
        "utm_source": "google",
        "utm_medium": "cpc",
        "utm_term": "legacy suite alternative",
    },
    "li_awareness_vp_ops": {
        "campaign_name": "LinkedIn | VP Ops awareness",
        "platform": "linkedin_ads",
        "cpc": 44.0,
        "target_clicks": 5_000,
        "landing_page": "/lp/vp-operations",
        "utm_source": "linkedin",
        "utm_medium": "cpc",
        "utm_term": None,
    },
    "li_retarget_demo": {
        "campaign_name": "LinkedIn | Demo retargeting",
        "platform": "linkedin_ads",
        "cpc": 32.0,
        "target_clicks": 2_500,
        "landing_page": "/demo",
        "utm_source": "linkedin",
        "utm_medium": "cpc",
        "utm_term": None,
    },
    "li_thought_leadership": {
        "campaign_name": "LinkedIn | Thought leadership",
        "platform": "linkedin_ads",
        "cpc": 20.0,
        "target_clicks": 1_500,
        "landing_page": "/resources/roi-guide",
        "utm_source": "linkedin",
        "utm_medium": "cpc",
        "utm_term": None,
    },
}

# Won / lost / open counts, base ACV, sales-cycle range, days from first touch to create.
ARCHETYPES = [
    ("inbound_nonbrand", 16, 8, 6, 72_000, (58, 88), 28),
    ("linkedin_assist", 10, 5, 4, 110_000, (70, 100), 130),
    ("outbound", 20, 10, 5, 42_000, (35, 70), 18),
    ("webinar", 12, 4, 3, 56_000, (45, 80), 20),
    ("organic", 10, 6, 4, 64_000, (50, 90), 42),
    ("partner_direct", 8, 4, 3, 50_000, (40, 75), 110),
    ("long_enterprise", 8, 3, 4, 150_000, (100, 130), 160),
    ("untracked", 3, 0, 0, 38_000, (40, 60), 0),
]

WEBINAR_SERIES = [
    ("wb_automation_roi", "Automation ROI Working Session"),
    ("wb_it_leaders", "What IT Leaders Automated"),
    ("wb_security_review", "Security Review Without the Spreadsheet"),
    ("wb_ops_swivel", "Replacing the Ops Swivel Chair"),
]

STRING_COLUMNS = {
    "accounts": [
        "account_id",
        "account_name",
        "domain",
        "industry",
        "employee_band",
        "region",
        "simulation_cohort",
    ],
    "contacts": ["contact_id", "account_id", "email", "full_name", "title", "persona"],
    "opportunities": [
        "opportunity_id",
        "account_id",
        "opportunity_name",
        "stage",
        "simulation_archetype",
    ],
    "opportunity_contact_roles": ["opportunity_id", "contact_id", "role_name"],
    "ad_clicks": [
        "click_id",
        "platform",
        "campaign_id",
        "campaign_name",
        "gclid",
        "li_fat_id",
        "cookie_id",
        "utm_source",
        "utm_medium",
        "utm_campaign",
        "utm_content",
        "utm_term",
        "landing_page",
    ],
    "ad_spend_daily": ["platform", "campaign_id", "campaign_name"],
    "web_sessions": [
        "session_id",
        "cookie_id",
        "utm_source",
        "utm_medium",
        "utm_campaign",
        "utm_content",
        "utm_term",
        "referrer",
        "gclid",
        "li_fat_id",
        "landing_page",
        "content_title",
        "email_entered",
    ],
    "webinar_attendance": [
        "attendance_id",
        "platform",
        "webinar_id",
        "webinar_name",
        "campaign_name",
        "email",
    ],
    "email_events": [
        "event_id",
        "sequencer",
        "sequence_name",
        "campaign_name",
        "email",
        "event_type",
    ],
    "sdr_meetings": ["meeting_id", "email", "account_id", "sdr_name", "meeting_type"],
    "identity_links": ["link_id", "cookie_id", "email", "gclid", "li_fat_id", "method"],
    "cost_centers_monthly": ["channel", "cost_type"],
}


@dataclass
class AccountCtx:
    account_id: str
    account_name: str
    domain: str
    champion_email: str
    champion_id: str
    cookie: str
    cookies: set[str] = field(default_factory=set)
    gclids: set[str] = field(default_factory=set)
    li_ids: set[str] = field(default_factory=set)
    link_email: str | None = None
    link_at: datetime | None = None
    link_method: str | None = None


class World:
    def __init__(self) -> None:
        self.accounts: list[dict] = []
        self.contacts: list[dict] = []
        self.opportunities: list[dict] = []
        self.roles: list[dict] = []
        self.clicks: list[dict] = []
        self.sessions: list[dict] = []
        self.webinars: list[dict] = []
        self.emails: list[dict] = []
        self.meetings: list[dict] = []
        self.links: list[dict] = []
        self.costs: list[dict] = []
        self.spend: list[dict] = []
        self._seq: dict[str, int] = defaultdict(int)
        self.contexts: list[AccountCtx] = []

    def nid(self, prefix: str, width: int = 5) -> str:
        self._seq[prefix] += 1
        return f"{prefix}_{self._seq[prefix]:0{width}d}"


def _company(index: int) -> tuple[str, str]:
    stem = f"{PREFIXES[index % len(PREFIXES)]}{SUFFIXES[(index // len(PREFIXES)) % len(SUFFIXES)]}"
    # 20×20 stems. Past that, suffix the index so domains stay unique and obviously fake.
    if index >= len(PREFIXES) * len(SUFFIXES):
        stem = f"{stem}{index}"
    name = f"{stem} {LEGAL[index % len(LEGAL)]}"
    return name, f"{stem.lower()}.example"


def _person(index: int) -> tuple[str, str]:
    first = FIRST_NAMES[index % len(FIRST_NAMES)]
    last = LAST_NAMES[(index // len(FIRST_NAMES)) % len(LAST_NAMES)]
    return first, last


def _stamp(anchor: datetime, days: int, hour: int = 15, minute: int = 0) -> datetime:
    base = datetime(anchor.year, anchor.month, anchor.day, hour, minute, 0)
    return base + timedelta(days=days)


def _webinar_for(when: datetime) -> tuple[str, str]:
    quarter = (when.month - 1) // 3
    return WEBINAR_SERIES[quarter]


def _money(rng: random.Random, base: float) -> float:
    factor = 1 + (rng.random() * 0.16 - 0.08)
    return float(int(round(base * factor / 100.0) * 100))


def _place(
    rng: random.Random, lead_days: int, cycle_days: int, stage: str
) -> tuple[datetime, datetime | None]:
    if stage == "open":
        created = AS_OF - timedelta(days=rng.randint(18, 75))
        return created, None
    latest = AS_OF - timedelta(days=cycle_days + 2)
    earliest = FY_START + timedelta(days=lead_days + 1)
    if earliest > latest:
        earliest = latest - timedelta(days=1)
    span = max((latest - earliest).days, 0)
    created = earliest + timedelta(days=rng.randint(0, span))
    return created, created + timedelta(days=cycle_days)


def _open_stage(rng: random.Random) -> str:
    return rng.choice(["discovery", "evaluation", "negotiation"])


def _keep(when: datetime, close_at: datetime | None) -> bool:
    if when < FY_START or when > AS_OF:
        return False
    if close_at is not None and when > close_at:
        return False
    return True


def _utm(
    source: str | None,
    medium: str | None,
    campaign: str | None,
    content: str | None,
    term: str | None,
) -> dict:
    return {
        "utm_source": source,
        "utm_medium": medium,
        "utm_campaign": campaign,
        "utm_content": content,
        "utm_term": term,
    }


def _add_click(world: World, ctx: AccountCtx | None, when: datetime, campaign_id: str) -> None:
    camp = CAMPAIGNS[campaign_id]
    click_id = world.nid("clk", 6)
    gclid = f"gclid_{click_id}" if camp["platform"] == "google_ads" else None
    li_fat_id = f"li_{click_id}" if camp["platform"] == "linkedin_ads" else None
    world.clicks.append(
        {
            "click_id": click_id,
            "platform": camp["platform"],
            "campaign_id": campaign_id,
            "campaign_name": camp["campaign_name"],
            "occurred_at": when,
            "cost": camp["cpc"],
            "gclid": gclid,
            "li_fat_id": li_fat_id,
            # The ad platform does not know the site cookie. Null here is what
            # forces the warehouse to stitch the click through gclid or li_fat_id.
            "cookie_id": None,
            "utm_source": camp["utm_source"],
            "utm_medium": camp["utm_medium"],
            "utm_campaign": campaign_id,
            "utm_content": "ad",
            "utm_term": camp["utm_term"],
            "landing_page": camp["landing_page"],
            "is_synthetic": True,
        }
    )
    _add_session(
        world,
        cookie=ctx.cookie if ctx else f"ck_anon_{click_id}",
        when=when + timedelta(minutes=1),
        landing=camp["landing_page"],
        referrer="",
        gclid=gclid,
        li_fat_id=li_fat_id,
        email=None,
        content=False,
        title=None,
        demo=False,
        page_count=2,
        **_utm(camp["utm_source"], camp["utm_medium"], campaign_id, "ad", camp["utm_term"]),
    )
    if ctx is not None:
        ctx.cookies.add(ctx.cookie)
        if gclid:
            ctx.gclids.add(gclid)
        if li_fat_id:
            ctx.li_ids.add(li_fat_id)


def _add_session(
    world: World,
    cookie: str,
    when: datetime,
    landing: str,
    referrer: str,
    gclid: str | None,
    li_fat_id: str | None,
    email: str | None,
    content: bool,
    title: str | None,
    demo: bool,
    page_count: int,
    utm_source: str | None,
    utm_medium: str | None,
    utm_campaign: str | None,
    utm_content: str | None,
    utm_term: str | None,
) -> None:
    world.sessions.append(
        {
            "session_id": world.nid("ses", 6),
            "cookie_id": cookie,
            "occurred_at": when,
            "utm_source": utm_source,
            "utm_medium": utm_medium,
            "utm_campaign": utm_campaign,
            "utm_content": utm_content,
            "utm_term": utm_term,
            "referrer": referrer,
            "gclid": gclid,
            "li_fat_id": li_fat_id,
            "landing_page": landing,
            "page_count": page_count,
            "content_download": content,
            "content_title": title,
            "email_entered": email,
            "is_demo_request": demo,
            "is_synthetic": True,
        }
    )


def _remember_link(ctx: AccountCtx, email: str, when: datetime, method: str) -> None:
    ctx.cookies.add(ctx.cookie)
    ctx.link_email = email
    if ctx.link_at is None or when < ctx.link_at:
        ctx.link_at = when
        ctx.link_method = method


def _add_content(world: World, ctx: AccountCtx, when: datetime, title: str) -> None:
    _add_session(
        world,
        cookie=ctx.cookie,
        when=when,
        landing="/resources/roi-guide",
        referrer="https://www.google.com/search?q=workflow+automation+roi",
        gclid=None,
        li_fat_id=None,
        email=ctx.champion_email,
        content=True,
        title=title,
        demo=False,
        page_count=4,
        **_utm(None, None, None, None, None),
    )
    _remember_link(ctx, ctx.champion_email, when, "content_form")


def _add_organic(
    world: World, ctx: AccountCtx, when: datetime, landing: str, email: str | None
) -> None:
    _add_session(
        world,
        cookie=ctx.cookie,
        when=when,
        landing=landing,
        referrer="https://www.google.com/search?q=replace+ops+spreadsheet",
        gclid=None,
        li_fat_id=None,
        email=email,
        content=False,
        title=None,
        demo=False,
        page_count=3,
        **_utm(None, None, None, None, None),
    )
    if email:
        _remember_link(ctx, email, when, "known_user")


def _add_partner(world: World, ctx: AccountCtx, when: datetime) -> None:
    _add_session(
        world,
        cookie=ctx.cookie,
        when=when,
        landing="/pricing",
        referrer="https://marketplace.northwind-software.example/lumenforge",
        gclid=None,
        li_fat_id=None,
        email=None,
        content=False,
        title=None,
        demo=False,
        page_count=3,
        **_utm("partner", "referral", "partner_marketplace", None, None),
    )
    ctx.cookies.add(ctx.cookie)


def _add_direct(world: World, ctx: AccountCtx, when: datetime, landing: str, demo: bool) -> None:
    _add_session(
        world,
        cookie=ctx.cookie,
        when=when,
        landing=landing,
        referrer="",
        gclid=None,
        li_fat_id=None,
        email=ctx.champion_email if demo else None,
        content=False,
        title=None,
        demo=demo,
        page_count=5 if demo else 2,
        **_utm(None, None, None, None, None),
    )
    ctx.cookies.add(ctx.cookie)
    if demo:
        _remember_link(ctx, ctx.champion_email, when, "demo_form")


def _add_webinar(world: World, ctx: AccountCtx, when: datetime) -> None:
    webinar_id, webinar_name = _webinar_for(when)
    world.webinars.append(
        {
            "attendance_id": world.nid("web", 5),
            "platform": "hallway",
            "webinar_id": webinar_id,
            "webinar_name": webinar_name,
            "campaign_name": webinar_name,
            "email": ctx.champion_email,
            "registered_at": when - timedelta(days=5),
            "attended": True,
            "attended_at": when,
            "engagement_minutes": 28,
            "is_synthetic": True,
        }
    )


def _add_email(
    world: World,
    email: str,
    when: datetime,
    event_type: str,
    sequence: str,
    campaign: str,
) -> None:
    world.emails.append(
        {
            "event_id": world.nid("em", 6),
            "sequencer": "northstar",
            "sequence_name": sequence,
            "campaign_name": campaign,
            "email": email,
            "event_type": event_type,
            "occurred_at": when,
            "is_synthetic": True,
        }
    )
    if event_type == "send" and len(world.emails) % 3 != 0:
        world.emails.append(
            {
                "event_id": world.nid("em", 6),
                "sequencer": "northstar",
                "sequence_name": sequence,
                "campaign_name": campaign,
                "email": email,
                "event_type": "open",
                "occurred_at": when + timedelta(hours=3),
                "is_synthetic": True,
            }
        )


def _add_meeting(
    world: World,
    ctx: AccountCtx,
    when: datetime,
    meeting_type: str,
    held: bool,
) -> None:
    world.meetings.append(
        {
            "meeting_id": world.nid("mtg", 5),
            "email": ctx.champion_email,
            "account_id": ctx.account_id,
            "sdr_name": SDR_NAMES[world._seq["mtg"] % len(SDR_NAMES)],
            "meeting_type": meeting_type,
            "occurred_at": when,
            "held": held,
            "is_synthetic": True,
        }
    )


def _emit(
    world: World, ctx: AccountCtx, created: datetime, close_at: datetime | None, spec: tuple
) -> None:
    day, kind = spec[0], spec[1]
    when = _stamp(created, day, hour=10 + (abs(day) % 7))
    if not _keep(when, close_at):
        return
    if kind == "ad":
        _add_click(world, ctx, when, spec[2])
    elif kind == "content":
        _add_content(world, ctx, when, spec[2])
    elif kind == "organic":
        _add_organic(world, ctx, when, spec[2], None)
    elif kind == "partner":
        _add_partner(world, ctx, when)
    elif kind == "direct":
        _add_direct(world, ctx, when, spec[2], demo=False)
    elif kind == "demo":
        _add_direct(world, ctx, when, "/demo", demo=True)
    elif kind == "webinar":
        _add_webinar(world, ctx, when)
    elif kind == "email_send":
        _add_email(world, ctx.champion_email, when, "send", spec[2], spec[3])
    elif kind == "email_reply":
        _add_email(world, ctx.champion_email, when, "reply", spec[2], spec[3])
    elif kind == "meeting":
        _add_meeting(world, ctx, when, spec[2], held=True)
    else:
        raise ValueError(kind)


def _journey(archetype: str, stage: str, with_late_webinar: bool) -> list[tuple]:
    """Touch offsets are days relative to opportunity create. Negative is pre-create."""
    if archetype == "untracked":
        return []
    if archetype == "inbound_nonbrand":
        events = [
            (-28, "ad", "srch_nonbrand_workflow"),
            (-16, "content", "Workflow ROI guide"),
            (-6, "ad", "srch_brand"),
            (-1, "demo"),
            (12, "meeting", "inbound_demo"),
        ]
        if stage == "lost":
            events.insert(2, (-22, "ad", "srch_competitor"))
        if with_late_webinar and stage != "lost":
            events.append((32, "webinar"))
        return events
    if archetype == "linkedin_assist":
        events = [
            (-130, "ad", "li_awareness_vp_ops"),
            (-40, "ad", "li_retarget_demo"),
            (-24, "content", "What changed in enterprise workflow"),
            (-12, "ad", "srch_brand"),
            (-1, "demo"),
            (8, "meeting", "inbound_demo"),
        ]
        if stage == "lost":
            events.append((-22, "ad", "srch_competitor"))
        if with_late_webinar and stage != "lost":
            events.append((28, "webinar"))
        return events
    if archetype == "outbound":
        return [
            (-18, "email_send", "ob_vp_ops_cold_v3", "Outbound | VP Ops cold v3"),
            (-4, "email_reply", "ob_vp_ops_cold_v3", "Outbound | VP Ops cold v3"),
            (6, "meeting", "outbound_discovery"),
        ]
    if archetype == "webinar":
        return [
            (-18, "webinar"),
            (-8, "email_send", "ob_webinar_followup", "Outbound | Webinar follow-up"),
            (-3, "email_reply", "ob_webinar_followup", "Outbound | Webinar follow-up"),
            (-1, "demo"),
            (7, "meeting", "inbound_demo"),
        ]
    if archetype == "organic":
        return [
            (-42, "organic", "/blog/replace-the-swivel-chair"),
            (-22, "content", "Ops automation field guide"),
            (-9, "organic", "/pricing"),
            (-1, "demo"),
            (6, "meeting", "inbound_demo"),
            (28, "webinar") if with_late_webinar else (-9, "organic", "/customers"),
        ]
    if archetype == "partner_direct":
        return [
            (-110, "partner"),
            (-18, "direct", "/pricing"),
            (-1, "demo"),
            (5, "meeting", "inbound_demo"),
        ]
    if archetype == "long_enterprise":
        return [
            (-160, "ad", "li_awareness_vp_ops"),
            (-100, "organic", "/blog/replace-the-swivel-chair"),
            (-70, "ad", "li_retarget_demo"),
            (-40, "webinar"),
            (-18, "content", "Security review checklist"),
            (-8, "ad", "srch_brand"),
            (-1, "demo"),
            (15, "meeting", "inbound_demo"),
            (36, "webinar"),
        ]
    raise ValueError(archetype)


def _add_account_row(
    world: World, ctx_index: int, cohort: str, created_at: datetime
) -> tuple[str, str, str]:
    name, domain = _company(ctx_index)
    account_id = world.nid("acc", 4)
    world.accounts.append(
        {
            "account_id": account_id,
            "account_name": name,
            "domain": domain,
            "industry": INDUSTRIES[ctx_index % len(INDUSTRIES)],
            "employee_band": BANDS[ctx_index % len(BANDS)],
            "region": REGIONS[ctx_index % len(REGIONS)],
            "simulation_cohort": cohort,
            "created_at": created_at,
            "is_synthetic": True,
        }
    )
    return account_id, name, domain


def _add_contact(
    world: World,
    account_id: str,
    domain: str,
    person_index: int,
    persona: str,
    created_at: datetime,
    freemail: bool,
) -> dict:
    first, last = _person(person_index)
    contact_id = world.nid("con", 5)
    if freemail:
        email = f"{first}.{last}.{person_index}@gmail.com".lower()
    else:
        email = f"{first}.{last}@{domain}".lower()
    row = {
        "contact_id": contact_id,
        "account_id": account_id,
        "email": email,
        "full_name": f"{first} {last}",
        "title": TITLES[persona][person_index % len(TITLES[persona])],
        "persona": persona,
        "created_at": created_at,
        "is_synthetic": True,
    }
    world.contacts.append(row)
    return row


def _build_buyers(world: World, rng: random.Random) -> None:
    person_index = 0
    company_index = 0
    freemail_remaining = 8
    for archetype, n_won, n_lost, n_open, acv, cycle_range, lead in ARCHETYPES:
        for stage, count in (("closed_won", n_won), ("closed_lost", n_lost), ("open", n_open)):
            for _ in range(count):
                cycle = rng.randint(*cycle_range)
                created, close = _place(rng, lead, cycle, "open" if stage == "open" else stage)
                stage_name = _open_stage(rng) if stage == "open" else stage
                amount = _money(rng, acv)
                late = rng.random() < 0.55
                account_id, account_name, domain = _add_account_row(
                    world,
                    company_index,
                    "untracked" if archetype == "untracked" else "buyer",
                    created - timedelta(days=lead + 3),
                )
                champion = _add_contact(
                    world,
                    account_id,
                    domain,
                    person_index,
                    "champion",
                    created - timedelta(days=lead + 2),
                    False,
                )
                person_index += 1
                buyer = _add_contact(
                    world,
                    account_id,
                    domain,
                    person_index,
                    "economic_buyer",
                    created - timedelta(days=lead + 2),
                    freemail_remaining > 0,
                )
                if freemail_remaining > 0:
                    freemail_remaining -= 1
                person_index += 1
                user = _add_contact(
                    world,
                    account_id,
                    domain,
                    person_index,
                    "user",
                    created - timedelta(days=10),
                    False,
                )
                person_index += 1
                company_index += 1
                opp_id = world.nid("opp", 4)
                world.opportunities.append(
                    {
                        "opportunity_id": opp_id,
                        "account_id": account_id,
                        "opportunity_name": f"{account_name} — Workflow platform",
                        "stage": stage_name,
                        "amount": amount,
                        "created_at": created,
                        "close_date": close,
                        "simulation_archetype": archetype,
                        "is_synthetic": True,
                    }
                )
                for contact, role, primary in (
                    (champion, "champion", True),
                    (buyer, "economic_buyer", False),
                    (user, "influencer", False),
                ):
                    world.roles.append(
                        {
                            "opportunity_id": opp_id,
                            "contact_id": contact["contact_id"],
                            "role_name": role,
                            "is_primary": primary,
                            "is_synthetic": True,
                        }
                    )
                ctx = AccountCtx(
                    account_id=account_id,
                    account_name=account_name,
                    domain=domain,
                    champion_email=champion["email"],
                    champion_id=champion["contact_id"],
                    cookie=f"ck_{champion['contact_id']}",
                )
                world.contexts.append(ctx)
                for spec in _journey(archetype, stage, late):
                    _emit(world, ctx, created, close, spec)
                if archetype == "inbound_nonbrand" and stage == "closed_won" and rng.random() < 0.4:
                    mobile = f"ck_{champion['contact_id']}_m"
                    when = _stamp(created, -20, hour=19)
                    if _keep(when, close):
                        # Second device, same person. The form-fill link has to stitch it.
                        ctx.cookies.add(mobile)
                        _add_session(
                            world,
                            cookie=mobile,
                            when=when,
                            landing="/blog/replace-the-swivel-chair",
                            referrer="https://www.google.com/search?q=replace+ops+spreadsheet",
                            gclid=None,
                            li_fat_id=None,
                            email=None,
                            content=False,
                            title=None,
                            demo=False,
                            page_count=2,
                            **_utm(None, None, None, None, None),
                        )


def _build_non_converting(world: World, rng: random.Random) -> None:
    company_index = len(world.accounts)
    person_index = len(world.contacts)

    def blank_account(cohort: str, created_at: datetime) -> AccountCtx:
        nonlocal company_index, person_index
        account_id, name, domain = _add_account_row(world, company_index, cohort, created_at)
        company_index += 1
        contact = _add_contact(
            world, account_id, domain, person_index, "champion", created_at, False
        )
        person_index += 1
        ctx = AccountCtx(
            account_id=account_id,
            account_name=name,
            domain=domain,
            champion_email=contact["email"],
            champion_id=contact["contact_id"],
            cookie=f"ck_{contact['contact_id']}",
        )
        world.contexts.append(ctx)
        return ctx

    for i in range(140):
        created = FY_START + timedelta(days=20 + (i * 2) % 300)
        ctx = blank_account("outbound_silence", created)
        for offset, event in ((0, "send"), (5, "send"), (11, "send")):
            when = _stamp(created, offset, hour=9)
            if _keep(when, None):
                _add_email(
                    world,
                    ctx.champion_email,
                    when,
                    event,
                    "ob_vp_ops_cold_v3",
                    "Outbound | VP Ops cold v3",
                )

    for i in range(60):
        created = FY_START + timedelta(days=30 + (i * 3) % 280)
        ctx = blank_account("engaged_ad", created)
        _add_click(world, ctx, _stamp(created, 2, hour=11), "srch_nonbrand_workflow")
        _add_click(world, ctx, _stamp(created, 9, hour=14), "li_awareness_vp_ops")
        _add_content(world, ctx, _stamp(created, 15, hour=16), "Workflow ROI guide")

    for i in range(36):
        created = FY_START + timedelta(days=40 + (i * 5) % 260)
        ctx = blank_account("webinar_no_opp", created)
        when = _stamp(created, 4, hour=17)
        if _keep(when, None):
            _add_webinar(world, ctx, when)

    for i in range(30):
        created = FY_START + timedelta(days=15 + (i * 7) % 300)
        ctx = blank_account("organic_known", created)
        when = _stamp(created, 1, hour=13)
        if _keep(when, None):
            _add_organic(world, ctx, when, "/blog/replace-the-swivel-chair", ctx.champion_email)

    # Registrations that never became attendance. Funnel-only, not a touch.
    silence = [
        ctx
        for ctx in world.contexts
        if ctx.account_id
        in {
            row["account_id"]
            for row in world.accounts
            if row["simulation_cohort"] == "outbound_silence"
        }
    ]
    for i, ctx in enumerate(silence[:25]):
        when = _stamp(FY_START + timedelta(days=50 + i * 8), 0, hour=12)
        webinar_id, webinar_name = _webinar_for(when)
        world.webinars.append(
            {
                "attendance_id": world.nid("web", 5),
                "platform": "hallway",
                "webinar_id": webinar_id,
                "webinar_name": webinar_name,
                "campaign_name": webinar_name,
                "email": ctx.champion_email,
                "registered_at": when,
                "attended": False,
                "attended_at": None,
                "engagement_minutes": None,
                "is_synthetic": True,
            }
        )

    # Meetings logged and not held. Staging drops them.
    buyers = [
        ctx
        for ctx in world.contexts
        if any(
            row["account_id"] == ctx.account_id and row["simulation_cohort"] == "buyer"
            for row in world.accounts
        )
    ]
    for ctx in buyers[:12]:
        _add_meeting(world, ctx, _stamp(AS_OF, -40, hour=15), "inbound_demo", held=False)

    del rng


def _emit_links(world: World) -> None:
    for ctx in world.contexts:
        if not ctx.link_email or ctx.link_at is None:
            continue
        for cookie in sorted(ctx.cookies):
            world.links.append(
                {
                    "link_id": world.nid("lnk", 6),
                    "cookie_id": cookie,
                    "email": ctx.link_email,
                    "gclid": None,
                    "li_fat_id": None,
                    "linked_at": ctx.link_at,
                    "method": ctx.link_method,
                    "is_synthetic": True,
                }
            )
        for gclid in sorted(ctx.gclids):
            world.links.append(
                {
                    "link_id": world.nid("lnk", 6),
                    "cookie_id": None,
                    "email": ctx.link_email,
                    "gclid": gclid,
                    "li_fat_id": None,
                    "linked_at": ctx.link_at,
                    "method": ctx.link_method,
                    "is_synthetic": True,
                }
            )
        for li_fat_id in sorted(ctx.li_ids):
            world.links.append(
                {
                    "link_id": world.nid("lnk", 6),
                    "cookie_id": None,
                    "email": ctx.link_email,
                    "gclid": None,
                    "li_fat_id": li_fat_id,
                    "linked_at": ctx.link_at,
                    "method": ctx.link_method,
                    "is_synthetic": True,
                }
            )


def _fill_anonymous(world: World, rng: random.Random) -> None:
    counts = Counter(click["campaign_id"] for click in world.clicks)
    span = int((AS_OF - FY_START).total_seconds())
    for campaign_id, camp in CAMPAIGNS.items():
        have = counts[campaign_id]
        if have > camp["target_clicks"]:
            raise RuntimeError(
                f"{campaign_id} has {have} identified clicks, above the budgeted {camp['target_clicks']}"
            )
        for _ in range(camp["target_clicks"] - have):
            when = FY_START + timedelta(seconds=rng.randint(0, span))
            _add_click(world, None, when, campaign_id)


def _spend_from_clicks(clicks: list[dict]) -> list[dict]:
    frame = pd.DataFrame(clicks)
    frame["spend_date"] = pd.to_datetime(frame["occurred_at"]).dt.floor("D")
    grouped = frame.groupby(
        ["spend_date", "platform", "campaign_id", "campaign_name"], as_index=False
    ).agg(spend=("cost", "sum"), clicks=("click_id", "nunique"))
    grouped["impressions"] = (grouped["clicks"] * 60).astype(int)
    grouped["is_synthetic"] = True
    grouped["spend"] = grouped["spend"].round(2)
    return grouped.to_dict(orient="records")


def _inject_duplicates(world: World) -> None:
    for click in list(world.clicks[:25]):
        clone = dict(click)
        clone["occurred_at"] = click["occurred_at"] + timedelta(seconds=5)
        world.clicks.append(clone)
    sends = [row for row in world.emails if row["event_type"] == "send"]
    for row in sends[:8]:
        clone = dict(row)
        clone["occurred_at"] = row["occurred_at"] + timedelta(seconds=9)
        world.emails.append(clone)


def _costs(world: World) -> None:
    year, month = 2025, 10
    for _ in range(12):
        month_start = datetime(year, month, 1)
        for channel, (cost_type, amount) in OPEX_MONTHLY.items():
            world.costs.append(
                {
                    "month_start": month_start,
                    "channel": channel,
                    "cost_type": cost_type,
                    "amount": amount,
                    "is_synthetic": True,
                }
            )
        month += 1
        if month == 13:
            month = 1
            year += 1


def build_world(seed: int = SEED) -> World:
    """Build the full synthetic extract. ``seed`` makes it reproducible."""
    rng = random.Random(seed)
    world = World()
    _build_buyers(world, rng)
    _build_non_converting(world, rng)
    _emit_links(world)
    base_clicks = list(world.clicks)
    _fill_anonymous(world, rng)
    # Spend is taken before duplicate click ids are injected.
    world.spend = _spend_from_clicks(world.clicks)
    _inject_duplicates(world)
    _costs(world)
    # Silence the unused binding if a future edit drops base_clicks.
    del base_clicks
    expected = sum(MEDIA_BUDGET.values())
    actual = round(sum(row["spend"] for row in world.spend), 2)
    if abs(actual - expected) > 0.01:
        raise RuntimeError(f"media spend {actual} != budget {expected}")
    return world


def _frame(rows: list[dict], columns: list[str], strings: list[str]) -> pd.DataFrame:
    frame = pd.DataFrame(rows)
    for column in columns:
        if column not in frame.columns:
            frame[column] = pd.NA
    frame = frame[columns]
    for column in strings:
        frame[column] = frame[column].astype("string")
    return frame


def write_world(world: World, raw_dir: Path = RAW_DIR) -> dict:
    raw_dir.mkdir(parents=True, exist_ok=True)
    tables = {
        "accounts": world.accounts,
        "contacts": world.contacts,
        "opportunities": world.opportunities,
        "opportunity_contact_roles": world.roles,
        "ad_clicks": world.clicks,
        "ad_spend_daily": world.spend,
        "web_sessions": world.sessions,
        "webinar_attendance": world.webinars,
        "email_events": world.emails,
        "sdr_meetings": world.meetings,
        "identity_links": world.links,
        "cost_centers_monthly": world.costs,
    }
    column_order = {
        "accounts": [
            "account_id",
            "account_name",
            "domain",
            "industry",
            "employee_band",
            "region",
            "simulation_cohort",
            "created_at",
            "is_synthetic",
        ],
        "contacts": [
            "contact_id",
            "account_id",
            "email",
            "full_name",
            "title",
            "persona",
            "created_at",
            "is_synthetic",
        ],
        "opportunities": [
            "opportunity_id",
            "account_id",
            "opportunity_name",
            "stage",
            "amount",
            "created_at",
            "close_date",
            "simulation_archetype",
            "is_synthetic",
        ],
        "opportunity_contact_roles": [
            "opportunity_id",
            "contact_id",
            "role_name",
            "is_primary",
            "is_synthetic",
        ],
        "ad_clicks": [
            "click_id",
            "platform",
            "campaign_id",
            "campaign_name",
            "occurred_at",
            "cost",
            "gclid",
            "li_fat_id",
            "cookie_id",
            "utm_source",
            "utm_medium",
            "utm_campaign",
            "utm_content",
            "utm_term",
            "landing_page",
            "is_synthetic",
        ],
        "ad_spend_daily": [
            "spend_date",
            "platform",
            "campaign_id",
            "campaign_name",
            "spend",
            "impressions",
            "clicks",
            "is_synthetic",
        ],
        "web_sessions": [
            "session_id",
            "cookie_id",
            "occurred_at",
            "utm_source",
            "utm_medium",
            "utm_campaign",
            "utm_content",
            "utm_term",
            "referrer",
            "gclid",
            "li_fat_id",
            "landing_page",
            "page_count",
            "content_download",
            "content_title",
            "email_entered",
            "is_demo_request",
            "is_synthetic",
        ],
        "webinar_attendance": [
            "attendance_id",
            "platform",
            "webinar_id",
            "webinar_name",
            "campaign_name",
            "email",
            "registered_at",
            "attended",
            "attended_at",
            "engagement_minutes",
            "is_synthetic",
        ],
        "email_events": [
            "event_id",
            "sequencer",
            "sequence_name",
            "campaign_name",
            "email",
            "event_type",
            "occurred_at",
            "is_synthetic",
        ],
        "sdr_meetings": [
            "meeting_id",
            "email",
            "account_id",
            "sdr_name",
            "meeting_type",
            "occurred_at",
            "held",
            "is_synthetic",
        ],
        "identity_links": [
            "link_id",
            "cookie_id",
            "email",
            "gclid",
            "li_fat_id",
            "linked_at",
            "method",
            "is_synthetic",
        ],
        "cost_centers_monthly": ["month_start", "channel", "cost_type", "amount", "is_synthetic"],
    }
    counts = {}
    for name, rows in tables.items():
        frame = _frame(rows, column_order[name], STRING_COLUMNS.get(name, []))
        frame.to_parquet(raw_dir / f"{name}.parquet", index=False)
        counts[name] = int(len(frame))
    won = [row for row in world.opportunities if row["stage"] == "closed_won"]
    manifest = {
        "banner": SYNTHETIC_BANNER,
        "generator_version": __version__,
        "seed": SEED,
        "as_of": AS_OF.date().isoformat(),
        "fy_start": FY_START.date().isoformat(),
        "row_counts": counts,
        "closed_won_count": len(won),
        "closed_won_revenue": round(sum(row["amount"] for row in won), 2),
        "pipeline_amount": round(sum(row["amount"] for row in world.opportunities), 2),
        "media_spend": round(sum(row["spend"] for row in world.spend), 2),
        "opex": round(sum(row["amount"] for row in world.costs), 2),
    }
    (raw_dir / "MANIFEST.json").write_text(json.dumps(manifest, indent=2) + "\n")
    (raw_dir / "SYNTHETIC.txt").write_text(SYNTHETIC_BANNER + "\n")
    return manifest


def write_empty_credits(path: Path = CREDITS_PATH) -> None:
    """Write a typed empty parquet so dbt's first pass can open the source.

    The hook always ``read_parquet``s this path. Scoring has not run yet on
    a fresh demo, and a missing file fails the build before journeys exist.
    Overwriting on every generate also drops a stale score from an older seed.
    """
    path.parent.mkdir(parents=True, exist_ok=True)
    empty = pd.DataFrame(
        {
            "model_name": pd.Series(dtype="string"),
            "scope_name": pd.Series(dtype="string"),
            "lookback_days": pd.Series(dtype="int64"),
            "outcome": pd.Series(dtype="string"),
            "channel": pd.Series(dtype="string"),
            "credit_share": pd.Series(dtype="float64"),
            "attributed_amount": pd.Series(dtype="float64"),
            "attributed_units": pd.Series(dtype="float64"),
            "baseline_conversion_rate": pd.Series(dtype="float64"),
            "removal_effect": pd.Series(dtype="float64"),
        }
    )
    empty = empty[OUTPUT_COLUMNS]
    empty.to_parquet(path, index=False)


def main() -> None:
    world = build_world(SEED)
    manifest = write_world(world, RAW_DIR)
    write_empty_credits()
    print(json.dumps(manifest, indent=2))


if __name__ == "__main__":
    main()
