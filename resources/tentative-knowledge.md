# Tentative Knowledge — Detailed Rules

Reference document for the claudeception v4.x Tentative Knowledge Layer.
SKILL.md contains summaries; this file has the complete rules and edge cases.

> **Storage location**: All `memory/tentative/` paths in this document resolve to the single
> canonical skill-relative directory `~/.claude/skills/claudeception/memory/tentative/` — see
> SKILL.md § Tentative Knowledge Management → Canonical location. (v4.x: unified from the former
> project-relative storage to eliminate cwd-dependent scan gaps.)

## Confidence Arithmetic

### Initial Assignment

- **Single observation, unverified**: 0.4
- **Single observation + user verbal confirmation in same session**: 0.4 + 0.30 = 0.70
  (but promotion still blocked — see Promotion Protocol below)

### Adjustment Events

| Event | Delta | Example |
|-------|-------|---------|
| Re-observed in same context | +0.15 | Same project, same problem domain, same tool |
| Observed in different context | +0.20 | Different project OR different problem domain |
| User explicit confirmation | +0.30 | User says "yes that's a real pattern" / "确认" |
| Counter-example observed | −0.20 | Pattern fails or contradicts in a new scenario |

### Clamping

After every adjustment: `confidence = clamp(confidence + delta, 0.1, 0.95)`

**Simultaneous events in one session**: Apply deltas sequentially in observation order,
clamping after each. Example: observe in new context (+0.20) then user confirms (+0.30):
0.4 → 0.60 → 0.90. When all deltas are positive (or all negative), order does not affect
the final result. However, if a counter-example (−0.20) is mixed with positive deltas in
the same session, order CAN matter due to floor-clamping — apply counter-example deltas
last to avoid premature floor-clamping that inflates the result.

### Context Differentiation

- **Same context**: same project (by working directory) + same problem domain + same tool
- **Different context**: different project OR different problem domain
- Ambiguous cases: use LLM judgment; when uncertain, treat as same context (+0.15, conservative)

## Promotion Protocol

### Eligibility

All three conditions must be met:
1. `confidence >= 0.8`
2. `observations.length >= 2`, from **>= 2 distinct sessions or dates**
3. the note is **not retired**: `promoted_to` is empty or absent (see Promotion Steps step 6)

**Scan scope is pinned to the non-recursive glob `memory/tentative/*.yaml`.** The `_trash/`
subdirectory is never scanned by any eligibility, offer, Retrospective, or expiry pass: it holds
discarded notes and some pre-v4.2.0 promotion archives (some carrying a `.promoted-<date>`
filename suffix or an in-file header naming the durable home). Those archives are left in place
— external provenance pointers reference the `_trash/` paths (e.g.
`skills/subagent-claim-verification/SKILL.md`) — and the dedup cost is accepted and recorded
here: a recurrence of one of those archived patterns opens a fresh note at 0.4 instead of
updating the archive.

**Critical rule**: User explicit confirmation (+0.30) adjusts confidence only.
It does **NOT** add an entry to the `observations` list. This prevents a single-observation
note from being promoted via confirmation alone (the "fast-track loophole").

### Promotion Steps (during Retrospective Mode)

1. Scan `memory/tentative/*.yaml` (non-recursive; never `_trash/`) for eligible notes
2. Display each candidate: name, trigger, action, confidence, observation count
3. Ask user: "This pattern has been observed N times (confidence C). Promote to full skill?"
4. **If confirmed**: run Extraction Process Steps 3-6, pre-filling from the note:
   - `trigger` → Context / Trigger Conditions section
   - `action` → Solution section (starting point)
   - `observations` → Example section (pick most illustrative)
   - `tags` → description keywords
5. **If declined**: keep as tentative; append an entry to the `promotion_declined` list in the
   YAML file — entries are **objects carrying at least `date:`** (ISO 8601), commonly also the
   offer/response context (see § Promotion Declined Twice)
6. **After successful promotion: retire the note in place.** Set `promoted_to` (required — a
   free-form pointer to the durable home: skill name, memory-file path, or path#anchor; only
   non-emptiness is tested), `promoted_on` (ISO date), and optionally `status: promoted`. Do
   **not** delete or move the file — pre-v4.2.0 practice deleted it or moved it to `_trash/`,
   which broke dedup-by-filename (a recurrence re-created the pattern at 0.4). A retired note
   is excluded from eligibility and offers, and exempt from expiry (§ Expiry Rules).

### Offer Cadence (Cooldown) — automatic Tier-3 offers

