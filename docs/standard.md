# Engineering standard

This document says what _dreamcatcher_ holds itself to. It is the fourth
enduring document, beside [the semantics page](semantics.md), which
fixes the words, [the architecture](architecture.md), which fixes the
boundaries, and [the user stories](stories.md), which fix what the user
does and sees. This document says how good the result has to be, and how
we tell.

Every pull request is reviewed against it. Every release remeasures
against it. Where the code falls short, the shortfall is an issue with a
number, not a matter of taste.

The standard governs the code and its documentation. The repository's
infrastructure, such as its workflows, its dependency updates and its
packaging, is held in place by its own checks, and each check is
explained where it is configured.

## The aim

_dreamcatcher_ aims to be as simple, clear, consistent and elegant as
the finest open source projects. Those four words carry a precise
meaning here.

- **Simple** means there is no more of it than the job needs. Each part
  is small enough to hold in mind, and each thing is done one way.
- **Clear** means a reader who knows the domain can find the code for a
  concept from its name, read it in one sitting, and be told nothing
  twice.
- **Consistent** means the same idea looks the same everywhere it
  appears, and every rule we state is one a reader can check.
- **Elegant** means special cases dissolve into general rules, so that
  nothing in the code is arbitrary and nothing could be taken away.

The rest of this document turns each word into criteria that can be
measured.

## Exemplars

The standard is not invented from nothing. Five projects set it, one
dimension each. For each we name the property we take from it, verified
by reading the project, so that a criterion below can be traced to a
project that has met it.

- **pre-commit.** A Python command that shells out, with no source file
  over 600 lines, full coverage enforced, and five runtime dependencies.
  It sets the bar for module cohesion and dependencies.
- **Trio.** Seven concepts that compose, a design document that states
  ranked principles and says what the project will not do, and naming
  rules written beside the ambiguity each prevents. It sets the bar for
  elegance, for vocabulary and for the enduring documents. Its design
  document has also gone stale in places, which is why each release
  reads ours against the code.
- **attrs and structlog.** A page that says why, a changelog with a
  written rule for what earns an entry, and a compatibility statement a
  reader can find. They set the bar for release practice.
- **Click and Flask.** Click's documentation is organised by what the
  reader is trying to do and says so. Flask separates protocol-free
  logic from I/O. They set the bar for the shape of the documentation
  and for the web layer. Neither keeps its modules small.
- **SQLite.** A versioned file format, a compatibility promise phrased
  as intent, and a published account of how the project is tested. It
  sets the bar for the state format and the contract. We borrow its
  forms, not its promises.

pre-commit and Trio are primary. Between them they cover structure,
clarity and elegance, which is where the greatest distance lies.

## Criteria

Each criterion has a **measure**, which says what number or fact we
read; a **bar**, which says what value passes; and a **check**, which
says what enforces it. The check is a machine where a machine can tell
cheaply and without false alarms, and a reviewer everywhere else. Review
is a check in its own right, not a gap waiting for a tool. A mechanical
check is code, so it meets this standard like any other code, and it
earns its place only when a criterion has failed in review more than
once and the check would be small and exact. Adding checks is not
progress towards the standard. Meeting the criteria is.

### Simplicity

**Cohesive modules.** Modules are cohesive.

- Measure: modules for which review cannot name the one responsibility
  they own, read largest first.
- Bar: zero. A module is split where a clean boundary gives each part a
  responsibility of its own, never to meet a line count.
- Check: review, ordered by the line counts the release measurement
  reports and focused on any module a change grows.

**Focused functions.** Functions do one thing.

- Measure: functions for which review cannot name the one job they do,
  read longest first.
- Bar: zero. A function is split where a clean seam gives each part a
  job of its own, never to meet a line count. A long function that reads
  as the steps the architecture or the semantics page lists, such as the
  scheduler tick, stays whole.
- Check: review, ordered by the line counts the release measurement
  reports and focused on any function a change grows.

**No unused exports.** Exports are used.

- Measure: top-level names without a leading underscore that no other
  module under `src` imports.
- Bar: every such name is a document model, a view model a template
  consumes, or part of an interface the architecture names. Nothing is
  public because a test wanted it.
- Check: review.

**One way.** Each thing is done one way.

- Measure: places where two functions derive the same fact.
- Bar: one. A fact derived in `status` is not derived again in `tui` or
  `web`, and a word chosen in one presentation is the word in the other.
- Check: review, guided by the consistency review skill.

**No suppressions.** Nothing is suppressed.

- Measure: `noqa`, `type: ignore` and `pragma: no cover` markers under
  `src`.
- Bar: zero of the first two. A coverage pragma marks a
  platform-specific arm and nothing else.
- Check: the lint hooks and the coverage gate, already in place.

### Clarity

