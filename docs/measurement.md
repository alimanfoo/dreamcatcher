# Measurement

This page holds the latest measurement of _dreamcatcher_ against
[the standard](standard.md). [The release checklist](releasing.md)
replaces it before each major or minor release. Earlier measurements are
in Git history.

Measured on 2026-12-01 at `b36bf070`, for the v10.1.0 release
preparation. The review covers the pull requests merged since v10.0.0,
the last measured release: the guide to restarting a closed campaign
(#951), and the campaign of nine triaged changes (#954) with the pull
requests that it merged, #956 to #958, #960 to #962 and #964 to #966. No
Dependabot update merged in this interval. The consistency review and
the pass over open issues ran beside this measurement.

## Results

| Criterion                  | Measured                                                               | Status  | Issue |
| -------------------------- | ---------------------------------------------------------------------- | ------- | ----- |
| Cohesive modules           | 0 reviewed modules without one nameable responsibility                 | met     |       |
| Focused functions          | 0 reviewed functions without one nameable job                          | met     |       |
| No unused exports          | 31 public definitions without a direct named importer, as at v10.0.0   | met     |       |
| One way                    | The start instruction now has one home; no derivation added            | met     |       |
| No suppressions            | 0 `noqa`, 0 `type: ignore`, 3 platform pragmas                         | met     |       |
| True names                 | Criterion added after this measurement                                 | pending |       |
| One vocabulary             | 1 disagreement found and fixed; replaced words remain in test names    | not met | #968  |
| True documents             | 1 architecture statement corrected                                     | met     |       |
| Docs by purpose            | Tutorials, task guides, references and explanations remain separate    | met     |       |
| Versioned contract         | State format 9 and contract version 2, both unchanged                  | met     |       |
| Machine-checked rules      | The 11 import-linter contracts remain; the link hook reads every file  | met     |       |
| Fast readable tests        | 44.94 seconds, 1,584 tests passed, 100% statement and branch coverage  | met     |       |
| Current tracker            | 15 open issues read; 4 rewritten, none closed                          | met     |       |
| Reviewed changes           | 11 of 11 merged pull requests answer every definition-of-done question | met     |       |
| Rules not cases            | 12 ledger entries, none added                                          | met     |       |
| Invariants by construction | 75 nullable class fields; 2 fallbacks for a missing application time   | not met | #948  |
| Few concepts               | No concept added; "turn" moved from an ambiguous term to a definition  | met     |       |
| Symmetry                   | No operation added for one kind of agent work alone                    | met     |       |

## Deferred work and previous findings

The v9.6.0 measurement filed #870, the calm field's other names in code
and tests. #958 closed it, and also replaced "gutter" with "side
margin".

Issue #896, one home for the instruction that starts each kind of agent
work, closed with #961: `init` no longer gives that instruction, and the
status report's guidance for an empty section is its one home.

Two issues remain open from the v10.0.0 measurement: #947, the round
input's `finished_turn`, and #948, the label application time that two
places defend against.

Open issues in this interval:

- The open issues are #32, #492, #762, #844, #901, #917, #944, #946,
  #947, #948, #952, #959, #963, #967 and #968. #856, #857, #870, #882,
  #896, #902, #911, #914 and #955 closed with the campaign that
  implemented them.
- #947 now quotes the concepts page's new definition of a turn. #492
  names `read_pull_request_post_cursor`. #901 no longer waits for #900,
  which merged. #963 gives the stories' size after #902 split their
  paragraphs.
- #952, a manual switch between Nature's light and dark pages, and #963,
  pruning the stories, are new. The campaign's reviews filed #959 and
  #967, two limits of the new link hook.
- This measurement and the consistency review filed #968.
- #917, #944, #946, #947, #948, #952, #959, #967 and #968 await the
  product owner's triage, which this pass does not replace.

## Notes

- **Cohesive modules, Focused functions.** Two source modules changed.
  `repository_setup.py` fell to 184 lines with the start instruction
  gone, and `prompts.py` is 277 lines. The largest modules are as at
  v10.0.0: `github.py` (1,019 lines), `agent_rounds.py` (789),
  `status/agent_work.py` (577) and `scheduler/tick.py` (567). The
  longest function is still `_build_cli_parser` (197 lines), which reads
  as the list of commands, and `Scheduler.tick` is 96 lines.
- **No unused exports, One way.** No public class or function was added
  or removed, so the inventory stays at 31. #961 removed the second copy
  of the instruction for starting each kind of work, with the `if` chain
  that chose it.
- **No suppressions, Machine-checked rules.** The three coverage pragmas
  remain at `teardown.py:20`, `teardown.py:110` and `commands.py:270`,
  all platform arms. #956 made the link hook check every tracked
  Markdown file on every commit, through
  `tools/validate_markdown_links.mjs`, and gave `specs/AGENTS.md` the
  rule that a specification links only within its own folder. The import
  contracts and every hook pass.
- **One vocabulary, True documents.** The consistency review found one
  disagreement, which predates v10.0.0: the status report and the home
  view called the count of working agents `running_agents`, and the
  architecture said "running agents", where the concepts page and the
  stories say "working agent". The field is now `working_agents` and the
  architecture agrees. A search for each replaced word found `src/`,
  `docs/` and the repository's skills clean, apart from `finished_turn`
  (#947). One test docstring said "harness recipe" and is fixed. About
  thirty test names, one test constant and three comments still say
  "took its turn", "wound up", "carried on", a "failed" round or a bare
  "run" for their concepts, and #968 tracks them. The earlier
  measurements did not search the tests. Every use of "turn" in the
  source and the documents fits the definition that #965 gave it.
- **Versioned contract.** Nothing changed the state format or the agent
  contract. #966 reworded the round prompts without changing what the
  contract asks of a skill.
- **Fast readable tests.** The default suite passed with 1,584 tests,
  one platform-only skip, and 100% statement and branch coverage, in
  44.94 seconds. The test names added or changed since v10.0.0 each name
  a behaviour.
- **Reviewed changes.** #951 and #954 merged into the default branch,
  and the nine pull requests that #954 carries merged into its campaign
  branch. All eleven explain the change, link their issue and answer
  every definition-of-done question.
- **Rules not cases.** The ledger keeps its twelve entries. The one
  conditional added, in `_report_next_steps`, prints "Next:" when there
  are steps to list.
- **Invariants by construction.** No class field changed, so the
  nullable-field inventory stays at 75, and the two fallbacks that #948
  names remain.
- **Few concepts, Symmetry.** #965 defined "turn" beside the agent round
  and removed the "Ambiguous terms" section, since both harnesses now
  use the word as the definition does. No concept was added. No change
  in this interval gave one kind of agent work an operation that another
  lacks.

## Method

- `tools/measure_source.py` supplies physical module and function line
  counts; review assesses responsibility rather than imposing a limit.
- The source changed in two Python modules since v10.0.0, with no class,
  function or field added or removed, so the AST inventories of public
  definitions and nullable class fields carry over from v10.0.0.
- The consistency review read the changes since v10.0.0 against the
  enduring documents, the user documentation and the output a user sees.
- A search for each word that a "Replaces:" line names covered the
  source, the documents, the repository's skills, the tests and every
  open issue.
- Test results establish local coverage, timing and rendered behaviour.
  PR descriptions establish the definition-of-done record, and current
  issue bodies establish the state of the tracker.
