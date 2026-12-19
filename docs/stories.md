# User stories

This document says what the user does with _dreamcatcher_, why, and what
they see, while [the semantics page](semantics.md) says what the words
mean, [the architecture](architecture.md) says where each thing lives in
the code and [the standard](standard.md) says how good the work has to
be. It is an enduring part of the project.

The theory of use is short. One developer runs _dreamcatcher_ on their
own machine, under their own GitHub account, against a repository they
work in.

They hand it work by labelling issues that are assigned to them, and the
work is of three kinds: an assignment, where an agent implements the
issue and brings it to a pull request; a campaign, where an agent called
the lead takes up a parent issue whose sub-issues hold a planned body of
work; and a conversation, where an agent investigates and answers on the
issue. From then on the developer works as they would with a colleague,
reviewing the pull request or replying on the issue.

GitHub is where the work happens and where the user acts. The home page
and the terminal are a window on what the daemon is doing, with the few
controls GitHub has no place for: stop, cancel and retry.

The agent hears only the user: a post or a comment from anyone else is
never relayed to it as feedback. A campaign's lead works under the
user's account, so an assignment's agent hears the lead's feedback as it
hears the user's.

The home page and the terminal stay calm. Each thing they show earns its
place, nothing is said twice in one view, and what the user does not
need is left out. The home page and each work page never show what may
no longer hold: a card says what is true now, or says that it cannot
tell.

Each story is told from the user's seat, in the order things happen,
using the words in the semantics page without defining them and citing
no rule and no mechanism. The happy paths come first, grouped as
assignments, campaigns, conversations and running _dreamcatcher_, and
each says what the user gained. Then come the user errors, each saying
what the user needs to do, and then the expected faults.

Agents should read the stories before judging a finding in the code. A
bug is behaviour that contradicts a story, whether a happy path or the
handling that a user error or expected fault story promises. A user
error is something the user did, and an expected fault is something
outside _dreamcatcher_ going wrong; neither cause is itself a bug.
Behaviour a story explicitly accepts is not a bug, and better handling
than a story promises is an enhancement.

## Happy paths

### Assignments

#### The user asks for an issue to be implemented

The user has an issue that says what to build, and would rather an agent
built it than spend their own afternoon on it. The change is clear
enough to describe, and their time is better spent reviewing it than
typing it. They assign the issue to themselves to indicate they have
taken responsibility for working on it, and they put an assignment label
on it to indicate they want an agent to implement it and select what
type of agent.

As soon as _dreamcatcher_ has available agent capacity, it sets up a
working environment for the agent, including a worktree and a draft pull
request on a branch of its own. _dreamcatcher_ then starts a new harness
session, and the agent starts work in that branch.

The agent has enough information from the issue description to do a
complete implementation, and it works through this, committing and
pushing to its branch as it works. The agent works until it has nothing
left to do, then marks the pull request ready for review and ends its
turn. The user reviews the pull request on GitHub as they would
anyone's: comments, inline comments, a request for changes. At the next
update, _dreamcatcher_ gives the agent everything the user posted since
its last round. The agent addresses it, pushes, and ends its turn.
Anything the user posts while the agent is working waits for the round
after. That exchange repeats as often as the user likes.