**True names.** Each name in the code follows the
[naming conventions](https://github.com/alimanfoo/dreamcatcher/blob/main/AGENTS.md#naming-conventions).

- Measure: names in `src/` and `tests/` that break the conventions.
- Bar: zero.
- Check: review.

**One vocabulary.**

- Measure: disagreements the consistency review reports between two
  claims about one concept, in code, output, documents and the issue
  tracker.
- Bar: zero.
- Check: the consistency review, run before each release and on any pull
  request that names a concept.

**True documents.** The enduring documents are true.

- Measure: statements in the semantics page, architecture, stories and
  this document that the code contradicts.
- Bar: zero. A pull request that moves the code past one of them
  corrects it in the same change and says so.
- Check: review, plus the import contracts under the _Machine-checked
  rules_ criterion for the architecture's structural claims.

**Docs by purpose.** Documentation is organised by purpose.

- Measure: whether a reader can install, configure, run and consult a
  command reference without reading how the scheduler thinks.
- Bar: four kinds of page, kept apart: a tutorial that takes an issue to
  a pull request ready for review, how-to pages for each task, a
  reference for every command and setting, and explanation for the
  design. The README is a short entrance to user documentation and
  contributor guidance. User-facing pages do not link to developer
  design documents.
- Check: review of the documentation map that `uncoded` maintains.

**Versioned contract.** Formats and contracts are versioned.

- Measure: whether the state format and the agent-facing contract each
  carry a version and a [compatibility statement](compatibility.md).
- Bar: each does. _dreamcatcher_ reads and writes only its own
  state-format directory, apart from the daemon lock and the
  `.gitignore` that every format shares, and ignores other format
  directories. A breaking change to the state format or agent-facing
  contract receives a new version and a changelog entry saying what the
  user must do.
- Check: review.

### Consistency

**Machine-checked rules.** A structural rule that review keeps missing
is checked by a machine.

- Measure: rules in the architecture that have failed review more than
  once, that a small and exact check could enforce, and that no machine
  checks.
- Bar: zero. The import boundaries for `subprocess`, Rich and Flask, the
  dependency direction between modules, and the names that presentation
  must not use to rediscover what status derives, are the five checked
  today. Review checks every other rule in the architecture until it
  fails more than once.
- Check: ruff's subprocess rule, the import-linter contracts in
  `pyproject.toml` for the first-party, Rich and Flask dependency
  direction, and a commit hook that keeps presentation from naming what
  status derives.

**Fast readable tests.** The suite is fast and speaks the user's
language.

- Measure: wall-clock time of the default run, and test names.
- Bar: under 60 seconds on a laptop, at full branch coverage. Every test
  is named for a behaviour a user could recognise, not a function it
  calls.
- Check: CI reports the time; review reads the names.

**Current tracker.** The tracker is current.

- Measure: open issues that name a concept by a word the semantics page
  does not use for it, or that ask for work already done.
- Bar: zero.
- Check: bring the open issues up to date before each release.

**Reviewed changes.** Every change is reviewed against this standard.

- Measure: pull requests merged since the previous major or minor
  release that explain what they change and why, link any relevant issue
  or spec, and answer the definition of done below.
- Bar: all of them, apart from the dependency updates that Dependabot
  raises.
- Check: review, which reads the answers before the pull request merges.

### Elegance

These criteria rest more on review than the others, and an objection
under them must name the question that fails and show the evidence.
Elegance is not a word for "I would have done it differently".

**Rules not cases.**

- Measure: conditionals whose condition names a particular situation
  rather than applies a general rule, and the ledger in
  `docs/special-cases.md` that lists each one with its cause.
- Bar: every such conditional is on the ledger, and every entry has an
  external cause, such as a GitHub quirk or a Windows behaviour. Nothing
  on the ledger exists because of a choice this project made.
- Check: review, asking of each new branch whether it would go if a rule
  were stated more generally.

**Invariants by construction.**

- Measure: branches, raises and asserts that defend against a state the
  types could have made unrepresentable, such as two optional fields
  that must be both present or both absent.
- Bar: zero. Where two facts must agree, one type carries both, as the
  round ending classes carry outcome, time and exit status together.
- Check: review, and a count that each release measurement records.

**Few concepts.**

- Measure: the change to the semantics page in each pull request,
  against the case its spec makes.
- Bar: a feature adds a concept only when the spec shows that the
  existing concepts cannot compose to it. Removing a concept needs no
  case.
- Check: review, through the _Defined words_ question of the definition
  of done. A spec arrives in a pull request like any other change.

**Symmetry.**

- Measure: for concepts the semantics page treats as parallel, such as
  the two kinds of agent work, the operations that exist for one kind
  and not the other, or exist twice.
- Bar: parallel concepts have parallel operations with parallel names,
  and share code where the semantics page says they are the same. An
  asymmetry stands only where the semantics page names the difference.
- Check: review, reading the namespace map.

## Definition of done

A pull request is done when its author can say yes to each of these.

- **Explained.** It explains what it changes and why, and links any
  relevant issue or spec.
- **Checks pass.** The tests and every required check pass, and none is
  suppressed or bypassed. Documentation-only changes run the relevant
  documentation checks locally and rely on CI for the test suite.
- **Small and used.** Everything it adds meets the _Cohesive modules_
  and _Focused functions_ criteria, and nothing it exports is without a
  caller.
- **Defined words.** Every word it introduces is in the semantics page,
  or the page grew in the same change. A concept it adds to the
  semantics page comes with a spec that shows the existing concepts
  cannot compose to it.
- **Documents still true.** Any enduring document it makes false, it
  corrects.
- **Replaced things removed.** It removes what it replaces.
- **Conditionals are rules.** Every conditional it adds applies a rule,
  or is on the ledger with its external cause.

## Exceptions

A criterion may be waived for one place, never in general. The waiver is
written where the check will read it: in the check's own configuration
for _Machine-checked rules_, a pragma with its reason for _No
suppressions_, and an entry on the ledger for _Rules not cases_. A
waiver with no reason a reader can find is a violation.

## Measurement

Before each major or minor release,
[the release checklist](releasing.md) runs the consistency review,
brings the open issues up to date and measures every criterion, reading
the four enduring documents against the code.
[The measurement](measurement.md) holds the latest results, and a phase
plans its work from them. Each shortfall is an issue, and none holds a
release back.
