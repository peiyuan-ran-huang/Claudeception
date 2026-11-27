#!/usr/bin/env python3
"""tentative_scan.py — read-only eligibility scan of the claudeception note store.

Implements, as written, three passages of the skill:
  * SKILL.md § Promotion (the bar): confidence >= 0.9; observations >= 2 from
    >= 2 distinct sessions or dates; not retired (promoted_to absent, null,
    empty or whitespace-only);
  * resources/tentative-knowledge.md § Offer Cadence (automatic offers): fewer
    than 2 promotion_declined entries from distinct sessions (§ Promotion
    Declined Twice defines the count), and never offered OR the latest
    promotion_offered date >= 14 days ago (unparseable entries ignored and
    reported; a future-dated entry is treated as today);
  * SKILL.md § Expiry: 90 days since last_seen -> stale (report); 180 days ->
    move to _trash/ with an .expired-<date> suffix; confidence < 0.3 AND 60
    days -> early move. Retired notes are exempt from all three. A note that
    meets the promotion bar is held back from the stale and move lists
    ("promotion takes precedence").

Scan scope is the top level of memory/tentative/ only; _trash/ and every other
subdirectory are never read. The script never writes into the note store: it
prints. Moving a listed note is a separate step for the caller (SKILL.md
§ Expiry). YAML is read with a SafeLoader subclass that only adds a
duplicate-key check, so no arbitrary object is ever constructed.

Usage:
  python tentative_scan.py                 notes that may be offered now (automatic path)
  python tentative_scan.py --retrospective eligible notes for an explicit /claudeception
                                           (cooldown bypassed; two-decline suppression kept)
  python tentative_scan.py --expired       notes § Expiry says to move, with the row each meets
  python tentative_scan.py --stale         notes § Expiry says to report as stale (90 days)
  python tentative_scan.py --selftest      fixture tests in a temporary directory
Options: --store DIR (default: ../memory/tentative beside this script),
         --today YYYY-MM-DD (default: the local date).

Every top-level file is counted (the loose pattern) and falls in exactly one
class, printed in the header of every run:
  * NOT-PARSED: outside the scan glob *.yaml, a YAML error, a duplicate or
    unhashable key, a scalar YAML cannot build (an unquoted 2026-99-99), not a
    mapping, a confidence that is missing or not a number, or a
    promotion_offered / promotion_declined that is not a list. Excluded from
    every list (tentative-knowledge.md § Edge Cases, "Unreadable state").
  * BAR-UNEVALUABLE: parsed, `observations` is not a list, and the bar's
    other conjuncts hold (confidence >= 0.9, not retired), so the
    distinct-sessions-or-dates conjunct decides the bar and cannot be checked.
    Never offered, and never moved or reported stale (promotion precedence
    cannot be ruled out). A note whose `observations` is not a list but whose
    confidence is under 0.9, or which is retired, fails the bar whatever its
    observations say, so it is classed by last_seen as below, with a warning.
  * EXPIRY-UNEVALUABLE: parsed, not BAR-UNEVALUABLE, but no ISO `last_seen`
    (its `observations` is a list, or is not a list on a note that fails the
    bar on confidence or retirement). Evaluated for the bar and the cadence as
    usual; left out of the expiry lists, which read last_seen.
  * evaluated: everything else.

Reading choices the canonical text leaves open, fixed here and stated so a
reader can check them:
  * "distinct dates" counts unique parseable observation `date:` values;
    "distinct sessions" counts unique non-empty `session:` values compared as
    exact strings after trimming. Session values are free text, so one session
    written two ways counts twice: a note that clears the bar on sessions alone
    (all observations on one date) is printed with basis=sessions so the
    reader can check it.
  * Declines: entries with a `session:` count by unique session; entries
    without one count by unique date; the two counts are added. So an entry
    with a session and a legacy entry on the same date count as two (the
    canonical text does not settle that mixed case).
  * A future-dated promotion_offered entry is counted as today, as § Offer
    Cadence says, on every scan. A scan that keeps no state cannot also give
    the bounded 14 days the same sentence promises: the cooldown runs until 14
    days after that date. So the offer and Retrospective runs list such entries
    on a line of their own, for the user to settle.
  * A confidence outside the clamp [0.1, 0.95] is evaluated as written and
    reported as a warning.
  * last_seen older than the newest observation date is reported as a warning
    (the expiry rows read last_seen, as § Expiry Rules says; the warning tells
    the caller not to act on that note blind).
"""

