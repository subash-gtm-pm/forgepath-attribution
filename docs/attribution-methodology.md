# Attribution methodology

This is the math the warehouse and the tests implement. It is also a guide to
when the number is safe to put in front of a CMO, and when it is only a
sensitivity.

Lumenforge's dollars are simulated. The formulas are the ones you would run
on a real extract of the same shape.

## The two questions

**Sourced.** Which touches happened before the opportunity was created, and
how do we split the opportunity's amount across them? Use this for "what
creates pipeline" and for CAC.

**Influenced.** Which touches happened from the start of the lookback through
close (or through the as-of date if the deal is open)? Use this for "what
shows up while the deal is being worked." An SDR meeting booked after create
is influenced and not sourced. A webinar during evaluation is the same.

Created pipeline is the opportunity amount at every stage, including lost and
open. Revenue is the amount only when the stage is `closed_won`. A model can
be right about pipeline and misleading about revenue. Both are reported.

## Position and decay

These are computed per opportunity, per scope, per lookback. Weights refer to
the touches that survived that filter, in time order. If the filter leaves
one touch, every rule gives it 100%.

Let the touches be `t1 ... tn` after sorting by time, then touch id.

### First touch

`w1 = 1`, everyone else `0`.

Trust it when the question is "what started the account." Do not trust it for
budgeting a late retargeting campaign. On this dataset, sourced first-touch
gives paid social 37.5% of closed-won revenue at 180 days because LinkedIn is
often the earliest resolved touch.

### Last touch

`wn = 1`, everyone else `0`.

Trust it when the last event is a real conversion action you are willing to
pay for. Do not trust it when the last event is a form with no referrer. On
this dataset, sourced last-touch gives direct $5,143,500 of $6,092,300
(84.4%) because the demo request is a direct session. Paid search's sourced
last-touch revenue is $0. The $440,000 search invoice is still real.

### Linear

`wi = 1/n`.

Trust it as a baseline that refuses to pick a hero touch. It over-credits
channels that merely show up often. It is the right comparison when someone
claims a position rule is "obvious."

### U-shaped

Also called position-based.

- One touch: 100%.
- Two touches: 50% / 50%.
- Otherwise: 40% first, 40% last, 20% shared equally by the middle.

The 40/20/40 split is the default in `dbt_project.yml` (`u_shape_end`,
`u_shape_middle`). Change the vars and the fixture seed if you change the policy.

Trust it when you believe the start and the conversion matter more than the
nurture, and you do not have a third milestone you trust.

### W-shaped

Three milestones, 30% each:

- the first touch
- the lead touch: the earliest engagement, where engagement is a content
  download, webinar attendance, email reply, demo request, or meeting
- the last touch

If two milestones are the same touch, that touch keeps both 30% shares. The
remaining 10% is split across touches that are not milestones. If every touch
is a milestone, the 10% is folded back in proportion to the milestone weights,
which is what makes a single touch equal 100% (the three 30% shares are
renormalised).

Worked example, four touches, lead on the second:

| Touch | Type | Credit |
| --- | --- | --- |
| first | ad click | 0.30 |
| second | email reply | 0.30 |
| third | content download | 0.10 |
| last | meeting | 0.30 |

Trust W when the CRM has a real lead or engagement event that is not the same
row as "opportunity created." If your only engagement is the demo, W collapses
toward U.

### Time decay

For each touch, raw weight is

```text
2 ^ (-days_before_anchor / half_life)
```

Days are whole calendar days. A touch on the anchor day has raw weight 1.
A touch one half-life earlier has raw weight 1/2. Weights are then divided by
their sum.

Half-lives shipped: 7, 14, and 30 days. The comparison mart uses 14.

Worked example: two touches, 10 days and 0 days, half-life 10.

```text
raw = 2^(-1), 2^0 = 0.5, 1
shares = 1/3, 2/3
```

Trust a short half-life only if the sales cycle is short. Lumenforge's won
cycles run about 35 to 130 days. A 14-day half-life collapses toward
last-touch, which you can see by comparing the two on the heatmap. A 30-day
half-life still prefers the end of the journey, but it leaves more credit on
the middle. If time decay and last-touch rank channels the same way, you have
not learned anything new. You have restated recency.

