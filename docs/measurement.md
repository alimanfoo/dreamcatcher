# Measurement

This page holds the latest measurement of _dreamcatcher_ against
[the standard](standard.md). [The release checklist](releasing.md)
replaces it before each major or minor release. Earlier measurements are
in Git history.

Measured on 2026-12-16 at `b280369e`, for the v11.0.0 release
preparation. The review covers the pull requests merged since v10.1.0:
the campaign of eight triaged changes (#978) and the pull requests that
it merged, #979 to #982, #984 to #986 and #989. No Dependabot update
merged in this interval. The consistency review and the pass over open
issues ran beside this measurement.

## Results

| Criterion                  | Measured                                                                 | Status | Issue |
| -------------------------- | ------------------------------------------------------------------------ | ------ | ----- |
| Cohesive modules           | 0 reviewed modules without one nameable responsibility                   | met    |       |
| Focused functions          | 0 reviewed functions without one nameable job                            | met    |       |
| No unused exports          | 29 public definitions without a direct named importer                    | met    |       |
| One way                    | No fact derived twice; the conversation branch of the request check went | met    |       |
| No suppressions            | 0 `noqa`, 0 `type: ignore`, 3 platform pragmas                           | met    |       |
| True names                 | 1 predicate named as a derivation, renamed                               | met    |       |
| One vocabulary             | 3 disagreements and 2 replaced-word uses found and fixed                 | met    |       |
| True documents             | 2 architecture statements and the contract's scope corrected             | met    |       |
| Docs by purpose            | Tutorials, task guides, references and explanations remain separate      | met    |       |
| Versioned contract         | State format 10, new and documented; contract version 2, unchanged       | met    |       |
| Machine-checked rules      | The 11 import-linter contracts remain; every hook passes                 | met    |       |
| Fast readable tests        | 58.31 seconds, 1,593 tests passed, 100% statement and branch coverage    | met    |       |
| Current tracker            | 9 open issues read; 1 rewritten, none closed                             | met    |       |
| Reviewed changes           | 9 of 9 merged pull requests answer every definition-of-done question     | met    |       |
| Rules not cases            | 12 ledger entries, none added                                            | met    |       |
| Invariants by construction | 74 nullable class fields; the application-time fallbacks are gone        | met    |       |
| Few concepts               | No concept added; the Dusk theme is a theme, not a concept               | met    |       |
| Symmetry                   | No operation added for one kind of agent work alone                      | met    |       |

## Deferred work and previous findings

The v10.0.0 and v10.1.0 measurements left #947, the round input's
`finished_turn`, #948, the label application time that two places
defended against, and #968, replaced words in test names. The #976
campaign closed all three.

Open issues in this interval:

- The open issues are #32, #492, #762, #844, #901, #946, #963, #983 and
  #987. The 2026-12-16 triage closed #917, #944, #959 and #967 as not
  planned, and the #976 campaign closed #947, #948, #952, #968, #974,
  #975, #977 and #988.
- #762 called a _dreamcatcher_ instance "a local installation" and now
  says "a dreamcatcher instance".
- #983, a theme change in one tab breaking another tab's motifs, and
  #987, a campaign waiting on the user that does not stand out, are new
  and await the product owner's triage.
- #946 waits on Zensical, and #32 on a pytest-cov release after 7.1.0,
  which has not come.

## Notes

- **Cohesive modules, Focused functions.** Eight Python modules changed.
  `agent_work.py` grew to 580 lines with the two record shapes and the
  two dispatch requests, which belong to its one responsibility, agent
  work's persisted state. The largest modules are otherwise as at
  v10.1.0: `github.py` (1,019 lines), `agent_rounds.py` (789),
  `status/agent_work.py` (577) and `scheduler/tick.py` (567). The
  longest function is still `_build_cli_parser` (197 lines), which reads
  as the list of commands, and `Scheduler.tick` is 96 lines.
  `create_agent_work` is 52 lines, building one of the two record shapes
  for the request it is given.
- **No unused exports, One way.** The inventory fell from 31 to 29.
  `CampaignRoute` and `ConversationRoute` gained importers when the
  request check began to narrow by route, `AgentWorkRecord` became a
  union that other modules import, and `ConversationWorkRecord`, a
  document model, joined the list. The request check no longer derives
  "no application time" for a conversation in one place and filters it
  out in another.
- **No suppressions, Machine-checked rules.** The three coverage pragmas
  remain at `teardown.py:20`, `teardown.py:110` and `commands.py:270`,
  all platform arms. #989 runs CI on pull requests into every branch,
  with macOS kept for `main`, so a campaign's sub-issue pull requests
  are now checked before the lead merges them. The import contracts and
  every hook pass.
- **True names.** This is the criterion's first measurement. A scan of
  every boolean field and every function returning a boolean under
  `src/` and `tests/` found one predicate named as a derivation,
  `derive_agent_work_fault`, now `is_agent_work_in_fault`, as `git.py`
  names its predicates. The other functions it listed are commands that
  report whether they acted, which the conventions name with a verb.
  Review read the names that this interval added or changed, and found
  none that break the conventions.
- **One vocabulary, True documents.** The consistency review found two
  test docstrings that still gave `round` the meaning of
  `finished_turn`, and the architecture describing `DispatchRoute` as
  the class the routes specialise when it is now their union; all three
  are fixed. Two test docstrings and a fixture's docstring said "a run"
  for a daemon run, and the recordings of an errored round were named
  `failed-round`; they now say "a daemon run" and are named
  `errored-round`. The architecture said that only pull request work
  records a base branch, while every record carries one, empty for the
  default branch that a conversation always uses; it now says so. The
  review also noted that the round input's `finished_turn` changed for
  custom campaign skills while the contract version stayed at 2. The
  contract governs what a skill tells the agent, not the round input's
  fields, and the compatibility page now says so.
- **Versioned contract.** State format 10 is new: work records take one
  of two shapes by kind, and the campaign round input names `round`.
  [Upgrade from v10 to v11.0.0](compatibility.md#upgrade-from-v10-to-v1100)
  says what the user must do, and the changelog's **Breaking** entry
  points there. The agent contract stays at version 2.
- **Fast readable tests.** The default suite passed with 1,593 tests,
  one platform-only skip, and 100% statement and branch coverage, in
  58.31 seconds. The laptop was loaded during the measurement: two
  earlier runs took 65 seconds, and the v10.1.0 suite, measured at 44.94
  seconds for its release, took 74.01 seconds beside them. The test
  names added or changed in this interval each name a behaviour, and
  #968 renamed the ones that used replaced words.
- **Reviewed changes.** #978 merged into the default branch, and the
  eight pull requests that it carries merged into its campaign branch.
  All nine explain the change, link their issue and answer every
  definition-of-done question.
- **Rules not cases.** The ledger keeps its twelve entries. The
  conditionals added choose by the kind of request or record, and the
  template and stylesheet choose by theme, each a rule.
- **Invariants by construction.** The work record's application time is
  now present exactly for pull request work, so the two fallbacks for a
  missing time are gone, and the nullable-field inventory fell from 75
  to 74.
- **Few concepts, Symmetry.** No concept was added. Dusk is a third web
  theme beside Matrix and Nature. The record shapes differ by kind where
  the concepts page names the difference: a conversation's label is a
  switch, not a request.

## Method

- `tools/measure_source.py` supplies physical module and function line
  counts; review assesses responsibility rather than imposing a limit.
- An AST pass over `src/` counted public top-level definitions without a
  direct named importer and class fields whose annotation admits `None`.
  The same pass over v10.1.0 reproduced its 31 and 75.
- An AST pass over `src/` and `tests/` listed every boolean field and
  every function returning a boolean whose name does not ask a question,
  for review against the naming conventions.
- The consistency review read the changes since v10.1.0 against the
  enduring documents, the user documentation and the output a user sees.
- A search for each word that a "Replaces:" line names covered the
  source, the documents, the repository's skills, the tests and every
  open issue.
- Test results establish local coverage, timing and rendered behaviour.
  PR descriptions establish the definition-of-done record, and current
  issue bodies establish the state of the tracker.