import argparse
import datetime as dt
import hashlib
import io
import os
import re
import shutil
import sys
import tempfile

try:
    import yaml
except ImportError:  # pragma: no cover
    print("tentative_scan: PyYAML is not importable; nothing was scanned.", file=sys.stderr)
    sys.exit(3)

BAR_CONFIDENCE = 0.9
BAR_OBSERVATIONS = 2
BAR_DISTINCT = 2
COOLDOWN_DAYS = 14
DECLINE_LIMIT = 2
STALE_DAYS = 90
EXPIRE_DAYS = 180
EARLY_DAYS = 60
EARLY_CONFIDENCE = 0.3
CLAMP = (0.1, 0.95)

ISO_RE = re.compile(r"^\d{4}-\d{2}-\d{2}$")


class _StrictLoader(yaml.SafeLoader):
    """SafeLoader that refuses duplicate mapping keys instead of keeping the last."""


def _construct_mapping(loader, node, deep=False):
    loader.flatten_mapping(node)
    seen = set()
    for key_node, _ in node.value:
        key = loader.construct_object(key_node, deep=deep)
        try:
            hash(key)
        except TypeError:
            raise yaml.constructor.ConstructorError(
                None, None, f"unhashable mapping key {key!r}", key_node.start_mark)
        if key in seen:
            raise yaml.constructor.ConstructorError(
                None, None, f"duplicate key {key!r}", key_node.start_mark)
        seen.add(key)
    return yaml.SafeLoader.construct_mapping(loader, node, deep=deep)


_StrictLoader.add_constructor(
    yaml.resolver.BaseResolver.DEFAULT_MAPPING_TAG, _construct_mapping)


def to_date(value):
    """Return a date for an ISO YYYY-MM-DD value (str, date or datetime), else None."""
    if isinstance(value, dt.datetime):
        return value.date()
    if isinstance(value, dt.date):
        return value
    if isinstance(value, str):
        s = value.strip()
        if ISO_RE.match(s):
            try:
                return dt.date.fromisoformat(s)
            except ValueError:
                return None
    return None


def is_retired(data):
    """§ Retirement: promoted_to with non-whitespace content after trimming."""
    v = data.get("promoted_to")
    if v is None:
        return False
    return str(v).strip() != ""


