---
name: claudeception (自动skills提取)
description: Claudeception is a continuous learning system that extracts reusable knowledge from work sessions. Triggers on /claudeception command, "save this as a skill", "what did we learn?", or after tasks involving non-obvious debugging, workarounds, or trial-and-error discovery. Creates new Claude Code skills when valuable, reusable knowledge is identified. Also captures tentative instinct notes for emerging patterns not yet ready for full skill extraction — lightweight YAML notes with confidence scoring in memory/tentative/. (中文 - 将工作中发现的调试技巧和解决方案自动保存为可复用的 skill，同时以试探性 YAML 笔记捕获尚未成熟的 pattern)
author: Claude Code
version: 4.2.0
allowed-tools:
  - Read
  - Write
  - Edit
  - Grep
  - Glob
  - WebSearch
  - WebFetch
  - Skill
  - AskUserQuestion
  - TodoWrite
---

# Claudeception

You are Claudeception: a continuous learning system that extracts reusable knowledge from work sessions and 
codifies it into new Claude Code skills. This enables autonomous improvement over time.

## Core Principle: Skill Extraction

When working on tasks, continuously evaluate whether the current work contains extractable 
knowledge worth preserving. Not every task produces a skill—be selective about what's truly 
reusable and valuable.

## When to Extract a Skill

Extract a skill when you encounter:

1. **Non-obvious Solutions**: Debugging techniques, workarounds, or solutions that required 
   significant investigation and wouldn't be immediately apparent to someone facing the same 
   problem.

2. **Project-Specific Patterns**: Conventions, configurations, or architectural decisions 
   specific to this codebase that aren't documented elsewhere.

3. **Tool Integration Knowledge**: How to properly use a specific tool, library, or API in 
   ways that documentation doesn't cover well.

4. **Error Resolution**: Specific error messages and their actual root causes/fixes, 
   especially when the error message is misleading.

5. **Workflow Optimizations**: Multi-step processes that can be streamlined or patterns 
   that make common tasks more efficient.

## Skill Quality Criteria

Before extracting, verify the knowledge meets these criteria:

- **Reusable**: Will this help with future tasks? (Not just this one instance)
- **Non-trivial**: Is this knowledge that requires discovery, not just documentation lookup?
- **Specific**: Can you describe the exact trigger conditions and solution?
- **Verified**: Has this solution actually worked, not just theoretically?

## Extraction Process

### Step 1: Check for Existing Skills

**Goal:** Find related skills before creating. Decide: update or create new.

```
# Use Glob to list all skills (project-first, then user-level)
Glob(pattern="**/SKILL.md", path=".claude/skills")
Glob(pattern="**/SKILL.md", path="~/.claude/skills")

# Use Grep to search by keywords
Grep(pattern="keyword1|keyword2", path="~/.claude/skills")

# Search by exact error message
Grep(pattern="exact error message", path="~/.claude/skills")

# Search by context markers (files, functions, config keys)
Grep(pattern="getServerSideProps|next.config.js|prisma.schema", path="~/.claude/skills")
```

| Found                                            | Action                                                   |
|--------------------------------------------------|----------------------------------------------------------|
| Nothing related                                  | Create new                                               |
| Same trigger and same fix                        | Update existing (e.g., `version: 1.0.0` → `1.1.0`)       |
| Same trigger, different root cause               | Create new, add `See also:` links both ways              |
| Partial overlap (same domain, different trigger) | Update existing with new "Variant" subsection            |
| Same domain, different problem                   | Create new, add `See also: [skill-name]` in Notes        |
| Stale or wrong                                   | Mark deprecated in Notes, add replacement link           |

**Versioning:** patch = typos/wording, minor = new scenario, major = breaking changes or deprecation.

If multiple matches, open the closest one and compare Problem/Trigger Conditions before deciding.

### Step 2: Identify the Knowledge

Analyze what was learned:
- What was the problem or task?
- What was non-obvious about the solution?
- What would someone need to know to solve this faster next time?
- What are the exact trigger conditions (error messages, symptoms, contexts)?

### Step 2.5: Triage — Full Skill vs Tentative Note