Applies to automatic promotion offers raised outside an explicit `/claudeception` Retrospective
(the Tier-3 moment defined in `rules/claudeception-activation.md`). A note may be offered iff
ALL of the following hold:

1. it is eligible (bar + observations + un-retired, above), AND
2. `len(promotion_declined) < 2` counted over entries from distinct sessions (absent field = 0), AND
3. it has never been offered, OR the latest date in `promotion_offered` is >= 14 days ago.

At most **one** offer per session — when several notes qualify, offer the highest-confidence
one. On each offer actually surfaced, append today's ISO date to `promotion_offered` (a plain
date list; create the field if absent). Response mapping: **晋升 (promote)** → run the Promotion
Steps; **跳过 (skip)** → snooze — nothing else is recorded, and the note is re-offered no sooner
than 14 days later; **拒绝 (decline)** → append a `promotion_declined` object entry. A context
that suppresses offers (`/auto-run`, `/checkpoint`) emits no offer and therefore appends no
date — the next interactive session offers naturally. **No scheduled tasks**: the dates are
evaluated lazily at the per-session Tier-3 moment; nothing runs on a timer.

### Promotion Declined Twice

If the same note's `promotion_declined` list contains >= 2 entries from distinct sessions,
stop suggesting it automatically — during Retrospective Mode scans **and** automatic Tier-3
offers alike. Entries are objects carrying at least `date:` (ISO 8601). The note remains in
`memory/tentative/` and can still be manually promoted if the user explicitly requests it
(e.g., "promote [note-name] to skill"), which bypasses the auto-skip filter.

### Stale-but-Promotable Precedence

If a note simultaneously meets promotion thresholds AND 90-day stale criteria,
**promotion takes precedence**. Rationale: the note has enough evidence to be useful;
staleness just means the pattern hasn't recurred recently, not that it's invalid.
Retired notes sit outside both sides of this rule — they are exempt from expiry entirely
(§ Expiry Rules), so no precedence question arises for them.

## Expiry Rules

| Condition | Action | Rationale |
|-----------|--------|-----------|
| 90 days since `last_seen`, no new observation | Mark stale; prompt user for cleanup | Knowledge may be outdated |
| 180 days since `last_seen` | Auto-delete the YAML file | Definitely stale; reduce clutter |
| `confidence < 0.3` AND 60 days since `last_seen` | Early delete | Low confidence + idle = noise |
| Note is retired (`promoted_to` non-empty) | **Exempt from all expiry rules** | The note is provenance; the knowledge's home is the promoted artifact |

"Days since last_seen" is calculated from `last_seen` field in the YAML, not from file modification time.

## Deduplication Strategy

Tentative notes use `{name}.yaml` as filename (e.g., `memory/tentative/git-rebase-conflict-resolution.yaml`).

**Matching priority when creating a new note**:
1. **Filename exact match**: if `memory/tentative/{name}.yaml` already exists, update it.
   This includes **retired** notes: append the observation to the retired note and emit a
   one-line notice that the promoted artifact (`promoted_to`) may need updating — never a
   promotion offer
2. **Trigger semantic similarity**: read existing YAML files, compare trigger descriptions
   using LLM judgment (not a programmatic similarity metric). If a semantically similar
   note exists, update that note instead of creating a duplicate
3. **No match**: create new file

## Edge Cases

- **Note contradicts existing skill**: Add counter-example to the note; do NOT modify the skill.
  Flag for review during next Retrospective Mode.
- **Two notes should merge**: During Retrospective, if two notes have overlapping triggers,
  merge into one: combine observations lists, average confidences, keep the more descriptive trigger.
- **Namespace collision**: If two different patterns naturally produce the same kebab-case name,
  append a numeric suffix (e.g., `pattern-name-2.yaml`).

## v4.1.0 Placeholder: Cross-Project Aggregation

**Not yet implemented.** Planned feature: when the same pattern is observed across 2+ distinct
project contexts (detected via `scope:` / per-observation session-context metadata within the
single canonical dir) with average confidence >= 0.8, suggest global promotion to a
user-level skill (installed in `~/.claude/skills/`). Design details pending v4.1.0 development.
(NB: v4.2.0 raised the base promotion bar to 0.8, so this aggregate criterion no longer exceeds
the base bar — re-derive the aggregation threshold when implementing.)

> **v4.x note**: with single skill-relative storage (see SKILL.md § Canonical location),
> cross-project recurrence now accumulates as multiple observations *within one note* (each tagged
> by session/context) rather than as separate per-project files — subsuming most of the original
> aggregation need. The detection mechanism here will be revised when v4.1.0 is implemented.
