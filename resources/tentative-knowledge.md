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
1. `confidence >= 0.9` (raised from 0.8 on 2026-08-27, v4.3.0 — rationale and the
   narrow-band consequence in `SKILL.md` § Promotion; not retroactive to promoted notes)
2. `observations.length >= 2`, from **>= 2 distinct sessions or dates**
3. the note is **not retired**: `promoted_to` is absent, null, empty, or whitespace-only (see Promotion Steps step 6)

**Scan scope is pinned to the non-recursive glob `memory/tentative/*.yaml`.** The `_trash/`
subdirectory is never scanned by any eligibility, offer, Retrospective, or expiry pass: it holds
discarded notes and some pre-v4.2.0 promotion archives (some carrying a `.promoted-<date>`
filename suffix or an in-file header naming the durable home). Those archives are left in place
— external provenance pointers reference the `_trash/` paths (a promoted skill's own
`SKILL.md` may cite the archived note it came from) — and the dedup cost is accepted and recorded
here: a recurrence of one of those archived patterns opens a fresh note at 0.4 instead of
updating the archive.

**Critical rule**: User explicit confirmation (+0.30) adjusts confidence only.
It does **NOT** add an entry to the `observations` list. This prevents a single-observation
note from being promoted via confirmation alone (the "fast-track loophole").

### Promotion Steps (during Retrospective Mode)

1. Scan `memory/tentative/*.yaml` (non-recursive; never `_trash/`) for eligible notes not
   suppressed by two declines (§ Promotion Declined Twice)
2. Display each candidate: name, trigger, action, confidence, observation count
3. Ask user: "This pattern has been observed N times (confidence C). Promote to full skill?"
   — a Retrospective presentation counts as a surfaced offer: append today's ISO date to the
   note's `promotion_offered` (§ Offer Cadence), so a skip here quiets the automatic path
   for the same 14 days
4. **If confirmed**: run Extraction Process Steps 3-6, pre-filling from the note:
   - `trigger` → Context / Trigger Conditions section
   - `action` → Solution section (starting point)
   - `observations` → Example section (pick most illustrative)
   - `tags` → description keywords
5. **If declined**: keep as tentative; append an entry to the `promotion_declined` list in the
   YAML file — entries are **objects carrying at least `date:`** (ISO 8601), commonly also the
   offer/response context (see § Promotion Declined Twice)
6. **After successful promotion: retire the note in place.** Set `promoted_to` (required — a
   free-form pointer to the durable home: skill name, memory-file path, or path#anchor; tested
   as a string with non-whitespace content after trimming), `promoted_on` (ISO date), and
   optionally `status: promoted`. Write `promoted_to` only after verifying the durable artifact
   actually landed, by reading it back from the destination `promoted_to` will name and
   checking that each approved change took effect there: additions and replacements present,
   removals gone (a file that exists or a pointer that resolves is not enough: a failed update
   to an existing skill can leave the old file in place, where both still pass; a retired
   note pointing at nothing, or at content that never landed, suppresses the pattern
   permanently); if a promotion half-completes, leave the note un-retired
   and report the partial state. Do
   **not** delete or move the file — pre-v4.2.0 practice deleted it or moved it to `_trash/`,
   which broke dedup-by-filename (a recurrence re-created the pattern at 0.4). A retired note
   is excluded from eligibility and offers, and exempt from expiry (§ Expiry Rules).

### Offer Cadence (Cooldown) — automatic Tier-3 offers

Applies to automatic promotion offers raised outside an explicit `/claudeception` Retrospective
(the Tier-3 moment defined under **Entry point** below). A note may be offered iff
ALL of the following hold:

1. it is eligible (bar + observations + un-retired, above), AND
2. `len(promotion_declined) < 2` counted over entries from distinct sessions (absent field = 0;
   § Promotion Declined Twice defines the count, including the legacy no-`session:` fallback), AND
3. it has never been offered, OR the latest date in `promotion_offered` is >= 14 days ago.
   Entries must parse as ISO `YYYY-MM-DD`; an unparseable entry is ignored and reported once; a
   future-dated entry is treated as today's date (a bounded 14-day cooldown, never an indefinite
   suppression).