class Note:
    def __init__(self, filename, data):
        self.filename = filename
        self.name = str(data.get("name") or filename[:-5])
        self.confidence = float(data["confidence"])
        self.obs_ok = isinstance(data.get("observations"), list)
        self.observations = data["observations"] if self.obs_ok else []
        self.last_seen = to_date(data.get("last_seen"))
        self.scope = data.get("scope") or "global"
        self.warnings = []
        if not (CLAMP[0] <= self.confidence <= CLAMP[1]):
            self.warnings.append(f"confidence {self.confidence:g} outside clamp {CLAMP}")
        dates, sessions = set(), set()
        for i, obs in enumerate(self.observations):
            if not isinstance(obs, dict):
                self.warnings.append(f"observation {i + 1} is not a mapping")
                continue
            d = to_date(obs.get("date"))
            if d is None:
                self.warnings.append(f"observation {i + 1} has no parseable date")
            else:
                dates.add(d)
            s = obs.get("session")
            if s is not None and str(s).strip():
                sessions.add(str(s).strip())
        self.obs_dates = dates
        self.obs_sessions = sessions
        if dates and self.last_seen and self.last_seen < max(dates):
            self.warnings.append(
                f"last_seen {self.last_seen} is older than the newest observation {max(dates)}")
        self.retired = is_retired(data)
        if not self.obs_ok and self.klass != "BAR-UNEVALUABLE":
            if self.retired:
                self.warnings.append("observations is not a list; the bar fails on retirement, "
                                     "and a retired note is exempt from expiry")
            elif self.last_seen is None:
                self.warnings.append("observations is not a list; the bar fails on confidence, "
                                     "but expiry cannot be evaluated: no ISO last_seen")
            else:
                self.warnings.append("observations is not a list; the bar fails on confidence, "
                                     "so expiry is evaluated as usual")
        self.offered, bad_off = [], []
        for e in data.get("promotion_offered") or []:
            d = to_date(e)
            if d:
                self.offered.append(d)
            else:
                bad_off.append(e)
        if bad_off:
            self.warnings.append(f"unparseable promotion_offered entries ignored: {bad_off!r}")
        dec_sessions, dec_dates, bad_dec = set(), set(), []
        for e in data.get("promotion_declined") or []:
            if isinstance(e, dict):
                s = e.get("session")
                if s is not None and str(s).strip():
                    dec_sessions.add(str(s).strip())
                    continue
                d = to_date(e.get("date"))
            else:
                d = to_date(e)
            if d:
                dec_dates.add(d)
            else:
                bad_dec.append(e)
        if bad_dec:
            self.warnings.append(f"unparseable promotion_declined entries not counted: {bad_dec!r}")
        self.declines = len(dec_sessions) + len(dec_dates)

    @property
    def klass(self):
        if not self.obs_ok and self.confidence >= BAR_CONFIDENCE and not self.retired:
            return "BAR-UNEVALUABLE"
        if self.last_seen is None:
            return "EXPIRY-UNEVALUABLE"
        return "evaluated"

    # SKILL.md § Promotion
    def bar_basis(self):
        if not self.obs_ok or len(self.observations) < BAR_OBSERVATIONS:
            return None
        if len(self.obs_dates) >= BAR_DISTINCT:
            return "dates"
        if len(self.obs_sessions) >= BAR_DISTINCT:
            return "sessions"
        return None

    def eligible(self):
        return (self.confidence >= BAR_CONFIDENCE and self.bar_basis() is not None
                and not self.retired)

    # tentative-knowledge.md § Promotion Declined Twice
    def suppressed(self):
        return self.declines >= DECLINE_LIMIT

    # tentative-knowledge.md § Offer Cadence, condition 3
    def last_offered(self, today):
        if not self.offered:
            return None
        return min(max(self.offered), today)  # a future date counts as today

    def future_offers(self, today):
        return sorted(d for d in self.offered if d > today)

    def cooldown_clear(self, today):
        last = self.last_offered(today)
        return last is None or (today - last).days >= COOLDOWN_DAYS

    def offerable(self, today):
        return self.eligible() and not self.suppressed() and self.cooldown_clear(today)

    def expiry_evaluable(self):
        return self.klass == "evaluated" and not self.retired and not self.eligible()

    def days_idle(self, today):
        return (today - self.last_seen).days


def validate(data):
    """Return None if `data` parses as a note, else the reason it does not."""
    if not isinstance(data, dict):
        return f"top level is {type(data).__name__}, not a mapping"
    c = data.get("confidence")
    if isinstance(c, bool) or not isinstance(c, (int, float)):
        return f"confidence is missing or not a number ({c!r})"
    for f in ("promotion_offered", "promotion_declined"):
        if f in data and data[f] is not None and not isinstance(data[f], list):
            return f"{f} is not a list"
    return None


def load_store(store):
    """Loose pattern: every regular file at the top level. Strict: *.yaml that parses as a note."""
    loose = sorted(e.name for e in os.scandir(store) if e.is_file())
    notes, rejected = [], []
    for fn in loose:
        if not fn.endswith(".yaml"):
            rejected.append((fn, "outside the scan glob *.yaml"))
            continue
        try:
            with open(os.path.join(store, fn), encoding="utf-8") as fh:
                data = yaml.load(fh, Loader=_StrictLoader)  # SafeLoader subclass
        except (OSError, UnicodeDecodeError, yaml.YAMLError, ValueError, TypeError) as exc:
            # ValueError: a scalar YAML resolves but cannot build, e.g. an unquoted 2026-99-99
            first = str(exc).splitlines()[0] if str(exc) else ""
            rejected.append((fn, f"{type(exc).__name__}: {first}"))
            continue
        reason = validate(data)
        if reason:
            rejected.append((fn, reason))
            continue
        try:
            notes.append(Note(fn, data))
        except (ValueError, TypeError, OverflowError) as exc:
            rejected.append((fn, f"{type(exc).__name__}: {exc}"))
    return loose, notes, rejected