### Residue

After the raw weights are normalised, the leftover `1 - sum(weights)` from
floating point is added to the largest weight. Ties break toward the earliest
touch id in SQL and the earliest position in Python. The fixture test allows
a difference of `1e-6`. Credits are not allowed below 0 or above 1.

## When there is no touch

An opportunity with nothing inside the window gets one synthetic touch,
channel `unattributed`, credit 1. On seed 42 that is $112,300 of closed-won
revenue at a 180-day sourced window: three deals the simulator created with
no digital events. At a 90-day influenced window the unattributed bucket is
larger ($229,700) because one long-cycle win has no touch inside 90 days of
close.

Dropping those deals would make every channel's ROAS look better and would
break reconciliation. They stay visible.

## Data-driven models

Rule-based weights do not look at whether a channel's journeys convert.
Markov and Shapley do. They are fit on **accounts**, not on raw clicks.

Anonymous clicks are excluded from the chain on purpose. A chain trained on
14,000 non-converting ad cookies and 30 converting accounts will say "delete
ads" for a mechanical reason: most ad paths die. The unresolved spend is
already in the cost used for ROAS. Putting it in the chain as well double
counts the waste and drowns the accounts you can actually stitch.

Non-converting CRM accounts stay in the chain. Outbound that never replies,
webinar attendees who never become an opportunity, and ad clicks that did
stitch but did not convert are all in the denominator.

### Population

For each account, scope, and lookback, the path is the sessionized channel
sequence inside the window. Consecutive repeats collapse: two paid-search
days in a row are one visit. A return after another channel is kept
(`paid_search > content > paid_search`).

Two outcomes:

- **Revenue.** An account is converted when its closed-won revenue is greater
  than zero. The dollar pool is closed-won revenue.
- **Pipeline.** An account is converted when its created pipeline is greater
  than zero. The dollar pool is created pipeline.

The scope changes the path. The outcome changes who counts as converted. A
channel that opens many opportunities that do not close can look strong on
pipeline and weak on revenue.

Accounts with dollars and an empty path do not get their dollars smeared
across everyone else. Those dollars are the `unattributed` channel. Every
other account's dollars are split across the channels on its path. Channel
dollars plus unattributed equal the company total. That is the efficiency
property the reconciliation test enforces.

Fractional won deals and opportunity counts are split with the same shares and
locked so they sum to the CRM counts.

### Markov removal

States are `start`, each channel that appears, `conversion`, and `null`.
`conversion` and `null` are absorbing.

Transitions are counted from the paths. A converting path is
`start → c1 → c2 → … → conversion`. A non-converting path ends at `null`.

Removal of channel C is **redirect-to-null**: every transition that would
have entered C is sent to `null` instead, and C's own exits are deleted.
Journeys that needed C die. They are not reassigned to whatever other channel
happened to be common. That choice is monotone. A removal effect is not
negative, aside from floating-point dust.

Let `P` be the probability of absorption in `conversion` starting from
`start`, from the fundamental matrix of the absorbing chain. The removal
effect of C is

```text
(P_full - P_without_C) / P_full
```

Shares are those effects divided by their sum. If every effect is zero, the
channels that appear split the attributed pool evenly.

Worked example the unit test locks:

- 30 paths `paid_search → conversion`
- 20 paths `paid_social → conversion`
- 10,000 paths `paid_search → null`

Baseline `P = 50/10050`. Removing paid search drops the converting paths by
30. Removing paid social drops them by 20. Relative effects are 0.6 and 0.4.
The 10,000 dead paths cancel out of the ratio. They do not cancel out of
ROAS, because their cost is still on the invoice.

A chain `content → sdr → conversion` and nothing else makes both channels
essential. Each has removal effect 1, and the shares are 0.5 and 0.5.

A channel that appears only on paths that end in `null` has removal effect 0.

**When to trust it.** When you want a structural answer: "if this channel
disappeared and nothing replaced it, which conversions die?" That is not the
same question as "if we moved the budget to another channel, what would we
gain?" Redirect-to-null refuses to invent a replacement. The renormalise
variant (send the lost transitions to the channels that remain) can raise
conversion when you delete a low-intent channel, and it can produce negative
credit. It is not what we ship. It is a different question, and it is on the
roadmap only as a labeled alternative.

