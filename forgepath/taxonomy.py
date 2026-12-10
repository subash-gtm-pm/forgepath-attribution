"""Channel and model names shared by the simulator, the tests, and the dashboard."""

from __future__ import annotations

# W-shape's middle milestone. Ad clicks and plain page views are not
# engagement: they did not ask for anything. A reply, a download, a webinar,
# a demo, or a held meeting did.
ENGAGEMENT_TOUCH_TYPES = frozenset(
    {
        "content_download",
        "webinar_attend",
        "email_reply",
        "demo_request",
        "meeting",
    }
)

FREEMAIL_DOMAINS = frozenset({"gmail.com", "outlook.com", "yahoo.com", "hotmail.com"})

CHANNELS = (
    "paid_search",
    "paid_social",
    "organic_search",
    "content",
    "webinar",
    "outbound_email",
    "sdr",
    "direct",
    "partner",
    "unattributed",
)

RULE_MODELS = (
    "first_touch",
    "last_touch",
    "linear",
    "u_shaped",
    "w_shaped",
    "time_decay",
)

DATA_DRIVEN_MODELS = ("markov", "shapley")

ALL_MODELS = RULE_MODELS + DATA_DRIVEN_MODELS

MODEL_LABELS = {
    "first_touch": "First touch",
    "last_touch": "Last touch",
    "linear": "Linear",
    "u_shaped": "U-shaped",
    "w_shaped": "W-shaped",
    "time_decay": "Time decay",
    "markov": "Markov removal",
    "shapley": "Shapley",
}

SCOPE_LABELS = {
    "sourced": "Sourced (pre-opportunity)",
    "influenced": "Influenced (through close)",
}

# Channels a CMO can realistically move money between inside a quarter.
# SDR headcount is sticky and is left out of the what-if.
DISCRETIONARY_CHANNELS = (
    "paid_search",
    "paid_social",
    "webinar",
    "outbound_email",
    "content",
    "partner",
)

U_SHAPE_END = 0.40
U_SHAPE_MIDDLE = 0.20
W_SHAPE_KEY = 0.30
W_SHAPE_MIDDLE = 0.10