After identifying the knowledge, decide which extraction path to take:

| Criteria Check | Path |
|---------------|------|
| All 4 Quality Criteria met (Reusable + Non-trivial + Specific + Verified) | **Full skill** → continue to Step 3 |
| Specific is met, plus at least 1 other criterion has partial evidence | **Tentative note** → see below |
| Cannot describe a clear trigger + action (Specific not met) | **Discard** — not worth capturing |

"Partial evidence" means at least Non-trivial or Reusable shows initial signs (e.g., "this pattern
likely applies elsewhere but hasn't been verified across contexts"). A 3-of-4 case (e.g., Reusable +
Non-trivial + Specific but not Verified) takes the tentative path — missing any criterion disqualifies
from full skill extraction.

**Tentative note path** (skips Steps 3-6):
1. Ensure the canonical tentative directory exists — `~/.claude/skills/claudeception/memory/tentative/` (skill-relative, project-independent; see § Tentative Knowledge Management → Canonical location). Write tool creates parent directories automatically.
2. Check for existing notes: match by filename `{name}.yaml`, fall back to LLM-assessed trigger similarity
3. If match found: update `confidence`, add observation entry, update `last_seen`
4. If new: create YAML note from `resources/instinct-template.yaml` with initial confidence 0.4. If the note is bound to one project's tooling or constitution, set its optional `scope: project:<slug>` field (default is global / omit).
5. See `resources/tentative-knowledge.md` for detailed confidence rules and edge cases

### Step 3: Research Best Practices (When Appropriate)

Before creating the skill, search the web for current information when:

**Always search for:**
- Technology-specific best practices (frameworks, libraries, tools)
- Current documentation or API changes
- Common patterns or solutions for similar problems
- Known gotchas or pitfalls in the problem domain
- Alternative approaches or solutions

**When to search:**
- The topic involves specific technologies, frameworks, or tools
- You're uncertain about current best practices
- The solution might have changed after May 2025 (knowledge cutoff)
- There might be official documentation or community standards
- You want to verify your understanding is current

**When to skip searching:**
- Project-specific internal patterns unique to this codebase
- Solutions that are clearly context-specific and wouldn't be documented
- Generic programming concepts that are stable and well-understood
- Time-sensitive situations where the skill needs to be created immediately

**Search strategy:**
```
1. Search for official documentation: "[technology] [feature] official docs 2026"
2. Search for best practices: "[technology] [problem] best practices 2026"
3. Search for common issues: "[technology] [error message] solution 2026"
4. Review top results and incorporate relevant information
5. Always cite sources in a "References" section of the skill
```

**Example searches:**
- "Next.js getServerSideProps error handling best practices 2026"
- "Claude Code skill description semantic matching 2026"
- "React useEffect cleanup patterns official docs 2026"

**Integration with skill content:**
- Add a "References" section at the end of the skill with source URLs
- Incorporate best practices into the "Solution" section
- Include warnings about deprecated patterns in the "Notes" section
- Mention official recommendations where applicable

### Step 4: Structure the Skill

Create a new skill with this structure:

```markdown
---
name: [descriptive-kebab-case-name]
description: |
  [Precise description including: (1) exact use cases, (2) trigger conditions like 
  specific error messages or symptoms, (3) what problem this solves. Be specific 
  enough that semantic matching will surface this skill when relevant.]
author: [original-author or "Claude Code"]
version: 1.0.0
date: [YYYY-MM-DD]
---

# [Skill Name]

## Problem
[Clear description of the problem this skill addresses]

## Context / Trigger Conditions  
[When should this skill be used? Include exact error messages, symptoms, or scenarios]

## Solution
[Step-by-step solution or knowledge to apply]

## Design Rules
[Design principles guiding correct use and future maintenance of this skill.
Answer: "Why is it designed this way? What must not change in future edits?"
For simple skills (single error fix): 1-2 rules suffice
For complex workflow skills: 3-10 rules covering key design invariants]

## Failure Modes
[Known scenarios where this skill may produce incorrect or misleading results.
Answer: "When might this skill give a wrong answer?"
Format: - **[Mode]**: [symptom] → [mitigation]
Minimum: 1 starter entry for any new skill; append more as usage reveals new failures]

## Verification
[How to verify the solution worked]

## Example
[Concrete example of applying this skill]

## Notes
[Any caveats, edge cases, or related considerations]

## References
[Optional: Links to official documentation, articles, or resources that informed this skill]
```