def expiry_rows(note, today):
    """Move rows of § Expiry a note meets (empty unless its expiry is evaluable)."""
    if not note.expiry_evaluable():
        return []
    rows, idle = [], note.days_idle(today)
    if idle >= EXPIRE_DAYS:
        rows.append(f"180-day ({idle} days)")
    if note.confidence < EARLY_CONFIDENCE and idle >= EARLY_DAYS:
        rows.append(f"early: confidence {note.confidence:g} < 0.3 and {idle} days")
    return rows


def is_stale(note, today):
    return note.expiry_evaluable() and note.days_idle(today) >= STALE_DAYS


def held_by_precedence(note, today):
    return (note.eligible() and note.last_seen is not None
            and note.days_idle(today) >= STALE_DAYS)


def report(store, today, mode, out=sys.stdout):
    loose, notes, rejected = load_store(store)

    def p(s=""):
        print(s, file=out)

    bar_un = [n for n in notes if n.klass == "BAR-UNEVALUABLE"]
    exp_un = [n for n in notes if n.klass == "EXPIRY-UNEVALUABLE"]
    p(f"store: {store}")
    p(f"today: {today.isoformat()}")
    p(f"candidates (loose: every top-level file): {len(loose)}; NOT-PARSED: {len(rejected)}; "
      f"parsed: {len(notes)} = evaluated {len(notes) - len(bar_un) - len(exp_un)} "
      f"+ BAR-UNEVALUABLE {len(bar_un)} + EXPIRY-UNEVALUABLE {len(exp_un)}")
    for fn, why in rejected:
        p(f"  NOT-PARSED {fn}: {why}")
    for n in bar_un:
        p(f"  BAR-UNEVALUABLE {n.filename}: observations is not a list")
    if mode in ("expired", "stale"):
        for n in exp_un:
            p(f"  EXPIRY-UNEVALUABLE {n.filename}: no ISO last_seen")
    if mode in ("offer", "retrospective"):
        if mode == "offer":
            sel = [n for n in notes if n.offerable(today)]
            title = "may be offered now (automatic path)"
        else:
            sel = [n for n in notes if n.eligible() and not n.suppressed()]
            title = "eligible for a Retrospective presentation (cooldown bypassed)"
        sel.sort(key=lambda n: (-n.confidence, n.name))
        p(f"{title}: {len(sel)}, highest confidence first")
        for n in sel:
            last = n.last_offered(today)
            p(f"  {n.confidence:.2f}  {n.filename}  obs={len(n.observations)} "
              f"dates={len(n.obs_dates)} sessions={len(n.obs_sessions)} basis={n.bar_basis()} "
              f"last_offered={last or 'never'} declines={n.declines} scope={n.scope}")
            for w in n.warnings:
                p(f"      warning: {w}")
        fut = sorted((n for n in notes if n.future_offers(today)), key=lambda n: n.filename)
        p(f"future-dated promotion_offered (counted as today on every scan, so the cooldown "
          f"runs until 14 days after that date; tell the user): {len(fut)}")
        for n in fut:
            p(f"  {n.filename}  future={', '.join(d.isoformat() for d in n.future_offers(today))}")
    elif mode == "expired":
        sel = sorted(((n, expiry_rows(n, today)) for n in notes), key=lambda x: x[0].filename)
        sel = [(n, r) for n, r in sel if r]
        p(f"to move under § Expiry: {len(sel)}")
        for n, rows in sel:
            p(f"  {n.filename}  last_seen={n.last_seen}  confidence={n.confidence:g}  "
              f"rows={' + '.join(rows)}  move-to=_trash/{n.filename}.expired-{today.isoformat()}")
            for w in n.warnings:
                p(f"      warning: {w}")
        held = sorted((n for n in notes if held_by_precedence(n, today)), key=lambda n: n.filename)
        p(f"held back (meets the promotion bar; promotion takes precedence): {len(held)}")
        for n in held:
            p(f"  {n.filename}  last_seen={n.last_seen}")
    elif mode == "stale":
        sel = sorted((n for n in notes if is_stale(n, today)), key=lambda n: n.filename)
        p(f"stale under § Expiry (90 days since last_seen, not retired, not promotion-eligible): {len(sel)}")
        for n in sel:
            also = expiry_rows(n, today)
            p(f"  {n.filename}  last_seen={n.last_seen}  idle={n.days_idle(today)}"
              + (f"  (also a move row: {' + '.join(also)})" if also else ""))
            for w in n.warnings:
                p(f"      warning: {w}")
    return 0


