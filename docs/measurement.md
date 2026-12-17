# Measurement

This page holds the latest measurement of _dreamcatcher_ against
[the standard](standard.md). [The release checklist](releasing.md)
replaces it before each major or minor release. Earlier measurements are
in Git history.

Measured on 2026-12-17 at `ba8a95a2`, for the v11.1.0 release
preparation. The review covers the one pull request merged since
v11.0.0, #992, which gave every list of agent work one layout. No
Dependabot update merged in this interval. The consistency review and
the pass over open issues ran beside this measurement.

## Results

| Criterion                  | Measured                                                                | Status | Issue |
| -------------------------- | ----------------------------------------------------------------------- | ------ | ----- |
| Cohesive modules           | 0 reviewed modules without one nameable responsibility                  | met    |       |
| Focused functions          | 0 reviewed functions without one nameable job                           | met    |       |
| No unused exports          | 30 public definitions without a direct named importer                   | met    |       |
| One way                    | The ended count's words now have one home for the web and the terminal  | met    |       |
| No suppressions            | 0 `noqa`, 0 `type: ignore`, 3 platform pragmas                          | met    |       |
| True names                 | 2 names that misdescribed what they hold, renamed                       | met    |       |
| One vocabulary             | 1 undefined term and 2 replaced-word uses found and fixed               | met    |       |
| True documents             | 1 architecture statement and 1 how-to sentence corrected                | met    |       |
| Docs by purpose            | Tutorials, task guides, references and explanations remain separate     | met    |       |
| Versioned contract         | State format 10 and contract version 2, both unchanged                  | met    |       |
| Machine-checked rules      | The 11 import-linter contracts remain; every hook passes                | met    |       |
| Fast readable tests        | 41.79 seconds, 1,595 tests passed, 100% statement and branch coverage   | met    |       |
| Current tracker            | 9 open issues read; none rewritten, none closed                         | met    |       |
| Reviewed changes           | 1 of 1 merged pull requests answers every definition-of-done question   | met    |       |
| Rules not cases            | 12 ledger entries, none added                                           | met    |       |
| Invariants by construction | 72 nullable class fields                                                | met    |       |
| Few concepts               | No concept added; take-up order is defined beside attention order       | met    |       |
| Symmetry                   | Every kind's list takes the same layout; campaigns add their sub-issues | met    |       |

## Deferred work and previous findings

The v11.0.0 measurement left no shortfall. #991, which #992 implemented,
was filed and triaged after that measurement.

Open issues in this interval:

- The open issues are #32, #492, #762, #844, #901, #946, #963, #983 and
  #987, the same as at v11.0.0. #991 closed with #992.
- None names a concept by a replaced word. #963 gives the stories' size
  as "about 1,380 lines"; they are 1,396 lines, which the estimate still
  covers.
- #983 and #987 still await the product owner's triage. #946 waits on
  Zensical, and #32 on a pytest-cov release after 7.1.0, which has not
  come.

## Notes

- **Cohesive modules, Focused functions.** Five Python modules changed.
  `status/report.py` grew to 609 lines with the request order and the
  campaign overview, both part of its one responsibility, the status
  report. The largest modules are otherwise as at v11.0.0: `github.py`
  (1,019 lines) and `agent_rounds.py` (789). The longest function is
  still `_build_cli_parser` (197 lines), which reads as the list of
  commands. `describe_campaign_children` is 56 lines, building the
  campaign overview's groups from the report's own lists.
- **No unused exports, One way.** The inventory rose from 29 to 30.
  `CampaignChildOverview` is the return type of a status report method,
  part of the interface the architecture names, and `WebAgentWorkList`
  is the view model that the shared work-list template consumes.
  `describe_ended_work_count` now gives the web and the terminal one
  wording for the ended count, where the web said only "N ended".
- **No suppressions, Machine-checked rules.** The three coverage pragmas
  remain at `teardown.py:20`, `teardown.py:110` and `commands.py:270`,
  all platform arms. The import contracts and every hook pass.
- **True names.** The scan of boolean fields and functions returning a
  boolean found nothing new. Review of the names #992 added found two
  that misdescribed what they hold. `CampaignChildStatuses` held an
  overview of five groups, and is now `CampaignChildOverview`, as the
  web's `WebCampaignChildOverview` is named. `CampaignChildStatus`,
  under a field named `plain`, held only the sub-issues with neither an
  assignment nor a request, and is now `UnrequestedSubIssue` under
  `unrequested`.
- **One vocabulary, True documents.** The consistency review found that
  #992 used "take-up order" in the stories, the architecture and a
  docstring without defining it, and removed the concepts page's
  sentence about request order. The concepts page now defines take-up
  order beside attention order, and the `status` command's help and the
  command reference say "take-up order" where they said "dispatch
  order", which nothing defined. The architecture still described the
  campaign status as an entry for each sub-issue, and the campaign
  how-to still described each sub-issue beside its assignment or
  requests; both now describe the groups. Two test comments called the
  available request "waiting" and now say "available". Invented
  sub-issue titles and posts in the tests say "Stage", which the
  concepts page replaces with "sub-issue"; they stand for text a user
  writes on GitHub, not _dreamcatcher_'s own words, so they stay.
- **Versioned contract.** Nothing changed the state format or the agent
  contract. The campaign round input keeps the parent's order.
- **Fast readable tests.** The default suite passed with 1,595 tests,
  one platform-only skip, and 100% statement and branch coverage, in
  41.79 seconds. The tests #992 added name the behaviour they show, such
  as `test_requests_follow_take_up_order`.
- **Reviewed changes.** #992 explains the change, links #991 and answers
  every definition-of-done question.
- **Rules not cases.** The ledger keeps its twelve entries. The
  conditionals added apply the take-up order's rules: available first,
  each blocked request after its listed blockers, and the oldest next in
  a cycle.
- **Invariants by construction.** The inventory fell from 74 to 72: the
  campaign sub-issue entry no longer carries an optional assignment,
  because the overview's groups hold the assignments instead.
- **Few concepts, Symmetry.** No concept was added. Take-up order is an
  order over requests, as attention order is over active work. Every
  kind of agent work takes the same layout, and a campaign's sub-issue
  list takes it too, adding only the sub-issues that nothing has asked
  for.

## Method

- `tools/measure_source.py` supplies physical module and function line
  counts; review assesses responsibility rather than imposing a limit.
- An AST pass over `src/` counted public top-level definitions without a
  direct named importer and class fields whose annotation admits `None`,
  as at v11.0.0.
- An AST pass over `src/` and `tests/` listed every boolean field and
  every function returning a boolean whose name does not ask a question,
  and review read every name the interval added.
- The consistency review read the changes since v11.0.0 against the
  enduring documents, the user documentation and the output a user sees.
- A search for each word that a "Replaces:" line names covered the
  source, the documents, the repository's skills, the tests and every
  open issue.
- Test results establish local coverage, timing and rendered behaviour.
  PR descriptions establish the definition-of-done record, and current
  issue bodies establish the state of the tracker.