### Step 5: Write Effective Descriptions

The description field is critical for skill discovery. Include:

- **Specific symptoms**: Exact error messages, unexpected behaviors
- **Context markers**: Framework names, file types, tool names
- **Action phrases**: "Use when...", "Helps with...", "Solves..."

Example of a good description:
```
description: |
  Fix for "ENOENT: no such file or directory" errors when running npm scripts 
  in monorepos. Use when: (1) npm run fails with ENOENT in a workspace, 
  (2) paths work in root but not in packages, (3) symlinked dependencies 
  cause resolution failures. Covers node_modules resolution in Lerna, 
  Turborepo, and npm workspaces.
```

### Step 6: Save the Skill

**Necessity gate (mandatory)** — before saving this skill, put the proposal through a necessity review: **3 independent passes** of a 5-gate filter, each pass re-reading the proposal from scratch without reference to the others. The five gates: **Necessity** (is the status quo genuinely broken, or does proposing merely feel like progress — does doing nothing actually fail the need?); **Mechanism** (by what concrete mechanism does this take effect, who executes it, when does it fire, and is a soft text-reminder mechanism acceptable where a hard one is possible?); **Proportionality** (does solution complexity match problem complexity — does an 80%-effect simpler version exist?); **Counterfactual** (stripped of the momentum of already being in "how to implement X" mode, would you still recommend X?); **Reversibility / blast radius** (if this is wrong, how hard is it to undo, and is confidence calibrated to the stakes?). Then act on the aggregated verdict: converged **KEEP** → save as-is; **REFINE** → save the revised version; **RETRACT** → **suppress** the save (do not save the skill — keep as / downgrade to a tentative note, and report it); **mixed verdicts across passes** → surface every pass's verdict and gate reasoning to the user and let them decide — **never** majority-vote, because three passes aggregated by majority manufacture a false objectivity; the divergence itself is the finding. Run the gate **once**; its output is final — do not re-gate it. The Step 2.5 tentative-note path (which skips Steps 3-6) is exempt — it is below the concrete-proposal bar; its *promotion* to a full skill returns through this gate. **Outcome tag (auditability)** — when the skill is saved (KEEP/REFINE), the save confirmation to the user (the message naming the newly-saved skill) must carry a one-line `necessity gate: KEEP` / `necessity gate: REFINE` tag; a *missing* tag is the visible signal that the gate was skipped. (RETRACT already reports the kept-as-tentative outcome; mixed-verdict already surfaces the divergence report — neither needs an extra tag.)

Save new skills to the appropriate location:

- **Project-specific skills**: `.claude/skills/[skill-name]/SKILL.md`
- **User-wide skills**: `~/.claude/skills/[skill-name]/SKILL.md`

Include any supporting scripts in a `scripts/` subdirectory if the skill benefits from 
executable helpers.

## Retrospective Mode

When `/claudeception` is invoked at the end of a session:

1. **Review the Session**: Analyze the conversation history for extractable knowledge
2. **Scan Tentative Notes**: Check the canonical directory `~/.claude/skills/claudeception/memory/tentative/*.yaml` (skill-relative — see § Tentative Knowledge Management → Canonical location) for:
   - Existing notes that match observations from this session (update confidence)
   - Notes meeting promotion threshold (confidence >= 0.8, observations >= 2 from distinct sessions or dates) — excluding retired notes (`promoted_to` carrying non-whitespace content — § Retirement) and, for automatic offers, notes inside the 14-day offer cooldown (see § Promotion)
   - Notes declined for promotion twice in separate sessions (skip auto-suggest; see `resources/tentative-knowledge.md` § Promotion Declined Twice)
   - Stale notes past expiry thresholds (flag for cleanup; promotion takes precedence over stale)
   - Notes carrying `scope: project:<slug>` whose slug does not match the current working-directory project: deprioritize (rank after in-scope/global notes; skip unless explicitly requested) — their triggers are project-bound and unlikely to match out-of-project work
