# Measurement

This page holds the latest measurement of _dreamcatcher_ against
[the standard](standard.md). [The release checklist](releasing.md)
replaces it before each major or minor release. Earlier measurements are
in Git history.

Measured on 2026-12-18 at `7c93b6ed`, for the v11.2.0 release
preparation. The review covers the pull requests merged since v11.1.0,
which are #995, installing dream and scena from the `alimanfoo`
marketplace, and the Dependabot updates #970 to #972, which bump
development tools and workflow actions only. The consistency review and
the pass over open issues ran beside this measurement.

## Results

| Criterion                  | Measured                                                                                                                                            | Status | Issue |
| -------------------------- | --------------------------------------------------------------------------------------------------------------------------------------------------- | ------ | ----- |
| Cohesive modules           | 0 reviewed modules without one nameable responsibility                                                                                              | met    |       |
| Focused functions          | 0 reviewed functions without one nameable job                                                                                                       | met    |       |
| No unused exports          | 34 public top-level names without a direct named importer (v11.1.0 recorded 30, counting only functions and classes; 34 by this method), none added | met    |       |
| One way                    | Both harness adapters install a list of plugins the same way                                                                                        | met    |       |
| No suppressions            | 0 `noqa`, 0 `type: ignore`, 3 platform pragmas                                                                                                      | met    |       |
| True names                 | 0 names that misdescribe what they hold                                                                                                             | met    |       |
| One vocabulary             | 0 undefined terms and 0 replaced-word uses found                                                                                                    | met    |       |
| True documents             | Every page that says what `init` installs names both plugins                                                                                        | met    |       |
| Docs by purpose            | Tutorials, task guides, references and explanations remain separate                                                                                 | met    |       |
| Versioned contract         | State format 10 and contract version 2, both unchanged                                                                                              | met    |       |
| Machine-checked rules      | The 11 import-linter contracts remain; every hook passes                                                                                            | met    |       |
| Fast readable tests        | 44.06 seconds, 1,595 tests passed, 100% statement and branch coverage                                                                               | met    |       |
| Current tracker            | 10 open issues read; none rewritten, none closed                                                                                                    | met    |       |
| Reviewed changes           | 1 of 1 non-Dependabot pull requests answers every definition-of-done item                                                                           | met    |       |
| Rules not cases            | 12 ledger entries, none added                                                                                                                       | met    |       |
| Invariants by construction | 72 nullable class fields                                                                                                                            | met    |       |
| Few concepts               | No concept added                                                                                                                                    | met    |       |
| Symmetry                   | Claude Code and Codex get the same marketplace and the same two plugins                                                                             | met    |       |

## Deferred work and previous findings

The v11.1.0 measurement left no shortfall.

Open issues in this interval:

- The open issues are #32, #492, #762, #844, #901, #946, #963, #983,
  #987 and #994. #994 is new since v11.1.0; none closed.
- None names a concept by a replaced word. #963 gives the stories' size
  as "about 1,380 lines"; they are 1,396 lines, which the estimate still
  covers. #901 gives `AGENTS.md` as about 430 lines, which it is.
- #983, #987 and #994 await the product owner's triage. #946 waits on
  Zensical, and #32 on a pytest-cov release after 7.1.0, which has not
  come.

## Notes

- **Cohesive modules, Focused functions.** Five Python modules changed,
  each by a few lines: the harness adapter interface, both adapters,
  repository setup and the command-line help. The largest modules and
  the longest function are as at v11.1.0: `github.py` (1,019 lines),
  `agent_rounds.py` (789) and `_build_cli_parser` (197 lines).
- **No unused exports, One way.** This measurement counts constants and
  type aliases as well as functions and classes, as the standard's
  measure asks, so it finds 34 names where v11.1.0 recorded 30. The same
  count at the v11.1.0 tag is also 34, and #995 added no public name.
  The four that the earlier count left out still meet the bar:
  `agent_work.AgentWorkRecord` and `github.PullRequestCheck` are type
  aliases over document models and GitHub projections,
  `issue_conversations.NO_REPLY` is the reply the architecture names,
  and `state.STATE_FORMAT_VERSION` is the version that `AGENTS.md`
  names. `build_plugin_installation` now takes a sequence of plugins,
  and each adapter builds one `marketplace add` and one install per
  plugin, so a harness gains a plugin in one place.
- **No suppressions, Machine-checked rules.** The three coverage pragmas
  remain at `teardown.py:20`, `teardown.py:110` and `commands.py:270`,
  all platform arms. The import contracts and every hook pass, with the
  hook and tool versions the Dependabot updates set.
- **True names.** #995 renamed `_DREAM_MARKETPLACE` and `_DREAM_PLUGIN`
  to `_MARKETPLACE` and `_PLUGINS`, since they now name the hub and both
  plugins, and `plugin` to `plugins` in the adapters. It added no
  boolean.
- **One vocabulary, True documents.** The consistency review read #995
  against the enduring documents, the user documentation and the output
  a user sees. The architecture, the stories, the command reference, the
  tutorial, configure, `about` and `init`'s help all say that `init`
  installs dream and scena, and its progress line names both. "Scena"
  and "marketplace" name things outside _dreamcatcher_, as "Claude Code"
  does, so the concepts page needs neither. The historical v9 to v10
  upgrade note on the compatibility page, and the campaign how-to's
  "existing configuration and plugin installation", still read true.
- **Versioned contract.** Nothing changed the state format or the agent
  contract.
- **Fast readable tests.** The default suite passed with 1,595 tests,
  one platform-only skip, and 100% statement and branch coverage, in
  44.06 seconds. The adapters' renamed tests say each plugin installs,
  such as `test_each_plugin_installs_from_the_marketplace_codex_adds`.
- **Reviewed changes.** #995 explains the change, links its design and
  stage, and answers every definition-of-done question. The Dependabot
  updates are exempt.
- **Rules not cases.** The ledger keeps its twelve entries. #995 added
  no conditional.
- **Invariants by construction.** The inventory holds at 72.
- **Few concepts, Symmetry.** No concept was added. Both harnesses add
  the same marketplace and install the same two plugins, including under
  Claude Code, where an explicit install of a plugin that a dependency
  already brought in succeeds.

## Method

- `tools/measure_source.py` supplies physical module and function line
  counts; review assesses responsibility rather than imposing a limit.
- An AST pass over `src/` counted every top-level function, class,
  assignment and `type` alias whose name has no leading underscore, and
  that no other module under `src/` imports with
  `from <module> import <name>`. The same pass counted class fields
  whose annotation admits `None`.
- An AST pass over `src/` and `tests/` listed every boolean field and
  every function returning a boolean whose name does not ask a question,
  and review read every name the interval added.
- The consistency review read the changes since v11.1.0 against the
  enduring documents, the user documentation and the output a user sees.
- A search for each word that a "Replaces:" line names covered the
  source, the documents, the repository's skills, the tests and every
  open issue.
- Test results establish local coverage, timing and rendered behaviour.
  PR descriptions establish the definition-of-done record, and current
  issue bodies establish the state of the tracker.
