# Compatibility and upgrades

v11.2.0 uses state format 10, as v11.1.0 and v11.0.0 did. Saved work
from v11.0.0 and v11.1.0 continues after the upgrade. v10.1.0 and
v10.0.0 both use state format 9. Every v9 release used state format 8.
v7.0.0 and v8.0.0 used state format 7, v6.0.0 through v6.3.0 used state
format 6, v5.0.0 through v5.6.2 used state format 5, and v4.0.0 used
state format 4. Saved work does not carry across from one format to the
next.

## Upgrade from v10 to v11.0.0

Before upgrading, finish ongoing assignments and campaigns or choose
which pull requests to finish by hand, including those for campaign
sub-issues. Decide whether you can start conversations afresh. Stop the
daemon and every standalone view as
[Restart views across state formats](#restart-views-across-state-formats)
describes.

The new daemon starts with empty local state in `.dreamcatcher/v10/` and
leaves `.dreamcatcher/v9/` on disk. Before restarting, remove dispatch
labels for work you do not want to start again. A conversation that
starts afresh can answer earlier comments again. An open pull request
holds its issue only when GitHub links it to close that issue. A
sub-issue pull request into a campaign branch may lack that link.

If a custom campaign skill reads `finished_turn` in its round input,
update it to read `round`, which gives the sub-issue assignment's newest
round number regardless of the outcome.

## Upgrade from v9 to v10.0.0

Before upgrading, let ongoing assignments and campaigns finish, or
choose which of their pull requests you'll finish by hand, including
those for a campaign's sub-issues. Decide whether you can start
conversations afresh. Stop the daemon and every standalone view as
[Restart views across state formats](#restart-views-across-state-formats)
describes.

The new daemon starts with empty local state in `.dreamcatcher/v9/`. It
leaves `.dreamcatcher/v8/` on disk. Review the dispatch labels on open
issues assigned to you before starting the daemon. With no local record
of earlier work, a label can start work again. Remove labels whose work
you do not want to restart. Open pull requests still claim their linked
assignment issues and campaign parents, and you can finish those pull
requests by hand.

Before starting a campaign in the new format, update your campaign skill
to [agent contract version 2](contract.md#campaign-skill-contract).
Running campaigns with `dream:big` requires dream 48.0.0 or later.
Update the dream plugin together with _dreamcatcher_ in each harness
that runs `dream:big`. `dreamcatcher init` leaves existing plugin
installations in place.

## Upgrade from v8.0.0 to v9.0.0

Before installing v9.0.0:

1. Decide whether you can start issue conversations and campaigns
   afresh. If you still need their saved context, postpone the upgrade.
2. Let every assignment finish its successful wrap-up and reach
   **complete**, or decide to finish its pull request yourself. v9.0.0
   does not carry on an assignment that v8.0.0 started, and while its
   pull request stays open and linked to the issue, it claims the issue,
   so no new assignment starts there.
3. Stop the v8.0.0 _dreamcatcher_ daemon and every standalone view, as
   [Restart views across state formats](#restart-views-across-state-formats)
   describes.

The new release starts with empty local state in `.dreamcatcher/v8/`. It
leaves `.dreamcatcher/v7/` untouched but does not read it. Existing
GitHub issues, comments and pull requests remain on GitHub.

A fresh conversation or campaign has read none of the issue's comments.
If its issue still has a conversation or campaign label, the new
conversation or campaign is given every comment you have posted on the
issue, and _dreamcatcher_ may answer them again.

There is no state migration. Once you have accepted the fresh start, run
the new daemon normally from the same main checkout.

## Upgrade from v7.0.0 to v8.0.0

v8.0.0 keeps state format 7, so saved work carries across. Stop the v7
daemon, install v8.0.0 and start the daemon again.

`dreamcatcher view` replaces `dreamcatcher assignment`,
`dreamcatcher conversation` and `dreamcatcher campaign`, and `stop` and
`feed` no longer take `--assignment`, `--conversation` or `--campaign`.
Change any script or habit that uses them to name the work by `GH<n>` or
by its agent work identifier, as [the changelog](changelog.md)
describes.

## Upgrade from v6 to v7.0.0

Before installing v7.0.0:

1. Decide whether you can start issue conversations afresh. If you still
   need their saved context, postpone the upgrade.
2. Let every assignment finish its successful wrap-up and reach
   **complete**, or decide to finish its pull request yourself. v7.0.0
   does not carry on an assignment that v6 started, and while its pull
   request stays open and linked to the issue, it claims the issue, so
   no new assignment starts there.
3. Stop the v6 _dreamcatcher_ daemon and every standalone view, as
   [Restart views across state formats](#restart-views-across-state-formats)
   describes.

The new release starts with empty local state in `.dreamcatcher/v7/`. It
leaves `.dreamcatcher/v6/` untouched but does not read it. Existing
GitHub issues, comments and pull requests remain on GitHub. To reclaim
the disk it holds once you have finished with it, see
[Reclaim disk from an earlier state format](#reclaim-disk-from-an-earlier-state-format).

A fresh conversation has read none of the issue's comments. If its issue
still has a conversation label, the new conversation is given every
comment you have posted on the issue, and _dreamcatcher_ may answer them
again.

There is no state migration. Once you have accepted the fresh start, run
the new daemon normally from the same main checkout.

## Upgrade from v5 to v6.0.0

Before installing v6.0.0:

1. Decide whether you can start issue conversations afresh. If you still
   need their saved context, postpone the upgrade.
2. Let every assignment finish its successful wrap-up and reach
   **complete**, or decide to finish its pull request yourself. v6.0.0
   does not carry on an assignment that v5 started, and while its pull
   request stays open and linked to the issue, it claims the issue, so
   no new assignment starts there.
3. Stop the v5 _dreamcatcher_ daemon and every standalone view, as
   [Restart views across state formats](#restart-views-across-state-formats)
   describes.

The new release starts with empty local state in `.dreamcatcher/v6/`. It
leaves `.dreamcatcher/v5/` untouched but does not read it. Existing
GitHub issues, comments and pull requests remain on GitHub. To reclaim
the disk it holds once you have finished with it, see
[Reclaim disk from an earlier state format](#reclaim-disk-from-an-earlier-state-format).

A fresh conversation has read none of the issue's comments. If its issue
still has a conversation label, the new conversation is given every
comment you have posted on the issue, and _dreamcatcher_ may answer them
again.

There is no state migration. Once you have accepted the fresh start, run
the new daemon normally from the same main checkout.

## Upgrade from v4.0.0 to v5.0.0

Before installing v5.0.0:

1. Decide whether you can start issue conversations afresh. If you still
   need their saved context, postpone the upgrade.
2. Let every assignment finish its successful wrap-up and reach
   **complete**. An assignment with no round running may still need
   feedback or wrap-up.
3. Stop the _dreamcatcher_ daemon.

The new release starts with empty local state in `.dreamcatcher/v5/`. It
leaves `.dreamcatcher/v4/` untouched but does not read it. Existing
GitHub issues, comments and pull requests remain on GitHub. To reclaim
the disk it holds once you have finished with it, see
[Reclaim disk from an earlier state format](#reclaim-disk-from-an-earlier-state-format).

A fresh conversation has read none of the issue's comments. If its issue
still has a conversation label, _dreamcatcher_ may treat existing
eligible comments as new input and answer them again.

There is no state migration. Once you have accepted the fresh start, run
the new daemon normally from the same main checkout.

## Release compatibility

Beginning with v5.0.0, tagged releases follow
[Semantic Versioning](https://semver.org/):

- A major release makes an incompatible change.
- A minor release adds compatible functionality.
- A patch release makes compatible fixes.

This promise covers documented commands, flags, configuration, saved
agent work and agent obligations. Python internals, exact diagnostic
wording and visual layout carry no stability promise.

An incompatible configuration or agent-contract change requires a major
release. A state-format change also requires a major release because
saved work does not continue automatically across formats. Every
breaking change gets a [changelog](changelog.md) entry explaining its
effect and what users must do before upgrading.

This policy does not assign compatibility promises to earlier releases.
Untagged commits on `main` are development code and carry no release
compatibility promise.

## State format

The state format is an integer independent of the release version. A
change that makes the structure or meaning of persisted records
incompatible increments it; several releases may share one state format.

_dreamcatcher_ reads and writes only the directory for its own format,
and ignores other format directories without changing them. The daemon
lock at `.dreamcatcher/daemon.lock` is shared across formats. v4.0.0 and
earlier use `.dreamcatcher/daemon.pid` instead, so stop an older daemon
before you start v5.0.0 or later.

A different format starts with empty local state. No migration is
promised.

### Restart views across state formats

A view reads only the records of its own state format. Running a view
and a daemon that use different state formats is not supported, and the
view may show stale status. _dreamcatcher_ does not promise to detect
the mismatch.

Before you install a release with a different state format:

1. Stop the old daemon. This also stops the web page that
   `dreamcatcher run` serves.
2. Stop every standalone view: `dreamcatcher web`, and any refreshing
   `status`, `view` or `feed` view, or before v8.0.0 any refreshing
   `assignment`, `conversation` or `campaign` view.

After you install it, start the daemon and any views you still want from
the new installation. The restart depends on the state format, not the
release version. Releases that share a state format read the same
records.

### Reclaim disk from an earlier state format

An earlier format's directory, `.dreamcatcher/vN/`, stays on disk with
its worktrees. When you have finished with that state, reclaim the space
from the main checkout, with `N` as the earlier format:

1. Check `.dreamcatcher/vN/worktrees/` and commit any work you want to
   keep. The branches stay in Git. Deleting a worktree discards its
   uncommitted changes.
2. Delete the directory. On macOS and Linux run
   `rm -rf .dreamcatcher/vN`. In Windows PowerShell run
   `Remove-Item -Recurse -Force .dreamcatcher\vN`.
3. Run `git worktree prune`, so git forgets the worktrees you deleted
   and `git worktree list` no longer shows them.

## Agent contract

The current [agent contract](contract.md) is version **2**. It covers
assignment skills, conversation skills and campaign skills. Existing
conforming skills remain compatible while the contract version stays the
same.

Version 2 changes the campaign skill contract. The lead coordinates on
the campaign branch, uses the campaign's pull request for feedback and
marks it ready for review when it judges every sub-issue done. See
[Upgrade from v9 to v10.0.0](#upgrade-from-v9-to-v1000) for what to
update before starting a campaign.

The contract says what a skill must and must not tell the agent. The
fields of a round input are not part of it: a skill may read them, and
the upgrade section for a release names any field that a custom skill
may need to read differently.

The contract number is an integer independent of the release and
state-format versions. A change that requires an existing conforming
skill or prompt to change increments it; clarifications and editorial
corrections do not. _dreamcatcher_ does not negotiate the version at
runtime.