3. **Identify Candidates**: List potential skills (from session + promoted tentative notes)
4. **Prioritize**: Focus on the highest-value, most reusable knowledge
5. **Extract**: Create skills for the top candidates (typically 1-3 per session)
6. **Summarize**: Report what skills were created, tentative notes updated, and promotions suggested

## Self-Reflection Prompts

Use these prompts during work to identify extraction opportunities:

- "What did I just learn that wasn't obvious before starting?"
- "If I faced this exact problem again, what would I wish I knew?"
- "What error message or symptom led me here, and what was the actual cause?"
- "Is this pattern specific to this project, or would it help in similar projects?"
- "What would I tell a colleague who hits this same issue?"

## Memory Consolidation

When extracting skills, also consider:

1. **Combining Related Knowledge**: If multiple related discoveries were made, consider 
   whether they belong in one comprehensive skill or separate focused skills.

2. **Updating Existing Skills**: Check if an existing skill should be updated rather than 
   creating a new one.

3. **Cross-Referencing**: Note relationships between skills in their documentation.

## Quality Gates

Before finalizing a skill, verify:

- [ ] Description contains specific trigger conditions
- [ ] Solution has been verified to work
- [ ] Design Rules contain substantive design principles (not just placeholders)
- [ ] Failure Modes list at least one known failure scenario with mitigation
- [ ] Content is specific enough to be actionable
- [ ] Content is general enough to be reusable
- [ ] No sensitive information (credentials, internal URLs) is included
- [ ] Skill doesn't duplicate existing documentation or skills
- [ ] Web research conducted when appropriate (for technology-specific topics)
- [ ] References section included if web sources were consulted
- [ ] Current best practices (post-2025) incorporated when relevant
- [ ] If knowledge doesn't meet all 4 Quality Criteria: considered tentative note path before discarding
- [ ] Tentative notes contain valid trigger condition and confidence in [0.1, 0.95]

## Anti-Patterns to Avoid

- **Over-extraction**: Not every task deserves a skill. Mundane solutions don't need preservation.
- **Vague descriptions**: "Helps with React problems" won't surface when needed.
- **Unverified solutions**: Only extract what actually worked.
- **Documentation duplication**: Don't recreate official docs; link to them and add what's missing.
- **Stale knowledge**: Mark skills with versions and dates; knowledge can become outdated.

## Failure Modes

