"""What the real gh answers about this repository. Read-only, and never in CI."""

from pathlib import Path

import pytest

from dreamcatcher.github import (
    IssuePullRequestContext,
    ParentIssue,
    PullRequestReference,
    _identify_github_account,
    _identify_github_repository,
    can_push_to_repository,
    list_blocking_issues,
    list_issues,
    list_labelling_events,
    list_labels,
    list_pull_requests,
    list_sub_issues,
    read_issue_parent,
    read_issue_pull_request_context,
)

pytestmark = pytest.mark.integration

REPOSITORY = "alimanfoo/dreamcatcher"
CHECKOUT = Path(__file__).parent.parent
# The pull request that carried the skeleton's second phase. It is merged, so it
# answers the same way for good.
MERGED = 25
MERGED_BRANCH = "dream-catcher-GH7-20260819-184158"
# The phase 4 issue, which the phase 3 issue blocks.
BLOCKED = 9
BLOCKING = 8
# The campaign issue, whose first sub-issue is one of its children.
PARENT = 593
FIRST_CHILD = 654
# An issue labelled `accepted`, a label since renamed `ready-to-implement`.
RENAMED_LABEL_ISSUE = 638


def test_this_checkout_is_this_repository():
    assert _identify_github_repository(root=CHECKOUT) == REPOSITORY


def test_gh_is_signed_in_as_somebody():
    assert _identify_github_account()


def test_gh_says_whether_the_account_can_push_here():
    assert isinstance(can_push_to_repository(repository=REPOSITORY), bool)


def test_this_repository_holds_its_dispatch_labels():
    labels = list_labels(repository=REPOSITORY)

    assert isinstance(labels, list)
    assert "agent-assignment" in [label.name for label in labels]


def test_gh_takes_the_whole_issue_listing_command():
    assert isinstance(list_issues(repository=REPOSITORY, assignee="@me"), list)


def test_a_merged_pull_request_is_found_on_its_branch():
    found = list_pull_requests(repository=REPOSITORY, branch=MERGED_BRANCH)

    assert isinstance(found, list)
    assert PullRequestReference(number=MERGED) in found


def test_a_branch_that_never_existed_comes_back_empty():
    assert (
        list_pull_requests(
            repository=REPOSITORY, branch="dreamcatcher-GH0-19700101-000000"
        )
        == []
    )


def test_gh_takes_the_linked_pull_requests_command():
    assert isinstance(
        read_issue_pull_request_context(repository=REPOSITORY, issue=BLOCKED),
        IssuePullRequestContext,
    )


def test_a_blocked_issue_names_what_blocks_it():
    found = list_blocking_issues(repository=REPOSITORY, issue=BLOCKED)

    assert isinstance(found, list)
    assert BLOCKING in [blocker.number for blocker in found]


def test_a_parent_names_its_children():
    found = list_sub_issues(repository=REPOSITORY, issue=PARENT)

    assert isinstance(found, list)
    assert (FIRST_CHILD, REPOSITORY) in [
        (child.number, child.repository) for child in found
    ]


def test_a_sub_issue_names_its_parent():
    parent = read_issue_parent(repository=REPOSITORY, issue=FIRST_CHILD)

    assert isinstance(parent, ParentIssue)
    assert (parent.number, parent.repository) == (PARENT, REPOSITORY)


def test_a_labelling_event_names_a_renamed_label_as_it_is_called_now():
    found = list_labelling_events(repository=REPOSITORY, issue=RENAMED_LABEL_ISSUE)

    assert isinstance(found, list)
    assert "ready-to-implement" in [event.label_name for event in found]