While the pull request waits, its base branch may move under it and the
checks may go red. The agent deals with both itself, as
[the moving default branch story](#the-user-leaves-a-pull-request-after-the-default-branch-moves)
and
[the failing build story](#the-user-leaves-a-failing-build-to-the-agent)
tell.

The user merges when satisfied. GitHub closes the issue after a merge
into the default branch. After a merge into another base branch,
_dreamcatcher_ closes the issue before wrap-up and comments with a
reference to the pull request.

At the next update the agent has one last round to wrap up, which allows
it to raise any issues for outstanding work not addressed in the pull
request. Until that round starts, the assignment shows as waiting,
awaiting wrap-up.

The assignment then ends, and the update after removes its worktree and
its local branch, so finished assignments do not fill the disk. Its
record stays, so the home page and the assignment's page still show it,
without a worktree to resume its session from.

The value to the user is that they need only label an issue, wait for
the pull request to be ready, then review it and iterate until happy
with the work, then merge, just as they would if delegating a
self-contained piece of work to a junior colleague. Everything else is
automated by _dreamcatcher_.

#### The user asks for several issues to be implemented at once

The user has several issues ready, each self-contained, and wants them
all worked on. They assign and label each one. Work begins on them in
the order the issues were raised, as many at once as the daemon's
capacity allows, and the rest wait for a free slot. Each assignment has
its own branch, its own draft pull request and its own agent, so no two
interfere, and each pull request becomes ready for review in its own
time. Whenever an agent's round ends, its slot goes to whatever is next
in line. The user reviews each pull request as it arrives, in whatever
order they like, and the exchanges on different pull requests overlap
freely.

With several assignments in flight, GitHub shows each pull request but
not the whole. The home page does. Every assignment has a card, and so
does each assignment label with no active assignment. A label's card
says whether the request can start or what holds it back. An
assignment's card shows its status, and its page shows what its agent is
doing as it works. The user can see at a glance which assignments need
them, and read along when they want to check that an agent is on the
right track.

The value to the user is that they can delegate as much as they have
ready, and keep an eye on all of it from one page.

#### The user labels issues that depend on each other

The user has two issues where the second builds on the first, so work on
it should not start until the first is done. They mark the second as
blocked by the first on GitHub, as they would for any pair of issues,
then assign and label both. Work starts on the first straight away.

If the user wants to reassure themselves that _dreamcatcher_ is handling
the dependencies correctly, they can open the home page or run
`dreamcatcher status`. Either will show the second issue's request as
held, with the issue open and blocked by the issue it waits for.

When the first pull request merges, GitHub closes its issue, and at the
next _dreamcatcher_ update the second issue is no longer blocked. Work
starts on it, on a branch from the default branch that already carries
the first change. The user did nothing between the two beyond reviewing
and merging the first.

The value to the user is that they can label a whole chain of issues at
once and let the dependencies set the order that agents work on them.

#### An agent needs user input to complete an assignment

The user wrote the issue as well as they could, but an implementation
always turns up something the issue does not settle, and they would
rather answer a question than have a guess built. So when the agent,
partway through, meets a requirement that reads two ways, a choice the
user would want to make, or a test that fails for a reason outside the
change, it does not guess. It posts the question as a comment on the
pull request, leaves the pull request a draft, and ends its turn.

The user sees the question posted on the pull request and answers it, as
they would answer a colleague, and may settle several questions at once
or ask one back. At the next update _dreamcatcher_ gives the agent
everything the user posted, and the agent carries on in the same session
with what it has learned. This may repeat until the agent has what it
needs, and the story then continues as
[the implementation story](#the-user-asks-for-an-issue-to-be-implemented)
does, from the point where the agent marks the pull request ready for
review.

The value to the user is that they settle a question in one comment at
the moment it matters, instead of finding the wrong guess at review.

#### The user leaves a failing build to the agent

The agent has marked its pull request ready for review, but the checks
have gone red: a test it did not run locally, or a lint rule it missed.
The user would rather not read the CI log themselves, and they do not
have to. The agent is woken to read the failure, fix it and push again.

If the checks go red again, it gets one more go. After two attempts
without a green build it stops trying and leaves the rest to the user,
because two attempts without progress means it needs something it does
not have.

The card on the home page says the checks are still failing, and now the
user reads the failure, and a post telling the agent what it is missing
wakes it again.

A draft's checks wake nobody, because the agent has not finished, so
only a pull request that is ready for review gets this treatment.

The value to the user is that a red build usually fixes itself before
they have even seen it.

#### The user leaves a pull request after the default branch moves

The agent's pull request is ready for review, and the user has not got
to it yet. Meanwhile other work merges to the default branch, and the
assignment's branch falls behind it, or now conflicts with it. The user
does not want to resolve someone else's merge conflict in the agent's
branch, and they do not have to. The agent is woken to merge the default
branch in and push, without being asked, and the pull request is ready
for review again on a current base. If the default branch moves again,
so does the agent, once for each move.

One limit is worth knowing. GitHub only reports a branch as behind when
the repository requires branches to be up to date before merging.
Elsewhere a branch that merely falls behind, without conflicting, wakes
nobody until it conflicts or the user posts. That is accepted, because
such a branch still merges.

The value to the user is that the pull request they come to review is
one that merges cleanly, however long it waited.

#### The user stops a round and redirects the agent

An assignment has been working for longer than the user expected. They
open its page on the _dreamcatcher_ web UI to see what the agent is
doing. The feed shows each step the agent takes. When the agent sends
subagents to do part of the work, several at once perhaps, the feed
leaves out the subagents' own steps, so the agent's own path stays easy
to follow. A Claude agent's feed shows each subagent when the agent
sends it and its report when it finishes. A Codex agent's feed says when
the agent starts to wait on its subagents. Either way, a long quiet
spell after that line is the subagents at work, not a hung round.

In this round, the feed shows the agent heading the wrong way: rewriting
something the issue never asked for, or chasing a problem that is not
the one. Rather than let it finish and review the result, the user stops
the round from the page, or with `dreamcatcher stop`, and it stops
within a few seconds. Whatever the agent has pushed so far stays on the
branch.

The user goes to the pull request and posts what they want changed, as
they would for a colleague. At the next update the agent is given that
post, told that the previous round was stopped, and it carries on in the
same session, so it remembers what it had done. The agent takes the new
direction, pushes, and ends its turn as usual.

The value to the user is that a wrong turn costs minutes rather than a
whole round, and the correction goes through the pull request like any
other feedback.

#### The user cancels an assignment to finish its pull request by hand

An assignment has got as far as the agent can take it, and the last
stretch is quicker for the user to do by hand than to explain. They
cancel it, from its page or with `dreamcatcher cancel`. Any running
round stops, no further round runs, and the pull request, branch and
worktree are the user's to work on outside of _dreamcatcher_, and
_dreamcatcher_ never removes them.

The assignment's page shows where the worktree is and the command that
picks up the agent's session by hand, should they want to carry on the
conversation themselves.

Once its round has stopped, the assignment's card on the home page, its
page and `dreamcatcher view` show it as cancelled.

While an open pull request is linked to close the issue, no new
assignment starts.

A cancel that lands as the wrap-up round finishes still keeps the
worktree and branch the user's, and a cancel that comes after the
wrap-up round changes nothing, so `dreamcatcher cancel` says that the
assignment has already ended.

The user finishes the branch and merges it, or closes it, as they would
their own.

The value to the user is that taking over is one click and nothing is
lost: the agent's commits are theirs to build on.

#### The user closes a pull request they do not want

The agent's pull request is ready, and having read it the user does not
want it: the approach is wrong, or the issue turned out to be a bad
idea. Explaining what to change would take longer than starting over, or
there is nothing to start over. They close the pull request without
merging.

At the next update the agent has its last round to wrap up, and the
assignment ends. Until that round starts, the assignment shows as
waiting, awaiting wrap-up. Its worktree and local branch are removed, as
for a merged pull request, while the branch stays on GitHub with the
closed pull request, and the issue stays open.

If the user does want a fresh attempt, perhaps after rewriting the
issue, they remove and re-add the assignment label, and a new assignment
starts.

The value to the user is that rejecting an agent's work is the same
close button as rejecting anyone's.

### Campaigns

#### Which sub-issues go into a campaign branch

The user labels a campaign's sub-issue for assignment. Its pull request
goes into the newest campaign's branch when the campaign is open or
cancelled and its pull request is open. Otherwise the request is held
and its card names the parent. An issue with no parent, a parent in
another repository, or a parent without a campaign label or campaign
record uses the default branch. An assignment keeps its chosen base.

The value to the user is that sub-issue work stays with the campaign
they intend to review as a whole, even if a label stays on after the
campaign's pull request closes.

#### The user starts a campaign on a parent issue

The user has planned a body of work as a parent issue, with its work in
sub-issues, and wants an agent to take the plan up. The configuration
has a campaign route whose prompt tells the lead how to carry the plan
through. The user assigns the parent to themselves and applies the
campaign label. When an agent slot is free, _dreamcatcher_ cuts the
campaign branch from the default branch, pushes it, opens a draft pull
request into the default branch and starts the lead in its worktree.

The lead is given the current picture of the parent's sub-issues, with
where each one's assignment stands, and the assignment routes that the
running daemon offers. The lead dispatches assignments and reviews their
pull requests into the campaign branch. When one merges, _dreamcatcher_
closes its sub-issue during the assignment's wrap-up.

The lead posts its messages to the user on the campaign's pull request.
It marks every post apart from feedback on a sub-issue's pull request.
Its final words stay in the feed.

The home page's Campaigns tab shows the campaign's pull request and how
many of the parent's sub-issues are closed out of the total. The
terminal shows the same count below the campaign's status.

On the home page, the sub-issue line also counts the cards under the
campaign by the status that each shows, such as 6 working, 3 waiting and
1 held, so the user sees the whole picture of the sub-issues without
opening it. Every count comes from the latest update and the work's own
records.

The user expands the line to see the sub-issues in the same groups as
the Assignments tab. Active assignments come first in attention order,
then requests in take-up order. Sub-issues with neither an assignment
nor a request show their number, title and whether they are open or
closed, in the parent's order. Ended assignments come last, most
recently ended first, folded under a count such as "1 ended assignment".
A sub-issue with both an assignment and a request shows both cards in
their respective groups. A closed sub-issue's title shows as quietly as
ended work's. The cards keep updating, and the sub-issues stay expanded
until the user folds them.

Once the campaign ends, it moves to the ended list with its own card
alone, and the user goes to GitHub for the history.

When the lead judges every sub-issue done, it can make and push its own
changes before marking the campaign's pull request ready for review. The
user reviews it and merges it when satisfied. GitHub closes the parent.
The lead wraps up in its next round, then _dreamcatcher_ removes the
worktree and local branch and keeps the record.

The user gets one pull request to review for the whole body of work.

#### The user closes a campaign pull request and tries again

The user decides the campaign's work needs a fresh start and closes its
pull request without merging. The lead wraps up and the campaign shows
as completed. The parent stays open. Sub-issues whose pull requests
merged into the campaign branch stay closed, even though their work
never reached the default branch.

After wrap-up, the user reopens the sub-issues they want redone on
GitHub, then removes and re-adds the parent's campaign label. A new
campaign starts with a new branch from the default branch. The new lead
can dispatch fresh assignments for the reopened sub-issues, whose pull
requests go into the new campaign branch.

The user can have selected work redone on a fresh campaign branch.

#### The user queues one campaign behind another

The user has planned two bodies of work, each as a parent issue with its
sub-issues, and the second should not start until the first is done.
They mark the second parent as blocked by the first on GitHub, as they
would for any pair of issues, then assign both parents to themselves and
put a campaign label on each. The first campaign starts as soon as there
is agent capacity. The second waits with no lead, and the home page and
`dreamcatcher status` show its request as held, with the parent open and
blocked by the parent it waits for, with its repository when that is
another one.

Closing every sub-issue of the first parent does not close that parent,
so the second campaign keeps waiting while the user checks the first
one's work. When they merge the first campaign's pull request, GitHub
closes the first parent and the second campaign can start at the next
update. A parent with several blockers waits until every one of them is
closed. A blocker added to a parent whose campaign has already started
changes nothing for that campaign.

The value to the user is that they can line up several campaigns at once
and let the dependencies set the order in which the leads take them up.

#### The user talks to the lead on the campaign's pull request

The user wants to tell the lead something, or ask it how the plan
stands. They post on the campaign's pull request. At the next update the
lead receives the new posts in the same harness session, so it remembers
what it has done and said. It answers there. Its own replies carry the
agent's mark, so they never wake it again. While it works the campaign
shows as working, with the posts and sub-issue changes that woke it. If
the round is due but has yet to start, the card shows how many posts or
sub-issue changes are waiting for the lead. An idle lead with a draft
pull request is awaiting feedback or sub-issue changes.

If the lead heads off in the wrong direction, the user stops the round
from the campaign's page or with `dreamcatcher stop`. The lead then
waits for new input. The user posts fresh direction, and at the next
update the lead takes it up in the same session, told that the user
stopped its previous round.

The value to the user is that they steer the lead in the same place they
review its work, and the lead never loses the thread.

#### The default branch moves or the build goes red after the lead marks it ready

While the campaign's pull request is a draft, a conflict with the
default branch or a failing check wakes nobody. Once the lead marks the
pull request ready, falling behind where GitHub requires a current
branch, conflicting with the default branch or failing checks wakes the
lead as it would an assignment's agent. The lead switches to the
campaign branch and pulls it to pick up any recently merged sub-issues.
It merges the default branch in and resolves conflicts, or fixes the
failing checks, and pushes to the campaign branch.

If two consecutive attempts leave the checks failing on a new commit,
the lead waits for a user post, a sub-issue change or an out-of-date
signal. While it is idle, the card says "checks failing after two
attempts". Marking the pull request as a draft again returns the lead to
coordinating on its next round.

The user comes back to a pull request the lead has kept ready for
review, or can see where it needs their help.

#### A colleague asks for changes on a campaign

A colleague reviews the ready campaign pull request and asks for
changes. The user reads the review and relays what they want in a post
of their own on the same pull request. The lead receives the user's post
and pushes the changes to the campaign branch. The colleague then
reviews the updated pull request.

The user decides which feedback reaches the lead, as on an assignment.

#### The user extends an open campaign

The user adds a sub-issue to the parent, perhaps because a colleague's
review calls for a change of its own. They can do this while the
campaign's pull request is a draft or ready for review. The lead hears
about the new sub-issue, dispatches it, and reviews and merges its pull
request into the campaign branch. If the campaign's pull request was
ready, it stays ready while the extra work runs.

The user can extend the plan and review the result on the same pull
request.

#### The user cancels a campaign to finish it by hand

The user wants to take over from the lead. They cancel the campaign from
its page or with `dreamcatcher cancel`. Any running lead round stops,
and the pull request, branch and worktree stay for the user. The
campaign moves to the ended list once its lead stops. While the
campaign's pull request is open, the parent is held if the user asks for
another campaign.

Assignments already under way carry on. The user follows them on the
Assignments tab and labels any remaining sub-issues they want worked on.
Those assignments open their pull requests into the campaign branch,
where the user reviews and merges them. When the work is ready, the user
can put the campaign's pull request up for review.

The value to the user is that they can finish as lead and keep every
part of the work already in progress.

#### The lead hears when a sub-issue needs it

A sub-issue's assignment works while the lead waits. When the assignment
finishes a round and no further round of it is due, the next update
wakes the lead. So does a sub-issue added to or removed from the parent,
closed or reopened, a pull request that changes its head, state or draft
flag, checks that finish, a pull request that becomes mergeable, and an
assignment that ends or falls into fault.

If the user retries a sub-issue's assignment and it returns to fault,
the lead hears that it handed back again. If the lead last saw it in
fault, the handback is the only change when the rest of the picture
matches.

Every change but a sub-issue added or removed waits until the
sub-issue's assignment has no round running or due, so the lead is not
woken while an assignment is still working, starting work wakes nothing,
and neither do checks still running or changes on the default branch.

Several changes reach the lead together in one round, beside any posts
from the user on the campaign's pull request, and its input names each
sub-issue that changed and what changed, with the whole current picture.

A change that the lead could not yet be given, because it was working,
in fault or waiting for an agent slot, reaches it in its next round, and
a change that reverted meanwhile is not news.

While a round is due for such changes, the campaign shows as waiting
with how many sub-issues changed, and the round's trigger names each one
with what changed.

The value to the user is that the lead takes up each sub-issue's result
as soon as it is ready, and never spends a round on work that is still
going on.

#### The lead gives an assignment's agent feedback

The lead reviews the pull request for a sub-issue's assignment and finds
something to correct, or the assignment's agent has asked a question
there. The lead comments on the pull request without the agent's mark,
and at the next update the assignment's agent is given the comment as it
would be given the user's, in its own harness session, and answers on
the pull request. The user can comment on the same pull request, and the
agent is given both. When the agent has answered and has no round
running or due, the lead hears of it and reads the answer on GitHub.

The value to the user is that the lead and each assignment's agent work
through the pull request, as the user would, so the user can read the
whole exchange and join it.

#### The parent changes while a campaign is open

The user removes or renames the campaign label, unassigns the parent,
closes it by hand or comments on it. The lead's channel remains the
campaign's pull request. The user can direct the lead by posting there,
and a merge or closure of the pull request calls for the wrap-up round.

### Conversations

#### The user asks for an issue to be investigated

The user has an issue they want investigated rather than built: a
question about the code, a suspected bug, a design doubt. They assign it
to themselves, put a conversation label on it, and write the question as
a comment, because the title and body alone ask nothing. At the next
update the agent reads the code and answers as a comment on the issue,
marked as the agent's own. When a comment needs no reply, the agent
posts nothing.

The user replies, and the agent answers again in the same session, so it
remembers what it said. A comment the user posts while the agent is
still answering waits for its next answer. Each answer is based on the
default branch as it stands then, and nothing the agent changed while
answering earlier carries over.

What the user does next will depend on what they learned from the
conversation. For example, if the conversation verified a bug, then the
user might start an assignment for the issue, which leads to a pull
request, and ultimately closes the issue as resolved. Or, if the
conversation showed a bug report invalid, the user may close the issue
as unplanned. Once the issue is closed, the conversation is ended, and
its worktree is removed while its record stays.

The value to the user is that they need only label an issue and ask
their question as a comment, then read the answer and reply, as they
would with a colleague on GitHub who knows the codebase and can
investigate. They check out no code, run nothing, and have nothing to
clean up afterwards.

#### The user asks the agent to act on the issue

In the course of a conversation the agent has found that the issue is
really three, or that a bug it confirmed deserves an issue of its own.
The user would rather not write those up by hand. So they ask, in a
comment, and the agent files the sub-issues, or links the related one,
and reports what it did in its answer, with every post it makes marked
as the agent's own. It will not close the issue or change its labels or
assignee, because those would end or pause the conversation, and it will
not touch code or branches. What it can do on GitHub is the
issue-keeping the user asks for.

The value to the user is that the agent's findings become tracked work
in the same breath.

#### The user stops a round and asks again

The user asked a question, and the answer is taking longer than they
expected. They open the conversation's page, and the feed shows the
agent has gone off down the wrong path: reading code that has nothing to
do with the question, or answering a question they did not ask. Rather
than wait for an answer they will not use, the user stops the round,
from the page or with `dreamcatcher stop`, and the stopped round posts
nothing.

The user then puts a sharper question in a comment on the issue. At the
next update the agent is given it, told that the previous round was
stopped, and answers in the same session, so it keeps what it had
already learned.

The value to the user is that a misread question costs minutes, not a
whole answer.

#### The user withdraws a question the agent could not answer

The user asked a question, and the round answering it errored, or the
daemon stopped before it finished. The conversation shows as waiting,
because the next update will give the question again. Before it does,
the user decides the question was the wrong one, or no longer matters,
and deletes their comment. At the next update nothing is left to answer,
so no round starts, and the conversation shows as idle, with its last
round still shown as errored or interrupted.

Later the user posts a new question. At the next update the agent
answers it in the same session, told that its previous round did not
finish.

The value to the user is that deleting a question withdraws it, so the
agent never answers it and the conversation does not look as if work is
due.

#### The user pauses a conversation by removing its label

The user has had their question answered, but the issue is going to stay
open for a while, perhaps because the fix is for another day. In the
meantime they don't want the agent chiming in on every comment, because
the discussion that follows is between people. So they take the
conversation label off the issue, and that is all it takes. The
conversation pauses, and the user can comment on the issue without the
agent answering. The home page shows the conversation as held, with
"label removed" beside the issue and "put the label back to resume"
beneath, so it is clear that nothing happens until they act.

Later, something comes up that they want the agent's view on again. They
put the label back, and the same conversation picks up where it left
off. It still remembers everything it said before, and it is given every
comment the user made while it was paused, so they can ask their new
question without recapping.

The value to the user is that the agent is on the issue only when
wanted, and forgets nothing in between.

### Running dreamcatcher

#### The user asks their agent to learn about dreamcatcher

The user works with an agent outside _dreamcatcher_ that helps them
triage issues and plan work, and they want it to dispatch work through
_dreamcatcher_ for them. The agent has never used _dreamcatcher_, and
the user would rather not explain it, so they ask the agent to run
`dreamcatcher about`.

The command prints an explanation of what _dreamcatcher_ can do and how
it works, as Markdown on standard output, addressed to the user: what an
instance and its daemon are and how to set one up, how a dispatch label
makes a request and what can hold it, what each kind of agent work does
and where to talk to its agent, and what each command shows or does. It
explains the mechanics and leaves what to do with them to the reader.
The text is the same wherever the command runs, so the user can also
pass it to an agent that works elsewhere. The command contacts no
service and writes no file.

From that the agent learns that a label or post from the user's account
counts as the user's, so it can ask for work and give feedback for the
user when the user allows it. It learns how to start the daemon on macOS
and Linux so it can outlive the agent's session. It also learns which
work it can leave alone: an assignment carries its pull request to ready
for review and looks after it while it waits, and a campaign's lead
carries the sub-issues through to merge and raises decisions for the
user.

The value to the user is that an agent which already helps them can
learn _dreamcatcher_ in one read, and hand work to it without the user
explaining it.

#### The user sets up dreamcatcher on a new repository

The user has a repository with a backlog of small, well-described
issues, and more of them than they have evenings. They want an agent
working through the backlog while they review. They install
_dreamcatcher_ as a tool, and make sure the GitHub CLI is signed in as
them and Claude Code runs, because _dreamcatcher_ acts as whoever `gh`
is signed in as and runs its agents through the harness.

Then, in an ordinary clone's main checkout, they run
`dreamcatcher init`. It checks what it will need, that it can push,
commit and fetch the default branch, writes a default configuration with
a route for each of the dream plugin's skills, installs that plugin and
scena, and creates the labels on GitHub, printing a line for each step.

If a step fails, it says how to fix it, and the user fixes it and runs
`init` again.

Setup is interactive: `init` writes for the person at the terminal, and
it is accepted that its output is not shaped for a file or another
program to read.

It ends by telling them to commit and push the configuration, which they
do, along with anything an agent will need to build and test the
project, because an agent sees only what is on the default branch.

The default branch can have any name. If the user renames it on GitHub,
_dreamcatcher_ follows the new name when it next prepares a round, and
GitHub retargets open pull requests itself, so the user has nothing else
to do.

Then they start the daemon from the same checkout with
`dreamcatcher run`, and the home page comes up with nothing on it yet.
They assign an issue to themselves, put the `agent-assignment` label on
it, and from here
[the implementation story](#the-user-asks-for-an-issue-to-be-implemented)
takes over.

The value to the user is that setup is one command that checks its own
prerequisites and says what is missing, and the configuration lives in
the repository, so the next person to use it needs only `init` and
`run`.

#### The user comes back to see what needs them

The user labelled a handful of issues in the morning and has been in
meetings since. Now they want to know what needs them, without opening
every pull request to find out. So they open the home page, or run
`dreamcatcher status` if they are already in a terminal. Every
assignment, campaign and conversation has a card. So does every dispatch
label that no work answers yet, and that card stands for the label until
work starts for it.

Each kind of work has a section, and within each the cards come in the
order that deserves attention: anything in fault first, then what is
working, then what is waiting to start, then what is idle, then what is
held until something changes on GitHub, then anything the last update
could not read.

Requests come after active work. Available requests come first, oldest
issue first. From the remaining requests, the oldest whose blockers
among those requests already appear comes next. If none can come next,
as when requests block each other, the oldest remaining request comes
next.

Each card says why it is where it is. This pull request is ready for
review. That campaign's pull request is still a draft, and its lead is
awaiting feedback or sub-issue changes. This issue has not started
because another pull request already claims it.

The pull requests the user needs to read are a click away. Ended work
comes last, most recently ended first, folded under a count that names
its kind, such as "1 ended campaign".

The terminal gives each card a status row, with a count of ended work in
place of the list. The row gives the work, or the issue and its label,
its status, what GitHub holds, such as the pull request ready for review
or the colleague who applied a label, and then what _dreamcatcher_ found
or what the user has to do.

On the home page, every card lays out its rows in the same order,
whatever its state, so nothing moves as rows come and go. Its first row
is what GitHub holds: the issue's number and title, and for an
assignment or campaign its pull request and where that stands, such as a
draft that conflicts. Pull request work shows the pull request there
after it opens.

A draft's text is subdued. A pull request that is ready for review shows
in the theme's brighter text, so it stands out from a draft, and it
keeps that text when it conflicts or its checks fail. The words "draft"
and "ready" stay, so the user can tell them apart without the colour.

A conversation's first row holds the issue and whether it is open or
closed.

The second row is what _dreamcatcher_ holds: the dispatch label, with
the harness, model and effort that run the work, and then the work's
status and the link to its page.

Beneath that, a piece of work says what it is doing or what it waits
for, and while a round runs or after a fault, the agent's latest output
comes last.

A piece of work that has ended says nothing beneath its second row,
which gives how it ended in place of its status, so the card says once
that it has ended and how. Pull request work ends completed or
cancelled, and a conversation shows ended, with its issue closed on its
first row.

`dreamcatcher view` shows the same word in place of the status, with
nothing beneath it, and its summary gives what GitHub holds, as the
card's first row does: the work's pull request and where it stands, or a
conversation's issue and whether it is open or closed, with what holds
the work back.

Every piece of work that has ended shows its title more quietly than
live work does, here and within a campaign, so it draws less attention,
and its links stay as clear as they are on any other card.

A request card gives its issue at the top, with the issue's state and
what GitHub says that holds the request back, such as an issue that
blocks it. Beneath that come its dispatch label and request status, and
then, when there is any, what _dreamcatcher_ found or what the user has
to do.

A work's page opens with its work card, larger and in the same words, so
the user who opens a conversation held because a colleague applied its
label reads who applied it beside the issue, and what to do beneath the
status. The page's card has no link to the page, since it is the page,
and after a fault the retry control sits beside the status. The card
keeps updating while the page is open, as the pull request and the issue
change on GitHub and the work's status changes.

The home page always has a tab for each of the three kinds of work, and
the terminal a section for each, even when a kind has nothing in it. A
kind with nothing active says how to start its work, naming its labels.
When the daemon routes no label of a kind, as after an upgrade that
brought the kind in, its tab tells the user to add the route to
`dreamcatcher.toml` and restart the daemon to enable the kind, and links
to the page of the documentation that shows how. Before any daemon has
run, the tabs give no such guidance, because no routes are known yet.

Both show the daemon's last update, and keep showing it after the daemon
stops, so the user can still see where things stood.

The user chooses Matrix, Nature or Dusk in the web page header. Nature
uses a light palette, and Dusk uses a dark palette. Their browser
remembers one choice for each repository, once its daemon has run, so
pages for different repositories can keep different themes.

The home page also shows that agents are at work without asking the user
to read anything. Each theme has a small moving motif of its own: in
Matrix a falling column of glyphs, in Nature a falling dandelion seed,
and in Dusk a firefly. One motif moves in the page's side margins for
each working agent, the same count that the agent capacity gives, and
nothing moves there when no agent works.

A tab with nothing active holds a calm field of the same motif beneath
its hint, where the seeds rise rather than fall, so the field cannot be
taken for work.

No motif covers what the page says: in a window too narrow to leave room
in the margins, the working motifs do not show.

Nothing moves when the user's system asks for reduced motion: the
working motifs hide, and so do the rain and the seeds beneath an empty
tab's hint, while the fireflies there stay as still points of light.

The value to the user is that they never have to hunt through GitHub to
find out what is waiting on them.

#### The user returns to earlier work at an issue

The user asked about an issue under one conversation label, then
switched to another label to try a different recipe, and a second
conversation has answered since. Now they want the first discussion
back, so they take the second label off and put the first one back. The
first conversation picks up where it left off, and the second is paused.

In the terminal, `dreamcatcher view GH123` finds two conversations at
the issue, so it shows neither. It prints a whole command for each one,
with the identifier that selects it, oldest first. The user runs the
command for the first conversation, and the view shows that conversation
and stays on it. `dreamcatcher feed` with the same identifier shows what
that conversation's agent has said, and nothing from the other one. When
a round of it heads the wrong way, `dreamcatcher stop` with the
identifier stops that round and leaves the other conversation alone. If
two of its rounds error, `dreamcatcher retry` with the identifier clears
that conversation's fault and no other.

An issue that has had several pieces of agent work, of any kinds, works
the same way. Each command given the issue lists a command for each
piece, and each piece's identifier selects it. An issue with one piece
of agent work needs no identifier.

The value to the user is that the terminal can reach any work on an
issue, and never acts on work that the user did not choose.

#### The user stops and starts the daemon

The user needs to stop the daemon: there is a new version to install, a
setting to change, or they are closing the laptop for the night. They do
not want to wait for every agent to finish first, and they do not want
to lose anything either. So they stop it: they press Ctrl-C, or on macOS
and Linux they close its terminal, end it with `kill`, or shut the
machine down. If they started the daemon under `nohup`, closing its
terminal leaves it running, as `nohup` asks.

Every running round ends, and shows as interrupted. When the daemon
starts again, each interrupted round's work carries on in the same
session, told that the previous round did not finish, and nothing the
user posted in between is lost.

The value to the user is that stopping the daemon is always safe,
whatever the agents are in the middle of.

#### The user adds a recipe with a different model

The user has been running the default recipe for a few weeks, and it is
not quite right. Perhaps the assignments are burning through their usage
allowance on small issues, or perhaps the hard ones come back half done.
Either way, they want to try a different model, or a different reasoning
effort, without giving up the recipe they have.

So they open `dreamcatcher.toml` and add a second assignment route
beside the first: a new label, with a recipe that names the cheaper
model and a lower effort, or the stronger model and a higher one.

They commit and push the file, so everyone watching the repository gets
the same routes, and run `dreamcatcher init` to create the new label on
GitHub. Then they stop the daemon and start it again, which is all it
takes for the change to take effect, and nothing in progress is lost.

From then on the label they put on an issue chooses the recipe. Small
issues get the light label, hard ones the heavy one, and assignments
that were already open keep the recipe they started with. If the new
recipe turns out better everywhere, the user edits the original to
match, or removes its route, and existing work carries on regardless.

The value to the user is that trying a different model is an edit and a
restart, and the choice is made issue by issue with a label.

#### The user renames a dispatch label

The user wants a dispatch label to have a new name, perhaps one that
says better what kind of work it asks for. They rename the label on
GitHub, and every issue that carries it keeps it under the new name.
Then they rename the route's label in `dreamcatcher.toml` to match,
commit and push the file, and stop the daemon and start it again. A
label that the user applied still counts as theirs under its new name,
so each request at those issues stays as it was, and so does each open
assignment or campaign.

An open conversation knows its label by the name that the label had when
the work started. After the rename, the conversation reads its label as
removed and pauses, and the label under its new name is a new request,
which can start a second conversation at the issue. So the user renames
a conversation label when none of its conversations is open.

The value to the user is that a label can take a better name without
losing the requests and assignments that carry it.

#### The user's teammate runs dreamcatcher on the same repository

The user is not the only developer on the repository, and a teammate
wants the same help. Nothing more needs setting up: the configuration
and the labels are already in the repository, so the teammate clones it,
runs `dreamcatcher init` and then `dreamcatcher run` on their own
machine, and has an instance of their own.

Each instance acts only on issues assigned to its own user, so the two
never collide, and each user's agents run on their own machine, under
their own account, on their own usage allowance.

Each agent posts as the user it runs for and hears only that user, so a
teammate's review of the user's pull request is read by the user, never
by the agent.

The person who will run the work applies the dispatch label themselves,
once the issue is assigned to them, whether a teammate assigned it or
they assigned it to themselves. Assigning an issue to a teammate is
fine, but labelling it for them is not how _dreamcatcher_ is meant to be
used. An instance starts work only on a label that its own user applied,
and resumes a paused conversation the same way, so a label that a
teammate applies by mistake starts nothing on the user's machine, as
[the user error about labelling for a colleague](#labelling-an-issue-for-a-colleague)
tells.

The value to the user is that a team shares one configuration and one
set of labels, and each user's agents run on their own machine and hear
only that user.

#### The user upgrades dreamcatcher

A new release is out. For a minor or patch release the user stops the
daemon, installs the new version, and starts it again, and interrupted
rounds carry on as the stop-and-start story says.

Before a major release they read the changelog, because a major release
may change the state format, and saved work does not carry across
formats. In that case the release notes say what to do first.

The user lets assignments and campaigns reach wrap-up or cancels them
and finishes their pull requests by hand. They review the labels on open
issues assigned to them and remove the ones whose work they want to
leave ended. The new daemon can start fresh work from any remaining
dispatch label whose request can start. A conversation can answer an old
comment again, and an open pull request still claims its issue.

The old state stays on disk untouched, and everything on GitHub stays
where it is. Once they have finished with the old state, they can
reclaim its disk by hand, as
[Reclaim disk from an earlier state format](compatibility.md#reclaim-disk-from-an-earlier-state-format)
describes.

Across a change of state format, the user also stops every standalone
view, such as `dreamcatcher web` or a refreshing `dreamcatcher status`,
and starts again from the new installation any they still want. The web
page that `dreamcatcher run` serves stops with its daemon, so it needs
no extra step. A view reads only the records of its own state format, so
one left running from the old installation may show stale status, and
_dreamcatcher_ does not promise to notice.

The value to the user is that a minor upgrade is a restart, and a major
one tells them in advance what it will cost.

## User errors

### Starting a second daemon on the same checkout

The user starts `dreamcatcher run` in a second terminal, forgetting the
first. The second refuses to start and says that another daemon holds
the lock, so no two daemons ever work the same checkout. The user needs
do nothing but close the second terminal. Running from a linked worktree
instead of the main checkout is refused the same way, with a message
saying so, and the user needs to run the daemon from the clone's main
checkout.

### Two labels of one kind on one issue

The user puts two assignment labels on an issue, or two campaign labels,
or two conversation labels, perhaps to try both recipes. That is a
routing conflict. Until work exists to answer a label, its card stands
for that label, so the two labels show as two request cards. Each is
held, says that the issue has more than one label of the kind, and tells
the user to remove all but one, naming both labels. Nothing of that kind
starts while both are there. The user needs to take one of the two
labels off the issue, and the one that stays decides the recipe.

Once an assignment exists, its card stands for that assignment, which
keeps the label it started with. While the assignment is open, adding or
removing assignment labels on its issue changes nothing. Its label stays
as it was, its card says nothing of the conflict, and no further
assignment request card appears. If the assignment ends while the issue
stays open, the next update reads the issue's labels afresh, and two
assignment labels then show as a conflict as before.

A conversation answers only its own label. With two conversation labels,
the user may see two request cards, a conversation and a request card,
or two conversations, depending on which labels already have one. The
conflict stops new rounds. A conversation with a round running finishes
that round, and is then held until the other label comes off, with its
card saying that the issue has more than one label of the kind and
telling the user to remove all but one. An open campaign answers every
campaign label on its parent, so adding another label has no effect
while it is open.

Labels of different kinds on the same issue are not a conflict, and each
can start its own work.

### A label without an assignee

The user labels an issue but does not assign it to themselves. Nothing
happens, and the issue does not appear on the home page, because
_dreamcatcher_ only looks at issues assigned to the user. The user needs
to assign the issue to themselves on GitHub, and at the next update it
appears and work starts.

### Labelling an issue for a colleague

A colleague assigns an issue to the user and puts a dispatch label on it
too, by mistake or because they expect that to hand the work over.
Nothing starts on the user's machine, so no agent runs under the user's
account or on their usage allowance before the user has seen the issue.
The colleague sees the label on the issue and nothing else.

The user sees the issue's request card on the home page and its row in
`dreamcatcher status`, held, saying that the issue is labelled by that
colleague and telling the user to remove and re-add the label
themselves. The same goes for a bot, and for an account that has since
been deleted, which the card cannot name.

A colleague who puts back the label of a paused conversation leaves it
held, and its card says so in the same words.

If the user wants the work, they need to take the label off and put it
back on themselves, and it starts at the next update. They then need to
ask their colleague to leave the label to them, so that it does not
happen again. If they do not want the work, they need to take the label
off.

### A label on an issue someone else is already working on

The user labels an issue that already has an open pull request linked to
it, one whose description says it closes the issue. The request card is
held and says that the issue is linked to that pull request, and nothing
starts while it is open. If the user wants the agent to take over, they
need to close the other pull request, and work starts at the next
update. If they would rather let it finish, they need do nothing: once
it merges, GitHub closes the issue, and the label is moot.

### Closing a pull request and leaving the assignment label on the issue

The user closes the agent's pull request without merging. They have left
the assignment label on since the assignment started. The agent wraps up
and the assignment ends. The request card is held and says the label's
request has already been used. To ask for another attempt, the user
removes and re-adds the label.

### Removing a label to stop an assignment

The user takes the assignment label off an issue expecting the agent to
stop. It does not; the assignment carries on with its pull request
whatever happens to the label. To stop it, the user needs to cancel the
assignment, from its page or with `dreamcatcher cancel`.

### Reapplying a label while work is open

The user removes and reapplies an assignment or campaign label while
work of that kind is still open. The work carries on and answers the
label. Once it ends, the later application can start another attempt if
the issue is still open and the request can start. This is an accepted
side effect. If the user applied the label by mistake, they can remove
it before the open work ends.

### Committing to the agent's branch

The user sees a small thing they can fix faster than they can describe,
and pushes a commit of their own to the agent's branch while the
assignment is still open. _dreamcatcher_ does nothing about it. The
agent finds the branch has moved when it next pushes, and agents usually
work out what happened and build on the user's commit, but nothing told
it.

If the pull request is ready for review and the checks go red on the
user's commit, the agent is woken to fix that as if it were its own.

Otherwise the push wakes nobody, so if the user wants the agent to carry
on from their commit, they need to say so in a post on the pull request.
If they wanted only their fix in, they need do nothing.

### Talking to the agent in the wrong place

The user comments on an assignment's issue or a campaign's parent,
expecting the agent to see it. The user needs to post on the work's pull
request, where _dreamcatcher_ reads its feedback. For a conversation,
the user posts on the issue.

### Asking a colleague to give the agent feedback

The user asks a colleague to review the agent's pull request, and the
colleague leaves comments on it expecting the agent to address them.
Nothing happens. The agent only ever hears the user, because
_dreamcatcher_ runs under the user's account and relays nobody else's
posts, so the colleague's review is for the user to read. If the user
wants the agent to act on it, they need to put the colleague's points in
a post of their own, quoting as much or as little as they like. The same
goes for a conversation: another person's comment on the issue gets no
answer from the agent.

This is deliberate. Only the user's own posts reach the agent as
feedback, so a colleague's comment cannot steer work that runs under the
user's account.

### Editing the configuration while the daemon runs

The user changes `dreamcatcher.toml` and expects the change to take
effect. It does not until the daemon next starts, so the user needs to
stop the daemon and start it again. If the file is now invalid, the
daemon refuses to start and says why, and the user needs to fix the file
and start it once more. Meanwhile the home page keeps showing what the
last daemon recorded.

### Deleting an assignment's worktree

The user deletes the folder under `.dreamcatcher/` that an assignment
works in. The assignment's next round errors with the reason, and a
second errored round puts the assignment in fault. The user needs to
cancel the assignment and close its pull request. They remove and re-add
the label to ask for a fresh assignment.

### Deleting the daemon lock while the daemon runs

The user deletes `.dreamcatcher/daemon.lock` while the daemon is
running, perhaps to tidy up. The daemon notices at its next update that
the lock it holds is gone, prints that it was lost, and stops, ending
every running round as a stop of the daemon would, because another
daemon could now start on the same checkout. The user needs to start the
daemon again, and the interrupted work carries on in its session.

Deleting the whole `.dreamcatcher/` folder stops the daemon the same way
and takes every work record and worktree with it. The next daemon starts
with empty local state. Each open pull request still claims its issue,
and the user needs to finish those pull requests by hand. An assignment
or campaign label left on an issue can start new work when its request
is clear. A conversation whose label is still on can start afresh and
answer earlier comments again.

### Editing the daemon's record of the last update

The user edits `scheduler.json` under `.dreamcatcher/`, and leaves it so
that it no longer reads back. The daemon stops at its next update and
prints what is wrong with the file, as it does for any damaged record.
The user needs to delete the file and start the daemon again. The next
update writes a fresh one, since the file holds only what the last
update found.

### Adding a sub-issue from another repository

The user adds an issue from another repository as a sub-issue of a
campaign's parent. _dreamcatcher_ only sees work in its own repository,
so it cannot tell where that sub-issue stands. The campaign's card shows
its sub-issues as unknown, and the lead starts no round even if a post
is waiting on the campaign's pull request. This keeps it from working
from a picture that leaves the sub-issue out or confuses it with a local
issue of the same number.

A lead that could otherwise take a round shows as unknown, naming the
sub-issue that is in another repository.

The user needs to remove that sub-issue from the parent, or move the
issue into this repository, and the next update gives the lead the whole
picture.

### Naming work that is not there

The user gives a terminal command an agent work identifier with a typo
in it. The command says that no work has that name, and acts on no work
at all. It never falls back to other work at the issue. The user needs
to give the command the issue instead, and copy the identifier from the
commands that it lists. Given a conversation, `dreamcatcher cancel`
names it as a conversation and says that only assignments and campaigns
can be cancelled.

## Expected faults

### GitHub cannot be reached

GitHub is down, or rate-limited, or the network is. The update's reads
fail, nothing starts, and nothing is lost. A failed listing shows among
the scheduler failures on the status report while the daemon runs, and a
failed read for one piece of work or one request shows on its card.

When a campaign's sub-issues, or their assignments, cannot all be read,
its card shows its sub-issues as unknown in place of the closed count,
and its lead starts no round from the partial picture. A lead that is
not working or in fault shows as unknown too, with the failed read;
otherwise the lead keeps its status.

The next update tries again. Work whose round is already running carries
on, and its pushes and posts fail or succeed as GitHub allows.

GitHub also records who applied a label a few seconds after the label
appears on the issue. An update that reads in between cannot tell who
applied it, so it starts nothing for that label, and the card shows as
unknown, saying that GitHub has not yet recorded who applied the label.
The next update reads it again.

### The harness refuses or breaks

The agent's harness hits a usage limit, is overloaded, or crashes
mid-round. The round errors, with the harness's words in the feed. If
the harness cannot be started at all, the round errors with the reason,
and no harness is left running.

The next update gives the work its input again. If that round errors
too, the work is in fault, so a problem that two attempts did not clear
does not burn more attempts. Nothing runs for it, not even the wrap-up
round after a merge, until the user fixes the cause and retries, from
the work's page or with `dreamcatcher retry`.

If two pieces of work are in fault at once, a global cooldown begins and
the daemon starts nothing for a while, because two faults suggest a
shared cause such as an exhausted allowance. When the cooldown ends, the
faults it saw are cleared and the daemon tries that work again.

### The daemon is killed

The daemon's process is killed outright, by SIGKILL or a crash, so it
gets no chance to end its rounds. On macOS and Linux a harness that was
running outlives it, keeps working, and may push or post before anyone
notices; whatever it did stands. On Windows every way to end the daemon
other than Ctrl-C is like this, and the harness dies with the daemon.
Either way the round has no ending, so the home page shows its work as
waiting. When the daemon next starts, it ends any harness still running,
records the round as interrupted, and the work carries on in its
session, given its input again.

The daemon knows a harness only by the process identifier that its round
recorded, and once the daemon is gone the system may give that
identifier to another program. If the machine restarted since the round
started, the daemon ends nothing for it, because nothing of the round
survived the restart. Without a restart, the identifier may have passed
to a program that leads a process group of its own, and the daemon then
ends that program and whatever runs in its group. That is accepted: it
needs the daemon killed outright and the identifier reused before the
daemon next starts.

### The machine sleeps

The laptop lid closes with the daemon running. Nothing dies. When the
machine wakes, the daemon and its rounds carry on from where they were.
If a harness lost its connection while the machine slept, its round
errors like any other, and the harness story says what happens next.

### The agent does not end its turn

The agent waits on something that never answers, or loops. Nothing in
_dreamcatcher_ ends a round for taking too long; the user stops it, from
the page or the command line, and posts what they want next. That is
accepted, because a long round and a stuck one look the same from
outside.

### The agent's answer cannot be posted

A conversation round finished but GitHub refused the comment, or the
agent returned nothing. The round errors with that reason, and the next
update gives it the same comments again.

### The issue cannot be closed during wrap-up

GitHub refuses the closing comment or the issue closure after an
assignment merges into a base other than the default branch. The wrap-up
round errors with the reason before the agent starts. When the
assignment tries again, it reuses its closing comment if GitHub already
accepted it and wraps up once the issue is closed.

### A local write fails

The disk is full or a folder is unwritable. A write that fails once a
round is recorded, while it is prepared or its harness starts, errors
the round with the reason, and the next update gives the work its input
again.

A write that fails anywhere else in an update, such as recording new
work, recording that a conversation has ended or writing the daemon's
own record of the update, stops the daemon. It prints what failed, ends
its running rounds as Ctrl-C does, and leaves the record of the last
complete update in place.

The user frees the disk or fixes the folder and starts the daemon again,
and each interrupted round's work carries on as it does after any stop.
No more than that is handled, and that is accepted, because a disk that
will not write is the user's to fix, and nothing _dreamcatcher_ holds is
the only copy of anything.

### An ended piece of work's worktree is not removed

An assignment or campaign has completed, or a conversation's issue has
closed, and Git refuses to remove its worktree or its local branch,
perhaps because the worktree is locked or a file in it is held open. The
daemon prints what failed with that update and carries on. The work
stays ended, and the worktree or branch stays where it is. The worktree
also stays when the daemon stops after pull request work completes and
before the update that would remove it. Nothing tries the removal again,
and that is accepted, because the leftover takes only disk space, and
the user can remove it with Git.

### A local record cannot be read

A file under `.dreamcatcher/` that an update cannot do without, such as
a work record, a round record or the daemon's own record of the last
update, is damaged and no longer reads back. At its next update the
daemon stops. It prints the file and what is wrong with it, ends its
running rounds as Ctrl-C does, and leaves the record of the last
complete update in place. The user repairs or restores the file and
starts the daemon again, and each interrupted round's work carries on as
it does after any stop. A damaged record found while the daemon starts
stops it starting, with the same message.

The status report can fail the same way. When a record or feed it needs
will not read, `dreamcatcher status` and a freshly opened page that
needs it show only the file and what is wrong with it. A page that is
already open keeps what it last showed, as the next story tells.

This is accepted. One damaged file stops every piece of work, not just
its own, and nothing sets it aside so that the rest can go on or the
rest of the status can show. Such damage should be rare, and a clear
report the user acts on is simpler than machinery that works around it.
A read from GitHub that fails still belongs to one piece of work, and
shows on its card.

### A page cannot read what it shows

A record or feed under `.dreamcatcher/` will not read back, because
something outside _dreamcatcher_ changed it. A home page, assignment
page, campaign page or conversation page that is already open keeps the
content and status it last showed. A warning on it says that the refresh
failed and why. The warning describes only the failed refresh.

Until a refresh succeeds, the page cannot say what the work is doing
now: the agent may have finished or stopped meanwhile, and the
unreadable file may affect the daemon too. The page keeps trying, and
once a refresh succeeds the warning goes and any new output shows once.
Nothing repairs the record, and that is accepted, because the cause is
outside _dreamcatcher_ and the terminal reports the same reason.

A page can also lose its server. The web server that `dreamcatcher run`
starts stops with the daemon, whether the user stopped it or an update
could not complete, and a page that is already open then reaches
nothing. It keeps the content and status it last showed, and a warning
on it says "Refresh failed. Check the terminal running dreamcatcher."
The page cannot tell why no answer came, so the warning says nothing of
what the daemon or the agents are doing; the terminal says why the
daemon stopped. The page keeps trying, and once a refresh succeeds the
warning goes.