**When not to trust it.** The share is global. Every converting account is
allocated with the same channel mix. Markov will not tell you that healthcare
deals start on LinkedIn and logistics deals start on outbound. It also does
not vary average selling price by channel: won-deal counts are split with the
same shares as revenue. Use Shapley when deal mix matters. Do not read a
Markov CAC gap as a causal increment.

### Shapley

For the set of distinct channels on an account, the characteristic function is
the empirical conversion rate of accounts whose channel set contains that
coalition:

```text
v(S) = converted accounts with channels ⊇ S
       / accounts with channels ⊇ S
```

`v(empty)` is the base rate. The Shapley value of a channel is its average
marginal gain in `v` across every permutation of the account's channels.

Negative marginals are clipped to zero. The account is then renormalised so
its dollars sum to the account. If every marginal clips to zero, the account
falls back to an even split. A one-channel account gets 100%.

Accounts that share a channel set share a Shapley vector, so it is computed
once per distinct set. The rate function still sees every account, converting
or not.

This is not the unanimity game. If `v(S)` were 1 exactly when the coalition
contained every channel on a converted journey, Shapley would collapse to an
even split and we would have rebuilt linear. Using the empirical rate is what
lets a weak channel earn less than a strong one on a mixed journey. The unit
test constructs that case: channel A converts often alone, channel B rarely,
and A takes more than half of the `{A, B}` journeys.

**When to trust it.** As a deal-level, order-blind split that still reconciles,
and as a check on Markov. If Shapley and Markov rank a discretionary channel
the same way, you are less likely to be staring at an artifact of one formula.

**When not to trust it.** The rate `v(S)` is thin when few accounts contain S.
A coalition that appears twice can swing a marginal. We do not run Shapley at
campaign grain for that reason. Clipping negatives throws away the "this
channel is associated with worse conversion" signal and then renormalises.
Read a near-zero Shapley share as "no positive incremental association in this
sample," not as "proven waste." The waste argument still has to include the
invoice, which Shapley does not see. ROAS is where the invoice enters.

## Unit economics

```text
ROAS = attributed revenue / (media + program cost)
CAC = cost / attributed won deals
cost per opportunity = cost / attributed created opportunities
payback months = CAC / (attributed ACV * gross margin / 12)
```

Blended ROAS uses total closed-won revenue over total cost, not the average of
channel ROAS. On seed 42 that is `6,092,300 / 1,880,000 = 3.24`.

Cost does not shrink when you shorten the lookback. Credit does. A 90-day
CAC can look worse because early touches fell out of the window and the
invoice did not.

Organic and direct have no cost. Their ROAS is undefined. Do not impute a
zero and then celebrate an infinite return.

SDR cost is people cost. It is in CAC. It is not in the what-if, because a
CMO does not reallocate headcount with the same slider as a LinkedIn budget.

## The what-if

For each discretionary channel with spend `S` and attributed revenue `R`:

```text
k = R / S^alpha
R' = k * (S')^alpha
```

Alpha defaults to 0.65. Sliders are preferences. After they are applied, the
channels are rescaled so discretionary spend still sums to today's total.
Channels with zero spend stay at zero: the curve is not identified there.

At alpha 1 and unequal ROAS, moving money toward the higher-ROAS channel
raises total revenue by the linear gap. At alpha below 1 the gain is smaller.
The unit test locks both facts, and it locks that all-ones multipliers
reproduce today.

This is a scenario anchored at the current operating point. It is not an
experiment and not a causal model. It will happily recommend pouring money
into outbound if you ask last-touch sourced revenue, because last-touch thinks
outbound and direct are the only channels that create revenue. Change the
model before you change the budget. The screen says so.

## What we refuse to claim

- That any of these shares are the incremental effect of spending one more
  dollar, except as a labeled scenario.
- That unresolved clicks would have converted if we had stitched them.
- That archetype labels exist in a real CRM. They exist so a reader can see
  which script produced which split.
- That seed 42 is a forecast. It is one simulated year, frozen so the README
  and the tests describe the same world.