At most **one** offer per session (context-tracked, best-effort across `/compact` — the
disk-persisted cooldown is the hard gate) — when several notes qualify, offer the
first in-scope or global note `scripts/tentative_scan.py` lists, then the highest confidence (it
lists another project's notes last and marks them; offer one only when the user asks for that
project, `SKILL.md` § Retrospective Mode). On each offer actually surfaced — automatic, or a Retrospective
presentation (step 3) — append today's ISO date to `promotion_offered` (a plain date list;
create the field if absent). The cooldown itself gates only automatic offers: an explicit
Retrospective still presents in-cooldown notes (the user asked) — but it bypasses **only** the
cooldown, never the two-decline suppression (§ Promotion Declined Twice). Response mapping:
**晋升 (promote)** → proceed directly to Promotion Steps step 4 for the note just offered (the
surfaced offer is already recorded — do not re-scan, re-ask, or append a second date); **跳过
(skip)** → snooze — nothing else is recorded, and the note is re-offered no sooner
than 14 days later; **拒绝 (decline)** → append a `promotion_declined` object entry. A reply that
explicitly declines (拒绝 / decline / "don't offer this again") is a decline; any other clear
refusal (不用 / no / 算了) is a skip. A context
that suppresses offers (an unattended run, a checkpoint hand-off) emits no offer and appends no
date — the next interactive session offers naturally. **No scheduled tasks**: the dates are
evaluated lazily at the per-session Tier-3 moment; nothing runs on a timer.

**Entry point — what "the per-session Tier-3 moment" is**: not an independent scan. The
evaluation runs when the note store is already open — a positive Tier-2 recording, an explicit
`/claudeception` invocation (which reads the store whatever the session's self-checks found), or a command that embeds the check (e.g. a session-summary command). A
session whose every Tier-1 self-check is negative, and that has neither an explicit `/claudeception` invocation nor a command that embeds the check, reads no YAML and surfaces no offer (Tier 1's
no-tool-call guarantee governs); the candidate waits for the next such moment. This is
deliberate — lazy evaluation at zero standing cost — and yes, a positive Tier-1 about one
pattern may surface an offer for a *different*, higher-confidence note: the store is open and
the cadence picks the best candidate. The eligibility scan is `scripts/tentative_scan.py`, which
extracts the fields (confidence, observation dates, retirement, cadence lists) and prints only the
notes that may be offered — never load every note body into context; a note's full body is read
only once selected. When the scanner cannot run, extract the same fields by hand: `confidence`,
`last_seen`, `promoted_to`, `scope`, the `date` and `session` of each entry under `observations`
and `promotion_declined`, and the `promotion_offered` dates. Use targeted greps over the YAML
files (for example `grep -H -E '^(confidence|last_seen|promoted_to|scope):'`) or, with no shell,
the file-read tool; a grep line is only a pointer, so read any field whose YAML shape it cannot
show (a flow list, a quoted key). Offer a note only when those fields establish that it
qualifies, and read the full body of the selected note only. The offer's wording, the gates a promotion keeps, and the fallbacks when the
skill cannot be invoked are in the next subsection.

### Tier-3 offer wording, gates and fallbacks

The tiers named here: Tier 1 is the self-check at the end of a task (did it produce anything reusable?), Tier 2 is recording a tentative note when it did, and Tier 3 is the promotion offer this section words.

> 「`<note>` 已达晋升条件（confidence <c>，<n> 次观察分布在 <m> 个不同 session 或日期）。要正式提炼为 skill / lesson 吗？晋升 / 跳过（14 天后自动再提）/ 拒绝（两次拒绝后不再自动提，仍可点名晋升）」
> / "`<note>` has cleared the promotion bar (confidence \<c\>, \<n\> observations across \<m\> distinct sessions or dates). Promote it to a full skill / lesson? Promote / skip (auto re-offer after 14 days) / decline (two declines end auto-offers; explicit promotion by name still works)."

Name the candidate in the line, and accept any clear refusal as a skip (跳过 / skip / 不用 / no / 算了), judged semantically rather than by keyword.

**Promotion keeps every downstream gate.** It re-enters the necessity gate (`SKILL.md` § Step 6), and whatever it finally writes keeps its own review gates. Promotion to a full skill is the self-contained default. Promotion to a lesson or memory file exists only where the host setup names that file's destination, any index that points to it, and the review it needs; where none is named, offer the skill form alone (drop "/ lesson" from the offer line) rather than inventing a destination.

An agent that cannot load this skill is never routed to this file, so the fallbacks in this paragraph are for the always-loaded text a host uses to trigger the skill (for example a rule file, or the reminder that `scripts/claudeception-activator.sh` prints) to copy or point to. If the skill cannot be invoked, say so with the reason. Tier 2 fallback: write the tentative YAML by hand from this skill's `resources/instinct-template.yaml` at confidence 0.4, or on a match add the observation entry and bump the existing note. Tier 3 fallback: surface the offer only (the candidate's name, a one-sentence summary, and a **Why:** line) and create nothing before an explicit 晋升. On consent, deliver the accepted form under its own gates: a skill promotion hands over or writes the drafted skill; a lesson or memory promotion, where the host setup defines one (above), writes that file and any index pointer to it under the review the host names. If even reading the note store fails, say so and present what is known from context; never mutate state merely to formulate an offer. Never silently skip: an extraction that did not happen leaves no trace, which is the whole problem this layer exists to prevent.

