from datetime import timedelta

import pytest
from clocks import PINNED
from records import (
    HEAD,
    read_campaign,
    write_campaign,
    write_round,
)

from dreamcatcher.agent_rounds import (
    AgentRoundRecord,
    HarnessErroredAgentRoundEnding,
    SuccessfulAgentRoundEnding,
)
from dreamcatcher.agent_work import (
    AgentWork,
    AgentWorkEndReason,
)
from dreamcatcher.campaigns import (
    CampaignChild,
    CampaignChildAssignment,
    CampaignChildChange,
    CampaignChildNotification,
    CampaignRoundInput,
    compare_campaign_children,
    read_delivered_campaign_input,
)
from dreamcatcher.config import (
    AssignmentRoute,
    ClaudeRecipe,
)
from dreamcatcher.documents import read_json, write_json
from dreamcatcher.github import (
    CheckResult,
    IssueComment,
    IssueState,
    PullRequestMergeState,
    PullRequestState,
)
from dreamcatcher.pull_request_work import ObservedPullRequest
from dreamcatcher.state import StateDirectory

PARENT = 20
FIRST = IssueComment(
    id=1, author="alimanfoo", written_at="2026-09-23T01:00:00Z", body="Start."
)
SECOND = IssueComment(
    id=2, author="alimanfoo", written_at="2026-09-23T02:00:00Z", body="Go on."
)

CHILD = CampaignChild(
    issue=21, title="Stage 1", state=IssueState.OPEN, is_settled=True, assignment=None
)
SMITH = AssignmentRoute(
    label="dream:smith",
    claude=ClaudeRecipe(prompt="/dream:smith GH{issue}", model="opus", effort="high"),
)


def compose_lead_input(*, posts: list[IssueComment]) -> CampaignRoundInput:
    """Return the pull request input given to this lead."""
    return CampaignRoundInput(
        pull_request=90,
        pull_request_state=PullRequestState.OPEN,
        pull_request_head=HEAD,
        signals=[],
        user_posts=posts,
        children=[],
        notifications=[],
        assignment_routes=[],
    )


def read_parent_campaign(*, state: StateDirectory) -> AgentWork:
    """Return the campaign at the parent, which the test has written."""
    campaign = read_campaign(state=state, issue=PARENT)
    assert campaign is not None
    return campaign


@pytest.mark.parametrize("is_second_round_delivered", [True, False])
def test_the_delivered_input_belongs_to_the_newest_round_that_consumed_it(
    tmp_path, is_second_round_delivered
):
    state = StateDirectory(root=tmp_path)
    directory = write_campaign(state=state, issue=PARENT)
    later = PINNED + timedelta(minutes=5)
    for number, posts, ending in (
        (1, [FIRST], SuccessfulAgentRoundEnding(at=PINNED)),
        (
            2,
            [SECOND],
            SuccessfulAgentRoundEnding(at=later)
            if is_second_round_delivered
            else HarnessErroredAgentRoundEnding(at=later, status=1),
        ),
    ):
        write_round(
            directory=directory,
            number=number,
            record=AgentRoundRecord(number=number, started=PINNED, ending=ending),
            round_input=compose_lead_input(posts=posts),
        )

    delivered = read_delivered_campaign_input(
        campaign=read_parent_campaign(state=state)
    )

    newest = SECOND if is_second_round_delivered else FIRST
    assert delivered == compose_lead_input(posts=[newest])


REVIEWED = ObservedPullRequest(
    state=PullRequestState.OPEN,
    is_draft=False,
    merge_state=PullRequestMergeState.UNKNOWN,
    head="a1",
    check_result=CheckResult.PASSING,
    has_running_checks=False,
)


def compose_reviewed_pull_request(**fields) -> ObservedPullRequest:
    """Return the child's pull request as read, ready with passing checks."""
    return REVIEWED.model_copy(update=fields)


def compose_child_assignment(**fields) -> CampaignChildAssignment:
    """Return the child's assignment, whose first round consumed its input."""
    return CampaignChildAssignment.model_validate(
        {
            "identifier": "GH21-20260923-010000-assignment",
            "pull_request": 52,
            "observed_pull_request": REVIEWED,
            "round": 1,
            "ending": None,
            "is_fault": False,
        }
        | fields
    )