# ---------------------------------------------------------------- self-test

def _tree_digest(root):
    h = hashlib.sha256()
    for dirpath, dirnames, filenames in os.walk(root):
        dirnames.sort()
        for fn in sorted(filenames):
            path = os.path.join(dirpath, fn)
            h.update(os.path.relpath(path, root).encode())
            with open(path, "rb") as fh:
                h.update(fh.read())
    return h.hexdigest()


def _selftest():
    today = dt.date(2026, 11, 12)

    def ago(n):
        return (today - dt.timedelta(days=n)).isoformat()

    tmp = tempfile.mkdtemp(prefix="tentative_scan_selftest_")
    fails = []

    def note(fn, conf=0.95, obs=None, last_seen=None, extra=""):
        if obs is None:
            obs = [(ago(30), "s1"), (ago(20), "s1")]
        lines = [f"name: {fn}", f"confidence: {conf}", "observations:"]
        for d, s in obs:
            lines.append(f'  - date: "{d}"')
            if s is not None:
                lines.append(f'    session: "{s}"')
        if last_seen != "omit":
            lines.append(f'last_seen: "{last_seen or ago(20)}"')
        with open(os.path.join(tmp, fn + ".yaml"), "w", encoding="utf-8") as fh:
            fh.write("\n".join(lines) + "\n" + extra)

    def raw(fn, text):
        with open(os.path.join(tmp, fn), "w", encoding="utf-8") as fh:
            fh.write(text)

    try:
        same_day = ago(25)
        # the bar: confidence at and just under 0.9
        note("bar-conf-089", conf=0.89)
        note("bar-conf-090", conf=0.9)
        # observations: two in one session on one date / on two dates / two sessions one date / one
        note("obs-one-session-one-date", obs=[(same_day, "s1"), (same_day, "s1")])
        note("obs-one-session-two-dates", obs=[(ago(30), "s1"), (ago(20), "s1")])
        note("obs-two-sessions-one-date", obs=[(same_day, "s1"), (same_day, "s2")])
        note("obs-single", obs=[(ago(20), "s1")])
        # retirement: absent / null / empty / whitespace-only / set
        note("ret-absent")
        note("ret-null", extra="promoted_to: null\n")
        note("ret-empty", extra='promoted_to: ""\n')
        note("ret-space", extra='promoted_to: "   "\n')
        note("ret-set", extra='promoted_to: "lessons_x.md"\n')
        # cadence: never / one day inside / at the window / future-dated / unparseable
        note("cad-never")
        note("cad-13d", extra=f'promotion_offered:\n  - "{ago(13)}"\n')
        note("cad-14d", extra=f'promotion_offered:\n  - "{ago(40)}"\n  - "{ago(14)}"\n')
        note("cad-future", extra=f'promotion_offered:\n  - "{(today + dt.timedelta(days=30)).isoformat()}"\n')
        note("cad-garbage", extra='promotion_offered:\n  - "last tuesday"\n')
        # declines: two from one session / two from two sessions / legacy same date / legacy two dates
        note("dec-one-session", extra=f'promotion_declined:\n  - date: "{ago(40)}"\n    session: "A"\n'
                                      f'  - date: "{ago(30)}"\n    session: "A"\n')
        note("dec-two-sessions", extra=f'promotion_declined:\n  - date: "{ago(40)}"\n    session: "A"\n'
                                       f'  - date: "{ago(30)}"\n    session: "B"\n')
        note("dec-legacy-same-date", extra=f'promotion_declined:\n  - date: "{ago(40)}"\n  - date: "{ago(40)}"\n')
        note("dec-legacy-two-dates", extra=f'promotion_declined:\n  - date: "{ago(40)}"\n  - date: "{ago(30)}"\n')
        # malformed and out-of-glob files, and a note in _trash that must never be read
        raw("bad-yaml.yaml", "name: x\nconfidence: [0.9\n")
        raw("bad-dupkey.yaml", f'name: d\nconfidence: 0.95\nconfidence: 0.2\nobservations: []\nlast_seen: "{ago(1)}"\n')
        raw("bad-noconf.yaml", f'name: n\nobservations: []\nlast_seen: "{ago(1)}"\n')
        raw("bad-offered-scalar.yaml", f'name: o\nconfidence: 0.95\nobservations: []\npromotion_offered: "{ago(1)}"\n')
        raw("wrong-ext.yml", "name: y\n")
        raw("bad-impossible-date.yaml", "name: i\nconfidence: 0.95\nobservations: []\nlast_seen: 2026-99-99\n")
        raw("bad-unhashable-key.yaml", "? [a, b]\n: value\nconfidence: 0.95\n")
        os.mkdir(os.path.join(tmp, "_trash"))
        raw(os.path.join("_trash", "trashed.yaml"), "confidence: 0.95\n")
        # the two partial classes
        raw("bar-unevaluable.yaml", f'name: b\nconfidence: 0.95\nobservations: 5\nlast_seen: "{ago(300)}"\n')
        # non-list observations where confidence already fails the bar: expiry applies
        raw("bar-fails-nonlist.yaml", f'name: f\nconfidence: 0.4\nobservations: 1\nlast_seen: "{ago(200)}"\n')
        raw("bar-fails-noobs.yaml", f'name: g\nconfidence: 0.5\nlast_seen: "{ago(100)}"\n')
        # non-list observations, bar fails on confidence, and no last_seen: EXPIRY-UNEVALUABLE
        raw("bar-fails-nonlist-nolastseen.yaml", "name: h\nconfidence: 0.4\nobservations: 1\n")
        # non-list observations on a retired note: the bar fails on retirement and
        # expiry does not apply, whatever last_seen says
        raw("bar-fails-nonlist-retired.yaml", f'name: r\nconfidence: 0.95\nobservations: 1\n'
            f'last_seen: "{ago(200)}"\npromoted_to: "some-skill"\n')
        note("no-last-seen-eligible", last_seen="omit")
        note("no-last-seen-low", conf=0.2, obs=[(ago(300), "s")], last_seen="omit")
        # expiry boundaries (low-confidence notes fail the bar, so precedence is not in play)
        note("exp-179", conf=0.5, obs=[(ago(179), "s")], last_seen=ago(179))
        note("exp-180", conf=0.5, obs=[(ago(180), "s")], last_seen=ago(180))
        note("exp-180-promoted", conf=0.5, obs=[(ago(180), "s")], last_seen=ago(180),
             extra='promoted_to: "some-skill"\n')
        note("exp-early-029-60", conf=0.29, obs=[(ago(60), "s")], last_seen=ago(60))
        note("exp-early-030-60", conf=0.3, obs=[(ago(60), "s")], last_seen=ago(60))
        note("exp-early-029-59", conf=0.29, obs=[(ago(59), "s")], last_seen=ago(59))
        note("stale-89", conf=0.5, obs=[(ago(89), "s")], last_seen=ago(89))
        note("stale-90", conf=0.5, obs=[(ago(90), "s")], last_seen=ago(90))
        note("exp-eligible-held", conf=0.95, obs=[(ago(210), "s"), (ago(200), "s")], last_seen=ago(200))
        note("lastseen-behind", conf=0.5, obs=[(ago(200), "s"), (ago(10), "s")], last_seen=ago(200))
        # the store's other shapes: unquoted (YAML date-typed) values and inline flow lists
        raw("shape-unquoted-inline.yaml",
            f"name: u\nconfidence: 0.95\nobservations: [{{date: {ago(30)}}}, {{date: {ago(20)}}}]\n"
            f"last_seen: {ago(20)}\npromotion_offered: [{ago(13)}]\npromotion_declined: []\n")
        raw("shape-unquoted-expired.yaml",
            f"name: e\nconfidence: 0.4\nobservations:\n  - date: {ago(181)}\nlast_seen: {ago(181)}\n")

        before = _tree_digest(tmp)
        loose, notes, rejected = load_store(tmp)
        by = {n.filename[:-5]: n for n in notes}
        rej = dict(rejected)

        def check(label, cond):
            if not cond:
                fails.append(label)

        offer = {k for k, n in by.items() if n.offerable(today)}
        retro = {k for k, n in by.items() if n.eligible() and not n.suppressed()}
        moved = {k for k, n in by.items() if expiry_rows(n, today)}
        stale = {k for k, n in by.items() if is_stale(n, today)}

        check("conf 0.89 fails the bar", "bar-conf-089" not in offer)
        check("conf 0.90 clears the bar", "bar-conf-090" in offer)
        check("one session one date fails", "obs-one-session-one-date" not in offer)
        check("one session two dates clears", "obs-one-session-two-dates" in offer)
        check("two sessions one date clears on sessions",
              "obs-two-sessions-one-date" in offer
              and by["obs-two-sessions-one-date"].bar_basis() == "sessions")
        check("a single observation fails", "obs-single" not in offer)
        for k in ("ret-absent", "ret-null", "ret-empty", "ret-space"):
            check(f"{k} is not retired", k in offer)
        check("promoted_to set retires", "ret-set" not in offer and "ret-set" not in retro)
        check("never offered may be offered", "cad-never" in offer)
        check("offered 13 days ago is in cooldown", "cad-13d" not in offer)
        check("offered 14 days ago is clear", "cad-14d" in offer)
        check("future-dated offer counts as today", "cad-future" not in offer)
        later = today + dt.timedelta(days=14)
        check("future-dated offer still counts as the scan's today 14 days on (the stated reading)",
              not by["cad-future"].offerable(later)
              and by["cad-future"].offerable(today + dt.timedelta(days=44)))
        check("unparseable offer date ignored and reported",
              "cad-garbage" in offer and any("unparseable promotion_offered" in w
                                             for w in by["cad-garbage"].warnings))
        check("Retrospective bypasses the cooldown", {"cad-13d", "cad-future"} <= retro)
        check("two declines from one session do not suppress", "dec-one-session" in offer)
        check("two declines from two sessions suppress",
              "dec-two-sessions" not in offer and "dec-two-sessions" not in retro)
        check("legacy declines on one date count once", "dec-legacy-same-date" in offer)
        check("legacy declines on two dates suppress", "dec-legacy-two-dates" not in offer)
        check("loose count is NOT-PARSED + parsed", len(loose) == len(notes) + len(rejected))
        for fn in ("bad-yaml.yaml", "bad-dupkey.yaml", "bad-noconf.yaml",
                   "bad-offered-scalar.yaml", "wrong-ext.yml",
                   "bad-impossible-date.yaml", "bad-unhashable-key.yaml"):
            check(f"{fn} is reported, not dropped", fn in rej)
        check("exactly the seven bad files are NOT-PARSED", len(rejected) == 7)
        check("duplicate key named", "duplicate key" in rej.get("bad-dupkey.yaml", ""))
        check("unhashable key named", "unhashable mapping key" in rej.get("bad-unhashable-key.yaml", ""))
        check("_trash is never read", all("trashed" not in fn for fn in loose))
        bu = by["bar-unevaluable"]
        check("non-list observations is BAR-UNEVALUABLE, never offered or moved",
              bu.klass == "BAR-UNEVALUABLE" and "bar-unevaluable" not in offer
              and "bar-unevaluable" not in retro and "bar-unevaluable" not in moved
              and "bar-unevaluable" not in stale)
        bf, bn = by["bar-fails-nonlist"], by["bar-fails-noobs"]
        check("non-list observations at confidence 0.4 is evaluated and moves at 200 days",
              bf.klass == "evaluated" and "bar-fails-nonlist" in moved
              and any("observations is not a list" in w for w in bf.warnings))
        check("missing observations at confidence 0.5 is evaluated and stale at 100 days",
              bn.klass == "evaluated" and "bar-fails-noobs" in stale
              and "bar-fails-noobs" not in moved and "bar-fails-noobs" not in retro)
        bx = by["bar-fails-nonlist-nolastseen"]
        check("non-list observations, bar failing, no last_seen is EXPIRY-UNEVALUABLE and warned "
              "that expiry cannot be evaluated",
              bx.klass == "EXPIRY-UNEVALUABLE"
              and "bar-fails-nonlist-nolastseen" not in moved
              and "bar-fails-nonlist-nolastseen" not in stale
              and any("expiry cannot be evaluated" in w for w in bx.warnings)
              and not any("evaluated as usual" in w for w in bx.warnings))
        br = by["bar-fails-nonlist-retired"]
        check("non-list observations on a retired note is never moved or stale, and the warning "
              "says it is exempt from expiry, not that expiry is evaluated",
              br.klass == "evaluated" and "bar-fails-nonlist-retired" not in moved
              and "bar-fails-nonlist-retired" not in stale
              and "bar-fails-nonlist-retired" not in offer
              and any("exempt from expiry" in w for w in br.warnings)
              and not any("evaluated as usual" in w for w in br.warnings))
        check("missing last_seen is EXPIRY-UNEVALUABLE but still offered",
              by["no-last-seen-eligible"].klass == "EXPIRY-UNEVALUABLE"
              and "no-last-seen-eligible" in offer)
        check("missing last_seen is never moved or stale",
              "no-last-seen-low" not in moved and "no-last-seen-low" not in stale)
        check("179 days does not expire", "exp-179" not in moved)
        check("180 days expires", "exp-180" in moved)
        check("a promoted note is exempt from expiry", "exp-180-promoted" not in moved
              and "exp-180-promoted" not in stale)
        check("confidence 0.29 at 60 days moves early", "exp-early-029-60" in moved)
        check("confidence 0.3 at 60 days does not", "exp-early-030-60" not in moved)
        check("confidence 0.29 at 59 days does not", "exp-early-029-59" not in moved)
        check("89 days is not stale", "stale-89" not in stale)
        check("90 days is stale", "stale-90" in stale)
        check("an eligible note is held from expiry", "exp-eligible-held" not in moved
              and "exp-eligible-held" not in stale and held_by_precedence(by["exp-eligible-held"], today))
        check("last_seen behind newest observation is warned",
              any("older than the newest observation" in w for w in by["lastseen-behind"].warnings))
        su = by["shape-unquoted-inline"]
        check("unquoted dates and inline lists parse: bar met, in cooldown, Retrospective lists it",
              su.klass == "evaluated" and su.eligible() and "shape-unquoted-inline" not in offer
              and "shape-unquoted-inline" in retro and su.last_offered(today) == today - dt.timedelta(days=13))
        check("an unquoted last_seen 181 days back expires", "shape-unquoted-expired" in moved)
        # the CLI paths run end to end on the fixture
        for mode in ("offer", "retrospective", "expired", "stale"):
            buf = io.StringIO()
            check(f"report({mode}) returns 0", report(tmp, today, mode, out=buf) == 0)
            check(f"report({mode}) prints the class line", "NOT-PARSED: 7;" in buf.getvalue()
                  and "BAR-UNEVALUABLE 1 + EXPIRY-UNEVALUABLE 3" in buf.getvalue())
            if mode == "stale":
                check("report(stale) prints the warnings of a stale note",
                      "  bar-fails-noobs.yaml  " in buf.getvalue()
                      and "warning: observations is not a list" in buf.getvalue())
            if mode in ("offer", "retrospective"):
                check(f"report({mode}) lists healthy notes beside the bad files",
                      "bar-conf-090.yaml" in buf.getvalue())
                check(f"report({mode}) names the future-dated entry on its own line",
                      "future-dated promotion_offered" in buf.getvalue()
                      and "  cad-future.yaml  future=" in buf.getvalue())
        check("the scan wrote nothing", _tree_digest(tmp) == before)
    finally:
        shutil.rmtree(tmp, ignore_errors=True)
    if os.path.exists(tmp):
        fails.append(f"temporary directory left behind: {tmp}")
    if fails:
        for f in fails:
            print(f"SELFTEST FAIL: {f}")
        print(f"SELFTEST: {len(fails)} failure(s)")
        return 1
    print("SELFTEST OK: bar, cadence, decline counting, parse classes, expiry and "
          "read-only checks passed; temporary directory removed")
    return 0


def main(argv=None):
    ap = argparse.ArgumentParser(
        description="Read-only eligibility scan of the claudeception note store.")
    g = ap.add_mutually_exclusive_group()
    g.add_argument("--retrospective", action="store_true")
    g.add_argument("--expired", action="store_true")
    g.add_argument("--stale", action="store_true")
    g.add_argument("--selftest", action="store_true")
    ap.add_argument("--store", default=os.path.join(
        os.path.dirname(os.path.abspath(__file__)), os.pardir, "memory", "tentative"))
    ap.add_argument("--today", type=dt.date.fromisoformat, default=dt.date.today())
    a = ap.parse_args(argv)
    if a.selftest:
        return _selftest()
    mode = ("retrospective" if a.retrospective else "expired" if a.expired
            else "stale" if a.stale else "offer")
    return report(os.path.normpath(a.store), a.today, mode)


if __name__ == "__main__":
    sys.exit(main())