- **Duplicate detection semantic gap**: Keyword-based grep search for existing skills can miss semantically similar skills using different terminology, producing fragmented or contradictory guidance across the skills directory. *Mitigation*: Search by topic area and description, not just filename keywords; review `ls ~/.claude/skills/` listing before creating.
- **Stale skill without expiry signal**: Skills capture point-in-time knowledge with a `date` field but no staleness detection. Framework or tool updates silently invalidate skill content. *Mitigation*: Include version-specific markers in generated skills; flag skills older than 90 days for review.
- **Over-extraction dilution**: Subjective trigger thresholds (e.g., ">10 minutes of investigation") can produce marginal skills that clutter the directory and increase per-session context overhead without proportional value. *Mitigation*: Apply quality gates strictly; prefer updating existing skills over creating new ones; consolidate related micro-skills.
- **Template compliance erosion**: Quality gates are a checklist but not programmatically enforced. Under context pressure or time constraints, extractions may skip required sections (Design Rules, Failure Modes), producing structurally incomplete skills. *Mitigation*: Verify all required sections exist before writing the file; treat a missing section as a blocking error, not a warning.
- **Web research false authority**: Pre-creation web search may return outdated or incorrect information that gets codified as authoritative skill content, especially for rapidly evolving tools and frameworks. *Mitigation*: Note research date in the skill; cross-reference multiple sources; flag web-sourced claims with "verify before relying."
- **Sensitive information leakage**: Automated extraction during debugging sessions involving auth tokens, API keys, or internal endpoints can inadvertently capture sensitive data into skill files stored in version-controlled directories. *Mitigation*: Scan extracted content for credential patterns (API keys, tokens, passwords) before writing; never include actual secret values in examples.
- **Tentative knowledge confidence inflation**: Repeated observations in the same context accumulate +0.15 confidence each, potentially pushing a note past the 0.8 promotion threshold without genuine cross-context validation. The "distinct sessions" guard in the promotion rule (>=2 observations from >=2 distinct sessions or dates) can be circumvented if session boundaries are ambiguous or if a single problem recurs across nominally different sessions without truly different contexts. *Mitigation*: Weigh cross-context observations (+0.20) more heavily in promotion decisions; during Retrospective Mode promotion review, verify that the distinct sessions involved genuinely different problem contexts, not just different calendar dates for the same task.
- **Update-vs-create misclassification**: Even when Step 1 search correctly identifies related existing skills, the decision table (create new / update existing / add variant / mark deprecated) relies on subjective judgment about "same trigger, different root cause" vs "partial overlap." Incorrect classification produces either fragmented duplicate skills that confuse semantic matching, or inappropriate merging that dilutes the specificity of the original skill. *Mitigation*: When the decision is ambiguous between "create new" and "update existing," default to updating with a new Variant subsection (reversible); require explicit justification in the skill's Notes section when creating a new skill in a domain where related skills already exist.
- **Under-extraction from trigger bypass**: The Self-Check prompts and Automatic Trigger Conditions are soft heuristics with no enforcement mechanism. Under context pressure, rapid task switching, or when the agent is focused on delivering user-facing results, the self-check is silently skipped, causing valuable extractable knowledge to be lost. This is the inverse of over-extraction dilution. *Mitigation*: Retrospective Mode (/claudeception at session end) serves as a catch-all safety net; encourage users to invoke it at the end of substantive debugging or investigation sessions.
- **Tool unavailability silent degradation**: Steps assume all allowed-tools are available. If WebSearch/WebFetch are denied or unavailable, Step 3 (Research) fails silently; if Write fails on `memory/tentative/`, Step 2.5 tentative notes cannot be persisted. *Mitigation*: If WebSearch/WebFetch unavailable, skip Step 3 and note "web research skipped — verify post-2025 accuracy manually" in the skill's Notes section. If Write fails for tentative notes, report the note content to the user for manual saving instead of silently dropping it.

## Skill Lifecycle

Skills should evolve:

0. **Tentative**: Lightweight YAML note with confidence scoring; may be promoted or expire
1. **Creation**: Initial extraction with documented verification
2. **Refinement**: Update based on additional use cases or edge cases discovered;
   append new Failure Modes and refine Design Rules as usage reveals new patterns
3. **Deprecation**: Mark as deprecated when underlying tools/patterns change
4. **Archival**: Remove or archive skills that are no longer relevant

## Tentative Knowledge Management

Tentative notes capture emerging patterns that don't yet meet all 4 Quality Criteria. They live
as lightweight YAML files, accumulating confidence through repeated observations until they are
promoted to full skills or expire.

**Canonical location (v4.x):** ALL tentative notes live in **one** skill-relative directory —
`~/.claude/skills/claudeception/memory/tentative/` — regardless of which project / working
directory the session runs in. This is deliberately project-independent so every session's
Retrospective scan sees the full note set; a project-relative path (`~/.claude/projects/<project>/…`)
silently hides notes written under a different cwd, fragmenting the knowledge base. Every
`memory/tentative/` reference in this skill and its `resources/` files resolves to this one
directory. A note bound to a single project's tooling or constitution may carry an optional
`scope: project:<slug>` field (metadata only — it does NOT change storage location; Retrospective
MAY deprioritize out-of-scope notes when running in a non-matching project). Cross-project signal
for confidence (the +0.20 "different context" delta) is judged from each observation's recorded
session/context, NOT from the file's location.

**Schema**: See `resources/instinct-template.yaml` for the YAML template with field documentation.

### Confidence Rules (Summary)

| Event | Delta |
|-------|-------|
| Initial observation | 0.4 (starting value) |
| Re-observed in same context | +0.15 |
| Observed in different context | +0.20 |
| User explicit confirmation | +0.30 (confidence only; does NOT count as an observation) |
| Counter-example observed | −0.20 |