def compose_child(**fields) -> CampaignChild:
    """Return the first child, settled with its assignment."""
    return CampaignChild.model_validate(
        {
            "issue": 21,
            "title": "Stage 1",
            "state": IssueState.OPEN,
            "is_settled": True,
            "assignment": compose_child_assignment(),
        }
        | fields
    )


SECOND_CHILD = compose_child(issue=22, title="Stage 2", assignment=None)
ENDED = compose_child_assignment(
    observed_pull_request=None, ending=AgentWorkEndReason.COMPLETED
)
FAULTED = compose_child_assignment(observed_pull_request=None, is_fault=True)
REPLACEMENT = "GH21-20260924-010000-assignment"
CHANGES = CampaignChildChange


@pytest.mark.parametrize(
    ("previous", "current", "changes"),
    [
        ([], [compose_child(is_settled=False)], [CHANGES.ADDED]),
        (
            [compose_child()],
            [compose_child(state=IssueState.CLOSED)],
            [CHANGES.ISSUE_STATE],
        ),
        (
            [compose_child(is_settled=False)],
            [compose_child(assignment=compose_child_assignment(round=2))],
            [CHANGES.HANDBACK],
        ),
        ([compose_child(is_settled=False)], [compose_child()], [CHANGES.HANDBACK]),
        (
            [compose_child()],
            [compose_child(assignment=compose_child_assignment(round=2))],
            [CHANGES.HANDBACK],
        ),
        (
            [compose_child(assignment=None)],
            [compose_child()],
            [CHANGES.HANDBACK, CHANGES.PULL_REQUEST, CHANGES.CHECK_COMPLETION],
        ),
        (
            [compose_child(assignment=ENDED)],
            [
                compose_child(
                    assignment=compose_child_assignment(identifier=REPLACEMENT, round=1)
                )
            ],
            [CHANGES.HANDBACK, CHANGES.PULL_REQUEST, CHANGES.CHECK_COMPLETION],
        ),
        (
            [
                compose_child(
                    assignment=compose_child_assignment(
                        observed_pull_request=compose_reviewed_pull_request(
                            is_draft=True
                        )
                    )
                )
            ],
            [compose_child()],
            [CHANGES.PULL_REQUEST],
        ),
        (
            [compose_child()],
            [
                compose_child(
                    assignment=compose_child_assignment(
                        observed_pull_request=compose_reviewed_pull_request(head="b2")
                    )
                )
            ],
            [CHANGES.PULL_REQUEST, CHANGES.CHECK_COMPLETION],
        ),
        (
            [compose_child()],
            [
                compose_child(
                    assignment=compose_child_assignment(
                        observed_pull_request=compose_reviewed_pull_request(
                            head="b2", check_result=CheckResult.NONE
                        )
                    )
                )
            ],
            [CHANGES.PULL_REQUEST],
        ),
        (
            [compose_child()],
            [
                compose_child(
                    assignment=compose_child_assignment(
                        observed_pull_request=compose_reviewed_pull_request(
                            state=PullRequestState.MERGED
                        )
                    )
                )
            ],
            [CHANGES.PULL_REQUEST],
        ),
        (
            [
                compose_child(
                    assignment=compose_child_assignment(
                        observed_pull_request=compose_reviewed_pull_request(
                            check_result=CheckResult.RUNNING, has_running_checks=True
                        )
                    )
                )
            ],
            [compose_child()],
            [CHANGES.CHECK_COMPLETION],
        ),
        (
            [
                compose_child(
                    assignment=compose_child_assignment(
                        observed_pull_request=compose_reviewed_pull_request(
                            check_result=CheckResult.FAILING, has_running_checks=True
                        )
                    )
                )
            ],
            [
                compose_child(
                    assignment=compose_child_assignment(
                        observed_pull_request=compose_reviewed_pull_request(
                            check_result=CheckResult.FAILING
                        )
                    )
                )
            ],
            [CHANGES.CHECK_COMPLETION],
        ),
        (
            [compose_child()],
            [
                compose_child(
                    assignment=compose_child_assignment(
                        observed_pull_request=compose_reviewed_pull_request(
                            check_result=CheckResult.FAILING
                        )
                    )
                )
            ],
            [CHANGES.CHECK_COMPLETION],
        ),
        (
            [compose_child()],
            [
                compose_child(
                    assignment=compose_child_assignment(
                        observed_pull_request=compose_reviewed_pull_request(
                            merge_state=PullRequestMergeState.CLEAN
                        )
                    )
                )
            ],
            [CHANGES.MERGEABLE],
        ),
        ([compose_child()], [compose_child(assignment=ENDED)], [CHANGES.ENDING]),
        (
            [compose_child(assignment=ENDED)],
            [
                compose_child(
                    assignment=ENDED.model_copy(update={"identifier": REPLACEMENT})
                )
            ],
            [CHANGES.HANDBACK, CHANGES.ENDING],
        ),
        ([compose_child()], [compose_child(assignment=FAULTED)], [CHANGES.FAULT]),
        (
            [compose_child(assignment=FAULTED)],
            [
                compose_child(
                    assignment=FAULTED.model_copy(update={"identifier": REPLACEMENT})
                )
            ],
            [CHANGES.HANDBACK, CHANGES.FAULT],
        ),
    ],
    ids=[
        "added while working",
        "issue closed",
        "round finished",
        "settled again",
        "round finished between updates",
        "first assignment",
        "replacement",
        "marked ready",
        "new head",
        "new head with no checks",
        "merged",
        "checks finished",
        "last running check of a failure finished",
        "result changed",
        "became mergeable",
        "ended",
        "replacement ended",
        "fault",
        "replacement in fault",
    ],
)
def test_a_change_to_a_child_notifies_the_lead(previous, current, changes):
    notifications = compare_campaign_children(
        previous=[*previous, SECOND_CHILD], current=[*current, SECOND_CHILD]
    )

    assert notifications == [CampaignChildNotification(issue=21, changes=changes)]