### Promotion Declined Twice

If the same note's `promotion_declined` list contains >= 2 entries from distinct sessions,
stop suggesting it automatically — during Retrospective Mode scans **and** automatic Tier-3
offers alike. Entries are objects carrying at least `date:` (ISO 8601); new entries SHOULD also
carry `session:` (a stable session identifier) when determinable. **Distinct-session counting**:
entries with `session:` count by unique session values; legacy entries without it count by
unique dates (same-date entries lacking session evidence count as one — conservative in the
keep-offering direction). The note remains in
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
| 180 days since `last_seen` | Move to `memory/tentative/_trash/` with an `.expired-<date>` filename suffix — reversible, never a hard delete (File Safety: no permanent deletion without user approval) | Definitely stale; reduce clutter |
| `confidence < 0.3` AND 60 days since `last_seen` | Early move to `_trash/` (same reversible form) | Low confidence + idle = noise |
| Note is retired (`promoted_to` carrying non-whitespace content) | **Exempt from all expiry rules** | The note is provenance; the knowledge's home is the promoted artifact |

"Days since last_seen" is calculated from `last_seen` field in the YAML, not from file modification time.

**Executor**: the `_trash/` move is not one of this skill's declared tools (`allowed-tools` has no
Bash or move/rename primitive) — it is performed by the user, or by the session via Bash under its
own gates. When no move capability is available, **report the expired note for manual disposition**
instead of Writing a copy into `_trash/`: a copy leaves the original inside the pinned scan glob,
so the next expiry pass would re-detect it and write another.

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
- **Unreadable state**: a note whose YAML cannot be read or parsed is excluded from eligibility,
  offers, and expiry, and is never mutated; report the blocked file once. Fail closed — never
  reconstruct a note's state from memory.
- **Concurrent sessions**: note writes follow the standing concurrent-session discipline
  (fresh-read immediately before writing; verify the written state after). Racing sessions may
  produce duplicate same-day offers — a bounded, accepted degradation, self-correcting at the
  next read; no locking protocol is introduced.

## Deferred: Cross-Project Aggregation (originally planned for v4.1.0; unscheduled)

**Not implemented.** Proposed feature: when the same pattern is observed across 2+ distinct
project contexts (detected via `scope:` / per-observation session-context metadata within the
single canonical dir) with average confidence >= 0.8, suggest global promotion to a
user-level skill (installed in `~/.claude/skills/`). Design details deferred (no target version).
(NB: v4.2.0 raised the base promotion bar to 0.8 and v4.3.0 raised it again to 0.9, so this
aggregate criterion now sits **below** the base bar rather than above it — a note clearing this
0.8 average would still fail the base eligibility it was meant to supplement. The 0.8 here is
left as written because this feature is an unimplemented proposal and not a live gate; the
re-derivation it already owed is now owed against 0.9, and must happen before any implementation.)

> **v4.x note**: with single skill-relative storage (see SKILL.md § Canonical location),
> cross-project recurrence now accumulates as multiple observations *within one note* (each tagged
> by session/context) rather than as separate per-project files — subsuming most of the original
> aggregation need. The detection mechanism here will be revised if this feature is ever implemented.