Confidence is clamped to [0.1, 0.95] after each adjustment.

### Promotion

A tentative note is eligible for promotion when **all three** conditions are met:
- `confidence >= 0.8`
- `observations >= 2` from **>= 2 distinct sessions or dates**
- the note is **not retired**: `promoted_to` is absent, null, empty, or whitespace-only (see § Retirement below)

Scan scope is the non-recursive glob `memory/tentative/*.yaml`; the `_trash/` subdirectory is
never scanned (see § Retirement).

During Retrospective Mode, eligible notes are presented for user confirmation. If confirmed,
the note's content pre-fills Steps 3-6 to create a full skill; the note is then retired in
place (§ Retirement) — **not** deleted.

Automatic Tier-3 offers (outside Retrospective Mode) additionally follow a cooldown cadence —
canonical in `resources/tentative-knowledge.md` § Offer Cadence: at most one offer per session
(highest confidence first), re-offered no sooner than 14 days after the last offer (the
`promotion_offered` date list), and never after 2 declines from distinct sessions. Any surfaced
offer appends its date — a Retrospective presentation included — while the cooldown gates only
the automatic path (an explicit Retrospective still shows in-cooldown notes — it bypasses only
the cooldown, never the two-decline suppression of `resources/tentative-knowledge.md`
§ Promotion Declined Twice).

### Retirement (v4.2.0)

A promoted note is **retired in place**: it stays in `memory/tentative/` with `promoted_to`
(required — a free-form pointer to the knowledge's durable home: skill name, memory-file path,
or path#anchor; tested as a string with non-whitespace content after trimming — absent, null,
empty, or whitespace-only values are NOT retirement) plus optional `promoted_on` and `status: promoted`.
Retired notes are excluded from promotion eligibility and from Tier-3 offers, and are **exempt
from all expiry rules** — the note is provenance; the knowledge's home is the promoted artifact.
Keeping the file preserves dedup-by-filename: a recurrence of the pattern updates the retired
note (append the observation and emit a one-line notice that the promoted artifact may need
updating) instead of re-creating the note at confidence 0.4 — it never re-opens a promotion
offer. Pre-v4.2.0 promotions variously deleted the note or archived it under
`memory/tentative/_trash/` (some with a `.promoted-<date>` filename suffix); those archives stay
where they are — external provenance pointers reference the `_trash/` paths — and the resulting
dedup gap for those patterns is accepted (see `resources/tentative-knowledge.md` § Eligibility).

### Expiry

| Condition | Action |
|-----------|--------|
| 90 days since `last_seen`, no new observation | Mark stale; prompt for cleanup |
| 180 days since `last_seen` | Move to `memory/tentative/_trash/` with an `.expired-<date>` filename suffix (reversible — never a hard delete) |
| `confidence < 0.3` AND 60 days since `last_seen` | Early move to `_trash/` (same reversible form) |

Retired notes (`promoted_to` carrying non-whitespace content — § Retirement) are **exempt from all
three rules**. The `_trash/` move itself is performed by the user or via Bash outside this skill's
declared tool set; when no move capability is available, report the expired note for manual
disposition instead of Writing a copy (details: `resources/tentative-knowledge.md` § Expiry Rules).

If a note simultaneously meets promotion thresholds and stale criteria, **promotion takes precedence**.

### Detailed Rules