def test_a_removed_child_notifies_after_the_current_children():
    notifications = compare_campaign_children(
        previous=[compose_child(), SECOND_CHILD],
        current=[SECOND_CHILD, compose_child(issue=23)],
    )

    assert notifications == [
        CampaignChildNotification(issue=23, changes=[CHANGES.ADDED]),
        CampaignChildNotification(issue=21, changes=[CHANGES.REMOVED]),
    ]


@pytest.mark.parametrize(
    ("previous", "current"),
    [
        ([compose_child(), SECOND_CHILD], [SECOND_CHILD, compose_child()]),
        (
            [compose_child(is_settled=False)],
            [
                compose_child(
                    is_settled=False,
                    state=IssueState.CLOSED,
                    assignment=compose_child_assignment(
                        round=2,
                        observed_pull_request=compose_reviewed_pull_request(
                            head="b2", merge_state=PullRequestMergeState.CLEAN
                        ),
                    ),
                )
            ],
        ),
        (
            [compose_child()],
            [
                compose_child(
                    assignment=compose_child_assignment(
                        observed_pull_request=compose_reviewed_pull_request(
                            check_result=CheckResult.FAILING, has_running_checks=True
                        )
                    )
                )
            ],
        ),
        (
            [
                compose_child(
                    assignment=compose_child_assignment(
                        observed_pull_request=compose_reviewed_pull_request(
                            merge_state=PullRequestMergeState.CLEAN
                        )
                    )
                )
            ],
            [
                compose_child(
                    assignment=compose_child_assignment(
                        observed_pull_request=compose_reviewed_pull_request(
                            merge_state=PullRequestMergeState.UNSTABLE
                        )
                    )
                )
            ],
        ),
        ([compose_child(assignment=ENDED)], [compose_child(assignment=ENDED)]),
        ([compose_child(assignment=FAULTED)], [compose_child(assignment=FAULTED)]),
        ([compose_child(assignment=None)], [compose_child(assignment=None)]),
    ],
    ids=[
        "reordered",
        "working",
        "checks still running",
        "mergeable still",
        "still ended",
        "still in fault",
        "no assignment yet",
    ],
)
def test_a_child_with_nothing_new_for_the_lead_notifies_nothing(previous, current):
    assert compare_campaign_children(previous=previous, current=current) == []


def test_a_round_input_names_the_childs_round_and_fault_as_the_lead_reads_them(
    tmp_path,
):
    path = tmp_path / "input.json"
    round_input = compose_lead_input(posts=[FIRST]).model_copy(
        update={"children": [compose_child(assignment=FAULTED)]}
    )

    write_json(document=round_input, path=path)

    written = path.read_text(encoding="utf-8")
    assert '"round": 1' in written
    assert '"is_fault": true' in written
    assert read_json(model=CampaignRoundInput, path=path) == round_input
