# Decisions

These are the choices a later reader will want to undo. Each one is here
because undoing it changes the numbers without the tests complaining in the
way you expect. The README section "Design decisions and tradeoffs" is the
short form. Nothing in this file is a metric. The measured values live in
the README and are reproduced by `python -m forgepath.report`.

## One reconciled total, eight splits

A CMO shown a single model will treat it as the answer. The product is the
disagreement: last-touch versus first-touch versus a model that looks at
whether the path converted. Every split still has to sum to booked revenue,
or finance throws the workbook out. The unattributed channel exists so a deal
with no in-window touch is not silently deleted.

## Opportunity grain for rules, account grain for Markov and Shapley

Position rules are per opportunity because a revenue tie-out is naturally
"this deal's amount equals the sum of its credits." The statistical models
are per account because the buying committee is one sequence of channels.
Counting the same meeting once per opportunity would teach the chain that
SDR meetings are more common than they are.

## Markov deletes the channel instead of reassigning its traffic

Redirect-to-null answers "what conversions die if this channel is gone and
nothing replaces it." Renormalising the remaining transitions answers "what
if we only kept our best traffic," and it can raise conversion when a
low-intent channel is removed. That second question produces negative credit.
We did not ship it. The unit test with 10,000 dead paid-search paths locks
the first definition: those dead paths cancel out of the *share* and stay in
the *cost*.

Markov's share is one mix for the whole company. It cannot say that one
industry starts on LinkedIn. Shapley can, because it splits each account's
own dollars. Shapley still clips negative marginals, because a channel that
"owes" revenue cannot be reconciled to a non-negative credit.

## Anonymous clicks are not training rows

Most of the media invoice never resolves to an account. Putting those clicks
in the Markov chain as one-step failures would dominate the transition matrix
and the model would tell the CMO to stop advertising. The cost tables already
carry that waste into ROAS. The chain is fit on CRM accounts, including the
ones that never became an opportunity.

## Ad clicks have no cookie

A real ads export does not know the website's first-party cookie. The session
does, and a later form fill links the click id to an email. If the generator
stamped `account_id` on the click, the identity models would be untested and
the unresolved-cost story would disappear.

## Sessionization and the engagement list

Five content page views on one day should not get five times the credit of
the meeting that followed. One touch per account, channel, campaign, and day
is the rule. W-shape's middle 30% looks for a real ask (reply, download,
webinar, demo, meeting), not an ad click. Without that list, the first click
would also be the "lead" and W would collapse into U.

## Time decay is reported at one half-life

The mart that the dashboard sums, `fct_model_comparison`, keeps the 14-day
half-life only. The full table still has 7 and 30, each reconciled on its
own. A 14-day half-life on a multi-month sales cycle is close to last-touch.
That is a finding, not a bug. Summing the three half-lives would report
three times the revenue.

## The what-if does not create a new channel

Sliders rescale channels that already have spend, then hold the discretionary
total constant. A channel with zero spend stays at zero because the curve
`revenue = k * spend ^ alpha` is not identified there. SDR headcount is not
on the slider. People cost is in CAC and is not a campaign you turn up 50%
on a Thursday.

## Synthetic guard

`assert_accounts_are_synthetic` fails the build if any account is not flagged
synthetic. That is a portfolio tripwire, not a production check. The runbook
says to remove it before a real extract. The reconciliation tests stay.
