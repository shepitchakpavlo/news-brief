# Feedback rules — $NEWS_DIGEST_HOME/feedback.md

Add rules by hand ("+ topic" — more, "- topic" — do not publish, "~ topic" — only into spare slots).
This file overrides `interests.md`. Lines outside the format are ignored.

Format: one line = one rule, the first character is the rule sign.
`+` boosts a topic (may evict a weaker 🟡), `-` drops a topic (beats even an active interest
from `interests.md`), `~` softens priority (published only if slots are left).

## Rules
+ tax
+ AI releases
- entertainment
- crypto
~ space
~ climate

## Examples of phrasing
+ [AI releases]          # a short topic in brackets = the same as without brackets
- [crypto]
~ [religion]

## About numbers
Numbers do NOT work here: `cap` (how many items), `freshness_hours` and the ceilings live in `config.yaml`.
A line like "MAXIMUM 15 news items in the digest" is ignored — `cap` in the config wins.

## Log (optional, the agent does not read it)
- YYYY-MM-DD: what I changed and why (an example line; this block affects nothing).