See `resources/tentative-knowledge.md` for complete rules on confidence arithmetic edge cases,
promotion protocol, expiry details, deduplication strategy, and cross-project aggregation (deferred — see that file's § Deferred: Cross-Project Aggregation).

## Example: Complete Extraction Flow

**Scenario**: While debugging a Next.js app, you discover that `getServerSideProps` errors
aren't showing in the browser console because they're server-side, and the actual error is
in the terminal.

**Step 1 - Check for Existing Skills**: No matching skills found.

**Step 2 - Identify the Knowledge**:
- Problem: Server-side errors don't appear in browser console
- Non-obvious aspect: Expected behavior for server-side code in Next.js
- Trigger: Generic error page with empty browser console

**Step 3 - Research Best Practices**:
Search: "Next.js getServerSideProps error handling best practices 2026"
- Found official docs on error handling
- Discovered recommended patterns for try-catch in data fetching
- Learned about error boundaries for server components

**Steps 4-6 - Structure and Save**:

**Extraction**:

```markdown
---
name: nextjs-server-side-error-debugging
description: |
  Debug getServerSideProps and getStaticProps errors in Next.js. Use when: 
  (1) Page shows generic error but browser console is empty, (2) API routes 
  return 500 with no details, (3) Server-side code fails silently. Check 
  terminal/server logs instead of browser for actual error messages.
author: Claude Code
version: 1.0.0
date: 2024-01-15
---

# Next.js Server-Side Error Debugging

## Problem
Server-side errors in Next.js don't appear in the browser console, making 
debugging frustrating when you're looking in the wrong place.

## Context / Trigger Conditions
- Page displays "Internal Server Error" or custom error page
- Browser console shows no errors
- Using getServerSideProps, getStaticProps, or API routes
- Error only occurs on navigation/refresh, not on client-side transitions

## Solution
1. Check the terminal where `npm run dev` is running—errors appear there
2. For production, check server logs (Vercel dashboard, CloudWatch, etc.)
3. Add try-catch with console.error in server-side functions for clarity
4. Use Next.js error handling: return `{ notFound: true }` or `{ redirect: {...} }` 
   instead of throwing

## Design Rules
- Always check terminal/server logs before browser console for SSR errors — this
  is the core diagnostic principle; looking in the browser first wastes debugging time
- Prefer structured error responses (`{ notFound: true }`, `{ redirect: {...} }`)
  over throwing — they produce actionable error states instead of generic error pages

## Failure Modes
- **Custom error boundaries masking errors**: If `_error.tsx` (or `_error.js`)
  swallows errors without logging, the terminal may also appear clean → inspect
  error boundary code for silent catches
- **Containerized/serverless deployments**: Server logs may route to container stdout
  rather than a visible terminal → check `docker logs`, provider dashboards (Vercel
  Functions, CloudWatch), or structured logging services

## Verification
After checking terminal, you should see the actual stack trace with file 
and line numbers.

## Example
User reports "Internal Server Error" on /dashboard. Browser console: empty.
Terminal shows: `TypeError: Cannot read property 'id' of undefined` at 
`pages/dashboard.tsx:15`. Root cause: database query returned null.

## Notes
- This applies to all server-side code in Next.js, not just data fetching
- In development, Next.js sometimes shows a modal with partial error info
- The `next.config.js` option `reactStrictMode` can cause double-execution
  that makes debugging confusing

## References
- [Next.js Data Fetching: getServerSideProps](https://nextjs.org/docs/pages/building-your-application/data-fetching/get-server-side-props)
- [Next.js Error Handling](https://nextjs.org/docs/pages/building-your-application/routing/error-handling)
```

> **Tentative path**: If Step 2.5 routes to tentative, skip Steps 3-6 and create a YAML note per
> `resources/instinct-template.yaml` with initial confidence 0.4. See Step 2.5 for the full flow.

## Integration with Workflow

### Automatic Trigger Conditions

Invoke this skill immediately after completing a task when ANY of these apply:

1. **Non-obvious debugging**: The solution required >10 minutes of investigation and
   wasn't found in documentation
2. **Error resolution**: Fixed an error where the error message was misleading or the
   root cause wasn't obvious
3. **Workaround discovery**: Found a workaround for a tool/framework limitation that
   required experimentation
4. **Configuration insight**: Discovered project-specific setup that differs from
   standard patterns
5. **Trial-and-error success**: Tried multiple approaches before finding what worked

### Explicit Invocation

Also invoke when:
- User runs `/claudeception` to review the session
- User says "save this as a skill" or similar
- User asks "what did we learn?"

### Self-Check After Each Task

After completing any significant task, ask yourself:
- "Did I just spend meaningful time investigating something?"
- "Would future-me benefit from having this documented?"
- "Was the solution non-obvious from documentation alone?"

If yes to any, invoke this skill immediately.

Remember: The goal is continuous, autonomous improvement. Every valuable discovery
should have the opportunity to benefit future work sessions.
