"""Render the web status view and read back its goldens."""

import errno
import logging
import re
import socket
from contextlib import contextmanager
from dataclasses import replace
from datetime import timedelta
from enum import StrEnum
from threading import Event
from unittest.mock import MagicMock

import pytest
from clocks import DISPLAY_TIME_ZONE, PINNED
from conftest import (
    DAEMON_PID,
    FIXTURES,
    REPOSITORY,
    assert_matches_view_golden,
    extract_page_card,
)
from records import (
    HEAD,
    MERGED_INPUT,
    SCOUT_ROUTES,
    SMITH_ROUTES,
    compose_conversation_identifier,
    hold_daemon_lock_for_test,
    release_daemon_lock,
    write_assignment,
    write_daemon_run,
    write_feed,
    write_round,
    write_tick,
)
from rows import UNCLAIMED, compose_conversation_row, compose_request_row
from status_fabrications import (
    CAMPAIGN_CHILDREN,
    LOOKED_AT,
    STATUS_REPORTS,
    compose_ended_round,
    compose_running_round,
    fabricate_a_dead_daemon,
    fabricate_a_silent_round,
    fabricate_campaign_report,
    fabricate_campaigns,
    fabricate_conversation,
    fabricate_everything,
    fabricate_nothing,
    fabricate_titles_and_pull_request_states,
    write_assignment_with_rounds,
    write_running_daemon,
)
from werkzeug.test import TestResponse

import dreamcatcher.status.report as report_module
import dreamcatcher.web.app as web_app_module
import dreamcatcher.web.server as web_server_module
from dreamcatcher.agent_work import (
    AgentWorkEnding,
    AgentWorkEndReason,
    find_agent_work,
    read_agent_work_at_issue,
)
from dreamcatcher.campaigns import (
    CampaignChildChange,
    CampaignChildNotification,
    CampaignRoundInput,
)
from dreamcatcher.daemon_runs import RecordedRoute
from dreamcatcher.documents import append_text, write_text
from dreamcatcher.errors import ReportableError
from dreamcatcher.feed import FeedLine
from dreamcatcher.github import IssueState, PullRequestState
from dreamcatcher.harness_adapters import AgentWorkKind
from dreamcatcher.pull_request_work import (
    cancel_pull_request_work,
    complete_pull_request_work,
)
from dreamcatcher.scheduler.models import (
    CampaignPullRequestUnavailableFinding,
    GlobalCooldown,
    IssueCommentsFinding,
    IssueReference,
    RequestConsumedFinding,
    SchedulerRecord,
    StartTimeFinding,
)
from dreamcatcher.state import StateDirectory
from dreamcatcher.status import AgentWorkStatusValue
from dreamcatcher.web import serve_web, serve_web_in_background
from dreamcatcher.web.app import _create_app
from dreamcatcher.web.server import (
    _WEB_BASE_PORT,
    WEB_HOST,
    create_web_server,
    run_web_server_in_background,
)

WEB_STATUS_REPORTS = {
    **STATUS_REPORTS,
    "titles-and-pull-requests": fabricate_titles_and_pull_request_states,
}
WEB_ASSIGNMENT_PAGES = {
    "cancelled": (fabricate_everything, "GH70-20260819-184158-assignment"),
    "complete": (fabricate_everything, "GH12-20260819-184158-assignment"),
    "fault": (fabricate_everything, "GH9-20260819-184158-assignment"),
    "silent-round": (fabricate_a_silent_round, "GH13-20260819-184158-assignment"),
    "waiting-to-start": (fabricate_everything, "GH44-20260819-184158-assignment"),
    "working": (fabricate_everything, "GH13-20260819-184158-assignment"),
}


def render_home(*, state: StateDirectory) -> str:
    """Render the home page against a pinned clock."""
    application = _create_app(
        state=state, clock=lambda: LOOKED_AT, zone=DISPLAY_TIME_ZONE
    )
    response = application.test_client().get("/")
    assert response.status_code == 200
    return response.get_data(as_text=True)


def render_assignment(*, state: StateDirectory, identifier: str) -> str:
    """Render one assignment page against a pinned clock."""
    application = _create_app(
        state=state, clock=lambda: LOOKED_AT, zone=DISPLAY_TIME_ZONE
    )
    response = application.test_client().get(f"/work/{identifier}")
    assert response.status_code == 200
    return response.get_data(as_text=True)


def render_conversation(*, state: StateDirectory, issue: int) -> str:
    """Render one conversation page against a pinned clock."""
    application = _create_app(
        state=state, clock=lambda: LOOKED_AT, zone=DISPLAY_TIME_ZONE
    )
    response = application.test_client().get(
        f"/work/GH{issue}-20260819-184158-conversation"
    )
    assert response.status_code == 200
    return response.get_data(as_text=True)


def extract_article(*, page: str, identifier: str) -> str:
    """Return the article with this element identifier, up to its closing tag."""
    start = page.index(f'<article id="{identifier}"')
    return page[start : page.index("</article>", start)]


def _read_tail(
    *, state: StateDirectory, identifier: str, position: str
) -> TestResponse:
    application = _create_app(
        state=state, clock=lambda: LOOKED_AT, zone=DISPLAY_TIME_ZONE
    )
    return application.test_client().get(
        f"/work/{identifier}/tail",
        query_string={"position": position},
    )


def _find_feed_path(*, state: StateDirectory, identifier: str, number: int):
    assignment = find_agent_work(state=state, identifier=identifier)
    assert assignment is not None
    return assignment.compose_round_paths(number=number).feed


def _read_position(*, response: TestResponse) -> str:
    match = re.search(r'id="position"[^>]*value="([^"]+)"', response.text)
    assert match is not None
    return match[1]


@pytest.mark.parametrize("name", sorted(WEB_STATUS_REPORTS))
def test_a_state_directory_renders_as_its_golden_home(name, tmp_path, pytestconfig):
    state = StateDirectory(root=tmp_path)
    WEB_STATUS_REPORTS[name](state=state)

    page = render_home(state=state)

    assert_matches_view_golden(
        rendered=page,
        path=FIXTURES / "web" / f"{name}.html",
        config=pytestconfig,
    )


def test_an_empty_home_names_every_routed_label(tmp_path):
    state = StateDirectory(root=tmp_path)
    fabricate_nothing(state=state)
    write_daemon_run(
        state=state,
        pid=DAEMON_PID,
        routes=[
            *SMITH_ROUTES,
            *SCOUT_ROUTES,
            RecordedRoute(label="dream:zebra", kind=AgentWorkKind.ASSIGNMENT),
        ],
    )

    page = render_home(state=state)

    assert (
        "Assign an issue to yourself and label it with "
        "dream:smith or dream:zebra to create an assignment." in page
    )
    assert (
        "Assign an issue to yourself, label it with dream:scout and post a comment "
        "to start a conversation." in page
    )


def test_an_empty_home_says_how_to_route_an_unrouted_kind(tmp_path):
    state = StateDirectory(root=tmp_path)
    fabricate_nothing(state=state)
    write_daemon_run(state=state, pid=DAEMON_PID, routes=SCOUT_ROUTES)

    page = render_home(state=state)

    assert 'id="assignment-tab"' in page
    assert 'id="conversation-tab"' in page
    assert 'id="campaign-tab"' in page
    assert (
        "Add a [[campaign]] route to dreamcatcher.toml and restart the daemon "
        "to enable campaigns. "
        '<a class="guidance-link" '
        'href="https://alimanfoo.github.io/dreamcatcher/start-a-campaign/'
        '#configure-a-campaign-route" target="_blank" '
        'rel="noopener noreferrer">Configure a campaign route</a>' in page
    )
    assert (
        "Assign an issue to yourself, label it with dream:scout and post a comment "
        "to start a conversation." in page
    )


@pytest.mark.parametrize("issue", [60, 61])
def test_a_campaign_renders_as_its_golden_page(issue, tmp_path, pytestconfig):
    state = StateDirectory(root=tmp_path)
    fabricate_campaign_report(state=state)

    page = render_assignment(
        state=state, identifier=f"GH{issue}-20260819-184158-campaign"
    )

    assert_matches_view_golden(
        rendered=page,
        path=FIXTURES / "web" / "campaigns" / f"GH{issue}.html",
        config=pytestconfig,
    )


def test_a_lead_rounds_trigger_links_each_sub_issue_it_names(tmp_path):
    state = StateDirectory(root=tmp_path)
    fabricate_campaign_report(state=state)
    identifier = "GH60-20260819-184158-campaign"
    write_round(
        directory=state.work / identifier,
        number=2,
        record=compose_ended_round(minute=5, number=2),
        round_input=CampaignRoundInput(
            pull_request=90,
            pull_request_state=PullRequestState.OPEN,
            pull_request_head=HEAD,
            signals=[],
            children=CAMPAIGN_CHILDREN,
            notifications=[
                CampaignChildNotification(
                    issue=63,
                    changes=[
                        CampaignChildChange.ISSUE_STATE,
                        CampaignChildChange.ENDING,
                    ],
                ),
                CampaignChildNotification(
                    issue=68, changes=[CampaignChildChange.REMOVED]
                ),
            ],
            user_posts=[],
            assignment_routes=[],
        ),
    )
    link = (
        '<a class="issue-number" href="https://github.com/{repository}/issues/{issue}"'
        ' target="_blank" rel="noopener noreferrer">#{issue}</a>'
    )
    trigger = (
        f"{link.format(repository=REPOSITORY, issue=63)}: closed, ended; "
        f"{link.format(repository=REPOSITORY, issue=68)}: removed"
    )

    page = render_assignment(state=state, identifier=identifier)
    tail = _read_tail(state=state, identifier=identifier, position="2:0")

    assert f'<span class="round-trigger">{trigger}</span>' in page
    assert f'<span class="round-trigger">{trigger}</span>' in tail.text
    assert "round 2: #63: closed, ended; #68: removed" in page


@pytest.mark.parametrize(
    ("identifier", "kind"),
    [
        ("GH13-20260819-184158-assignment", "assignment"),
        ("GH8-20260819-184158-conversation", "conversation"),
        ("GH60-20260819-184158-campaign", "campaign"),
    ],
)
def test_a_work_page_names_its_kind_and_links_home_to_its_tab(
    identifier, kind, tmp_path
):
    state = StateDirectory(root=tmp_path)
    fabricate_conversation(state=state)
    fabricate_everything(state=state, other_rows=fabricate_campaigns(state=state))

    page = render_assignment(state=state, identifier=identifier)

    assert f'<p class="agent-work-kind">{kind}</p>' in page
    assert f'<a class="agent-work-navigation" href="/#{kind}">&lt; home</a>' in page
    assert f'id="{kind}-tab" class="work-tab" href="#{kind}"' in render_home(
        state=state
    )


@pytest.mark.parametrize(
    ("children", "summary"), [(None, "sub-issues unknown"), ([], "no sub-issues")]
)
def test_a_campaign_with_no_children_to_show_says_why_and_shows_no_cards(
    children, summary, tmp_path
):
    state = StateDirectory(root=tmp_path)
    write_running_daemon(state=state)
    campaign_row, *other_rows = fabricate_campaigns(state=state)
    write_tick(
        state=state,
        tick=SchedulerRecord(
            at=LOOKED_AT,
            finished=LOOKED_AT,
            rows=[campaign_row.model_copy(update={"children": children}), *other_rows],
        ),
    )

    page = render_home(state=state)
    children_block = page[
        page.index('<details id="GH60-20260819-184158-campaign-children"') :
    ]
    children_block = children_block[: children_block.index("</details>")]

    assert f"<summary>{summary}</summary>" in children_block
    assert "<article" not in children_block


@pytest.mark.parametrize(
    ("issue_state", "words", "is_closed"),
    [(IssueState.OPEN, "open", False), (IssueState.CLOSED, "closed", True)],
)
def test_a_campaign_sub_issue_with_no_assignment_or_request_shows_its_state_alone(
    issue_state, words, is_closed, tmp_path
):
    state = StateDirectory(root=tmp_path)
    write_running_daemon(state=state)
    campaign_row, *other_rows = fabricate_campaigns(state=state)
    children = [
        child.model_copy(update={"state": issue_state}) if child.issue == 66 else child
        for child in CAMPAIGN_CHILDREN
    ]
    write_tick(
        state=state,
        tick=SchedulerRecord(
            at=LOOKED_AT,
            finished=LOOKED_AT,
            rows=[campaign_row.model_copy(update={"children": children}), *other_rows],
        ),
    )

    page = render_home(state=state)
    prefix = "GH60-20260819-184158-campaign-"
    sub_issue = extract_article(page=page, identifier=f"{prefix}sub-issue-66")

    assert re.sub(r"<[^>]+>", " ", sub_issue).split() == ["#66", "Issue", "66", words]
    assert ('class="sub-issue-card is-closed"' in sub_issue) is is_closed
    assert f'id="{prefix}GH64-20260819-184158-assignment"' in page
    assert f'id="{prefix}request-65-' in page


def test_a_card_that_appears_within_a_campaign_too_has_an_identifier_for_each(
    tmp_path,
):
    state = StateDirectory(root=tmp_path)
    fabricate_everything(state=state, other_rows=fabricate_campaigns(state=state))

    page = render_home(state=state)
    identifiers = re.findall(r'\bid="([^"]+)"', page)

    assert "GH64-20260819-184158-assignment" in identifiers
    assert (
        "GH60-20260819-184158-campaign-GH64-20260819-184158-assignment" in identifiers
    )
    assert len(identifiers) == len(set(identifiers))


def test_campaign_sub_issues_share_the_tab_order(tmp_path):
    state = StateDirectory(root=tmp_path)
    campaign, *rows = fabricate_campaigns(state=state)
    fabricate_everything(
        state=state,
        other_rows=[
            campaign,
            compose_request_row(
                issue=63,
                finding=StartTimeFinding(
                    linked_pull_requests=[], blocking_issues=[IssueReference(number=66)]
                ),
            ),
            compose_request_row(
                issue=66,
                finding=StartTimeFinding(linked_pull_requests=[61], blocking_issues=[]),
            ),
            *rows,
        ],
    )

    page = render_home(state=state)
    prefix = 'id="GH60-20260819-184158-campaign-'
    assert (
        page.index(f"{prefix}GH64-20260819-184158-assignment")
        < page.index(f"{prefix}request-65-")
        < page.index(f"{prefix}request-66-")
        < page.index(f"{prefix}request-63-")
        < page.index(f"{prefix}sub-issue-69")
    )
    ended = page.index(
        '<details class="ended-work">', page.index(f"{prefix}sub-issue-69")
    )
    assert (
        ended
        < page.index("<summary>1 ended assignment</summary>", ended)
        < page.index(f"{prefix}GH63-20260819-184158-assignment")
        < page.index("</details>", ended)
    )
    assert "<summary>1 ended campaign</summary>" in page


def test_requests_whose_labels_differ_only_in_spacing_have_their_own_identifiers(
    tmp_path,
):
    state = StateDirectory(root=tmp_path)
    write_running_daemon(state=state)
    write_tick(
        state=state,
        tick=SchedulerRecord(
            at=LOOKED_AT,
            finished=LOOKED_AT,
            rows=[
                *fabricate_campaigns(state=state),
                *(
                    compose_request_row(issue=65, label=label, finding=UNCLAIMED)
                    for label in ("test:cards one", "test:cards-one")
                ),
            ],
        ),
    )

    page = render_home(state=state)
    identifiers = re.findall(r'\bid="([^"]+)"', page)

    assert {
        f"{prefix}request-65-{label}"
        for prefix in ("", "GH60-20260819-184158-campaign-")
        for label in ("test%3Acards%20one", "test%3Acards-one")
    } <= set(identifiers)
    assert len(identifiers) == len(set(identifiers))


@pytest.mark.parametrize("name", sorted(WEB_ASSIGNMENT_PAGES))
def test_an_assignment_renders_as_its_golden_page(name, tmp_path, pytestconfig):
    state = StateDirectory(root=tmp_path)
    fabricate, identifier = WEB_ASSIGNMENT_PAGES[name]
    fabricate(state=state)

    page = render_assignment(state=state, identifier=identifier)

    assert_matches_view_golden(
        rendered=page,
        path=FIXTURES / "web" / "assignments" / f"{name}.html",
        config=pytestconfig,
    )


def test_a_work_page_opens_with_its_work_card_without_a_link_to_itself(tmp_path):
    state = StateDirectory(root=tmp_path)
    fabricate_everything(state=state)
    identifier = "GH13-20260819-184158-assignment"

    card = extract_article(page=render_home(state=state), identifier=identifier)
    page = render_assignment(state=state, identifier=identifier)
    page_card = extract_page_card(page=page)

    for fragment in (
        '<span class="title">Issue 13</span>',
        ">PR #52</a>",
        "<span>dream:smith · claude · opus[1m] · xhigh</span>",
        '<span class="chip status-working">working</span>',
        '<p class="card-detail">round 2, 1 post, running 1h 30m, last output '
        "1h 29m ago</p>",
    ):
        assert fragment in card
        assert fragment in page_card
    assert '<h1 id="agent-work-heading">' in page_card
    assert "agent-work-open" not in page_card
    assert "latest-output" not in page_card
    assert "<dt>" not in page


def test_an_assignment_with_no_pull_request_yet_shows_none_on_its_card_or_page(
    tmp_path,
):
    state = StateDirectory(root=tmp_path)
    state.bootstrap()
    write_daemon_run(state=state, pid=DAEMON_PID)
    identifier = "GH13-20260819-184158-assignment"
    write_assignment(state=state, identifier=identifier, issue=13, pull_request=None)

    home = render_home(state=state)
    page = render_assignment(state=state, identifier=identifier)

    assert 'class="pr-chip"' not in home
    assert 'class="pr-chip"' not in page
    assert "/pull/" not in page


def test_assignment_page_asks_once_whether_the_daemon_runs(tmp_path, monkeypatch):
    state = StateDirectory(root=tmp_path)
    fabricate_everything(state=state)
    probe = MagicMock(wraps=report_module.is_daemon_lock_held)
    monkeypatch.setattr(report_module, "is_daemon_lock_held", probe)

    render_assignment(state=state, identifier="GH13-20260819-184158-assignment")

    probe.assert_called_once_with(path=state.lock)


def test_assignment_page_requests_a_stop_for_its_running_round(tmp_path):
    state = StateDirectory(root=tmp_path)
    fabricate_everything(state=state)
    identifier = "GH13-20260819-184158-assignment"
    application = _create_app(
        state=state, clock=lambda: LOOKED_AT, zone=DISPLAY_TIME_ZONE
    )
    client = application.test_client()

    page = client.get(f"/work/{identifier}")

    assert page.status_code == 200
    assert f'action="/work/{identifier}/stop/2"' in page.text

    response = client.post(
        f"/work/{identifier}/stop/2",
        headers={"Origin": "http://localhost"},
    )

    assert response.status_code == 303
    assert response.location == f"/work/{identifier}"
    assignment = find_agent_work(state=state, identifier=identifier)
    assert assignment is not None
    paths = assignment.compose_round_paths(number=2)
    assert paths.stop_request.read_text(encoding="utf-8") == ""
    assert (
        f'action="/work/{identifier}/stop/2"'
        not in client.get(f"/work/{identifier}").text
    )


def test_an_old_assignment_stop_submission_cannot_stop_the_next_round(tmp_path):
    state = StateDirectory(root=tmp_path)
    fabricate_everything(state=state)
    identifier = "GH13-20260819-184158-assignment"
    client = _create_app(state=state, clock=lambda: LOOKED_AT).test_client()

    response = client.post(
        f"/work/{identifier}/stop/1",
        headers={"Origin": "http://localhost"},
    )

    assert response.status_code == 303
    assignment = find_agent_work(state=state, identifier=identifier)
    assert assignment is not None
    assert not assignment.compose_round_paths(number=2).stop_request.exists()


@pytest.mark.parametrize("origin", [None, "https://example.com"])
def test_assignment_stop_requests_must_come_from_the_page(tmp_path, origin):
    state = StateDirectory(root=tmp_path)
    fabricate_everything(state=state)
    identifier = "GH13-20260819-184158-assignment"
    client = _create_app(state=state, clock=lambda: LOOKED_AT).test_client()
    headers = {} if origin is None else {"Origin": origin}

    response = client.post(f"/work/{identifier}/stop/2", headers=headers)

    assert response.status_code == 403
    assignment = find_agent_work(state=state, identifier=identifier)
    assert assignment is not None
    assert not assignment.compose_round_paths(number=2).stop_request.exists()


def test_assignment_stop_control_needs_a_daemon_and_harness_session(tmp_path):
    state = StateDirectory(root=tmp_path)
    fabricate_everything(state=state)
    identifier = "GH60-20260819-184158-assignment"
    directory = write_assignment(
        state=state,
        identifier=identifier,
        issue=60,
        harness_session_identifier=None,
    )
    write_round(directory=directory, number=1, record=compose_running_round(minute=30))

    without_session = render_assignment(state=state, identifier=identifier)

    assert f'action="/work/{identifier}/stop/1"' not in without_session

    release_daemon_lock(path=state.lock)
    without_daemon = render_assignment(
        state=state, identifier="GH13-20260819-184158-assignment"
    )

    assert 'action="/work/GH13-20260819-184158-assignment/stop/2"' not in without_daemon


def test_assignment_tail_updates_the_stop_and_cancel_controls(tmp_path):
    state = StateDirectory(root=tmp_path)
    fabricate_everything(state=state)
    identifier = "GH13-20260819-184158-assignment"
    client = _create_app(state=state, clock=lambda: LOOKED_AT).test_client()
    page = client.get(f"/work/{identifier}")

    response = client.get(
        f"/work/{identifier}/tail",
        query_string={"position": _read_position(response=page)},
    )

    assert response.status_code == 200
    assert (
        '<div id="agent-work-foot" class="agent-work-foot" '
        'hx-swap-oob="morph">' in response.text
    )
    assert f'action="/work/{identifier}/stop/2"' in response.text
    assert f'action="/work/{identifier}/cancel"' in response.text


def test_assignment_tail_offers_a_hand_resume_only_while_no_round_runs(tmp_path):
    state = StateDirectory(root=tmp_path)
    fabricate_everything(state=state)
    identifier = "GH13-20260819-184158-assignment"
    client = _create_app(state=state, clock=lambda: LOOKED_AT).test_client()
    page = client.get(f"/work/{identifier}")
    query = {"position": _read_position(response=page)}

    working = client.get(f"/work/{identifier}/tail", query_string=query)
    release_daemon_lock(path=state.lock)
    without_daemon = client.get(f"/work/{identifier}/tail", query_string=query)

    assert "<summary>resume by hand</summary>" not in working.text
    assert "<summary>resume by hand</summary>" in without_daemon.text
    assert "claude --resume abc-123" in without_daemon.text


def test_a_completed_assignment_whose_worktree_is_gone_offers_no_hand_resume(
    tmp_path,
):
    state = StateDirectory(root=tmp_path)
    fabricate_everything(state=state)
    identifier = "GH12-20260819-184158-assignment"
    worktree = state.worktrees / identifier
    worktree.rmdir()

    page = render_assignment(state=state, identifier=identifier)

    assert "<summary>resume by hand</summary>" not in page
    assert state.describe_path(path=worktree) not in page
    assert "claude --resume" not in page


def test_a_cancelled_assignment_offers_a_hand_resume_from_its_worktree(tmp_path):
    state = StateDirectory(root=tmp_path)
    fabricate_everything(state=state)
    identifier = "GH70-20260819-184158-assignment"

    page = render_assignment(state=state, identifier=identifier)

    assert "<summary>resume by hand</summary>" in page
    assert f"cd {state.describe_path(path=state.worktrees / identifier)}" in page
    assert "claude --resume abc-123" in page


def test_a_stale_assignment_stop_request_is_already_done(tmp_path):
    state = StateDirectory(root=tmp_path)
    fabricate_everything(state=state)
    identifier = "GH12-20260819-184158-assignment"
    client = _create_app(state=state, clock=lambda: LOOKED_AT).test_client()

    response = client.post(
        f"/work/{identifier}/stop/2",
        headers={"Origin": "http://localhost"},
    )

    assert response.status_code == 303
    assignment = find_agent_work(state=state, identifier=identifier)
    assert assignment is not None
    assert not assignment.compose_round_paths(number=2).stop_request.exists()


def test_an_unknown_assignment_cannot_receive_a_stop_request(tmp_path):
    state = StateDirectory(root=tmp_path)
    client = _create_app(state=state, clock=lambda: LOOKED_AT).test_client()

    response = client.post(
        "/work/unknown/stop/1",
        headers={"Origin": "http://localhost"},
    )

    assert response.status_code == 404


def test_assignment_page_cancels_its_assignment(tmp_path):
    state = StateDirectory(root=tmp_path)
    fabricate_everything(state=state)
    identifier = "GH13-20260819-184158-assignment"
    client = _create_app(state=state, clock=lambda: LOOKED_AT).test_client()

    page = client.get(f"/work/{identifier}")

    assert f'action="/work/{identifier}/cancel"' in page.text

    response = client.post(
        f"/work/{identifier}/cancel",
        headers={"Origin": "http://localhost"},
    )

    assert response.status_code == 303
    assert response.location == f"/work/{identifier}"
    assignment = find_agent_work(state=state, identifier=identifier)
    assert assignment is not None
    assert assignment.ending == AgentWorkEnding(
        at=LOOKED_AT, reason=AgentWorkEndReason.CANCELLED
    )
    assert assignment.compose_round_paths(number=2).stop_request.is_file()


@pytest.mark.parametrize(
    "identifier", ["GH12-20260819-184158-assignment", "GH70-20260819-184158-assignment"]
)
def test_an_ended_assignment_offers_no_cancel_control(tmp_path, identifier):
    state = StateDirectory(root=tmp_path)
    fabricate_everything(state=state)

    page = render_assignment(state=state, identifier=identifier)

    assert "/cancel" not in page


def test_a_cancelled_assignment_still_working_offers_no_cancel_control(tmp_path):
    state = StateDirectory(root=tmp_path)
    fabricate_everything(state=state)
    identifier = "GH13-20260819-184158-assignment"
    assignment = find_agent_work(state=state, identifier=identifier)
    assert assignment is not None
    cancel_pull_request_work(work=assignment, at=LOOKED_AT)

    page = render_assignment(state=state, identifier=identifier)

    assert 'class="chip status-working">working</span>' in page
    assert "/cancel" not in page


@pytest.mark.parametrize("origin", [None, "https://example.com"])
def test_assignment_cancels_must_come_from_the_page(tmp_path, origin):
    state = StateDirectory(root=tmp_path)
    fabricate_everything(state=state)
    identifier = "GH13-20260819-184158-assignment"
    client = _create_app(state=state, clock=lambda: LOOKED_AT).test_client()
    headers = {} if origin is None else {"Origin": origin}

    response = client.post(f"/work/{identifier}/cancel", headers=headers)

    assert response.status_code == 403
    assignment = find_agent_work(state=state, identifier=identifier)
    assert assignment is not None
    assert assignment.is_open


def test_a_stale_assignment_cancel_changes_nothing(tmp_path):
    state = StateDirectory(root=tmp_path)
    fabricate_everything(state=state)
    identifier = "GH70-20260819-184158-assignment"
    client = _create_app(state=state, clock=lambda: LOOKED_AT).test_client()

    response = client.post(
        f"/work/{identifier}/cancel",
        headers={"Origin": "http://localhost"},
    )

    assert response.status_code == 303
    assignment = find_agent_work(state=state, identifier=identifier)
    assert assignment is not None
    assert assignment.ending == AgentWorkEnding(
        at=PINNED + timedelta(minutes=10), reason=AgentWorkEndReason.CANCELLED
    )


def test_an_assignment_cancel_that_a_completion_beats_changes_nothing(
    tmp_path, monkeypatch
):
    # The wrap-up round records its completion after the page read the
    # assignment as open, and before the cancel records its ending.
    state = StateDirectory(root=tmp_path)
    fabricate_everything(state=state)
    identifier = "GH13-20260819-184158-assignment"
    client = _create_app(state=state, clock=lambda: LOOKED_AT).test_client()
    find_work = web_app_module.find_agent_work

    def find_then_complete(*, state, identifier):
        work = find_work(state=state, identifier=identifier)
        assert work is not None
        complete_pull_request_work(work=work, clock=lambda: PINNED, final_output=None)
        return work

    monkeypatch.setattr(web_app_module, "find_agent_work", find_then_complete)

    response = client.post(
        f"/work/{identifier}/cancel",
        headers={"Origin": "http://localhost"},
    )

    assert response.status_code == 303
    assert response.location == f"/work/{identifier}"
    assignment = find_agent_work(state=state, identifier=identifier)
    assert assignment is not None
    assert assignment.ending == AgentWorkEnding(
        at=PINNED, reason=AgentWorkEndReason.COMPLETED
    )
    assert not assignment.compose_round_paths(number=2).stop_request.exists()


def test_an_unknown_assignment_cannot_be_cancelled(tmp_path):
    state = StateDirectory(root=tmp_path)
    client = _create_app(state=state, clock=lambda: LOOKED_AT).test_client()

    response = client.post(
        "/work/unknown/cancel",
        headers={"Origin": "http://localhost"},
    )

    assert response.status_code == 404


def test_assignment_page_requests_a_retry_for_its_fault(tmp_path):
    state = StateDirectory(root=tmp_path)
    fabricate_everything(state=state)
    identifier = "GH9-20260819-184158-assignment"
    client = _create_app(state=state, clock=lambda: LOOKED_AT).test_client()

    page = client.get(f"/work/{identifier}")

    assert f'action="/work/{identifier}/retry/2"' in page.text

    response = client.post(
        f"/work/{identifier}/retry/2",
        headers={"Origin": "http://localhost"},
    )

    assert response.status_code == 303
    assert response.location == f"/work/{identifier}"
    assignment = find_agent_work(state=state, identifier=identifier)
    assert assignment is not None
    assert assignment.retry_requested_at == LOOKED_AT
    assert (
        f'action="/work/{identifier}/retry/2"'
        not in client.get(f"/work/{identifier}").text
    )


def test_assignment_tail_offers_the_retry_control(tmp_path):
    state = StateDirectory(root=tmp_path)
    fabricate_everything(state=state)
    identifier = "GH9-20260819-184158-assignment"

    response = _read_tail(state=state, identifier=identifier, position="1:0")

    card = extract_page_card(page=response.text)

    assert 'class="agent-work-page-card" hx-swap-oob="morph">' in card
    assert f'action="/work/{identifier}/retry/2"' in card


@pytest.mark.parametrize(
    ("identifier", "number"),
    [("GH9-20260819-184158-assignment", 1), ("GH12-20260819-184158-assignment", 2)],
)
def test_an_assignment_retry_needs_its_fault_at_the_submitted_round(
    tmp_path, identifier, number
):
    state = StateDirectory(root=tmp_path)
    fabricate_everything(state=state)
    client = _create_app(state=state, clock=lambda: LOOKED_AT).test_client()

    response = client.post(
        f"/work/{identifier}/retry/{number}",
        headers={"Origin": "http://localhost"},
    )

    assert response.status_code == 303
    assignment = find_agent_work(state=state, identifier=identifier)
    assert assignment is not None
    assert assignment.retry_requested_at is None


@pytest.mark.parametrize("origin", [None, "https://example.com"])
def test_assignment_retry_requests_must_come_from_the_page(tmp_path, origin):
    state = StateDirectory(root=tmp_path)
    fabricate_everything(state=state)
    identifier = "GH9-20260819-184158-assignment"
    client = _create_app(state=state, clock=lambda: LOOKED_AT).test_client()
    headers = {} if origin is None else {"Origin": origin}

    response = client.post(f"/work/{identifier}/retry/2", headers=headers)

    assert response.status_code == 403
    assignment = find_agent_work(state=state, identifier=identifier)
    assert assignment is not None
    assert assignment.retry_requested_at is None


def test_an_unknown_assignment_cannot_receive_a_retry_request(tmp_path):
    state = StateDirectory(root=tmp_path)
    client = _create_app(state=state, clock=lambda: LOOKED_AT).test_client()

    response = client.post(
        "/work/unknown/retry/2",
        headers={"Origin": "http://localhost"},
    )

    assert response.status_code == 404


def test_a_home_card_links_to_its_exact_assignment(tmp_path):
    state = StateDirectory(root=tmp_path)
    fabricate_everything(state=state)

    page = render_home(state=state)

    assignment_link = (
        'class="agent-work-open" href="/work/GH13-20260819-184158-assignment" '
        'aria-label="Open assignment GH13-20260819-184158-assignment"'
    )
    assert assignment_link in page
    assert page.count('href="/work/GH13-20260819-184158-assignment"') == 1
    card = extract_article(page=page, identifier="GH13-20260819-184158-assignment")
    assert (
        card.index('class="pr-chip"')
        < card.index(assignment_link)
        < card.index('class="card-detail"')
    )


def test_status_classes_do_not_depend_on_status_wording(tmp_path, monkeypatch):
    state = StateDirectory(root=tmp_path)
    fabricate_conversation(state=state)
    fabricate_everything(
        state=state,
        other_rows=[
            compose_conversation_row(
                finding=IssueCommentsFinding(new_comments=0),
                agent_work_identifier=compose_conversation_identifier(issue=8),
            )
        ],
    )

    # A real rewording changes each member's string value, which patching
    # __str__ alone would leave in place, so swap in members that share the
    # names and change the wording.

    reworded = StrEnum(
        "reworded",
        {status.name: f"reworded {status}" for status in AgentWorkStatusValue},
    )

    compose_home_view = web_app_module.compose_home_view
    compose_agent_live_state = web_app_module.compose_agent_live_state

    def reword_home_view(**kwargs):
        view = compose_home_view(**kwargs)
        return replace(
            view,
            sections=tuple(
                replace(
                    section,
                    active=tuple(
                        replace(
                            card,
                            status=reworded[card.status.name],
                            status_words=str(reworded[card.status.name]),
                        )
                        for card in section.active
                    ),
                )
                for section in view.sections
            ),
        )

    def reword_agent_live_state(**kwargs):
        live = compose_agent_live_state(**kwargs)
        status = reworded[live.card.status.name]
        return replace(
            live, card=replace(live.card, status=status, status_words=str(status))
        )

    monkeypatch.setattr(web_app_module, "compose_home_view", reword_home_view)
    monkeypatch.setattr(
        web_app_module, "compose_agent_live_state", reword_agent_live_state
    )

    home = render_home(state=state)
    assignment_page = render_assignment(
        state=state, identifier="GH20-20260819-184158-assignment"
    )
    conversation_page = render_conversation(state=state, issue=8)
    card = extract_article(page=home, identifier="GH20-20260819-184158-assignment")
    conversation_card = extract_article(
        page=home, identifier="GH8-20260819-184158-conversation"
    )

    assert '<span class="chip status-idle">reworded idle</span>' in card
    assert '<span class="chip status-idle">reworded idle</span>' in conversation_card
    assert '<span class="chip status-idle">reworded idle</span>' in (
        extract_page_card(page=assignment_page)
    )
    assert '<span class="chip status-idle">reworded idle</span>' in (
        extract_page_card(page=conversation_page)
    )


def test_an_idle_assignment_status_uses_the_status_wording(tmp_path):
    state = StateDirectory(root=tmp_path)
    fabricate_everything(state=state)

    page = render_assignment(
        state=state,
        identifier="GH20-20260819-184158-assignment",
    )

    card = extract_page_card(page=page)

    assert '<span class="chip status-idle">idle</span>' in card
    assert "[IDLE]" not in page


def test_assignment_page_polls_its_tail_from_the_last_complete_line(tmp_path):
    state = StateDirectory(root=tmp_path)
    fabricate_everything(state=state)
    identifier = "GH13-20260819-184158-assignment"
    feed_path = _find_feed_path(state=state, identifier=identifier, number=2)

    page = render_assignment(state=state, identifier=identifier)

    assert f'id="position" name="position" value="2:{feed_path.stat().st_size}"' in page
    assert (
        f'id="records" class="feed-records" '
        f'hx-get="/work/{identifier}/tail" hx-trigger="every 1s" '
        'hx-include="#position" hx-select=".feed-round" hx-swap="beforeend"' in page
    )


def test_assignment_page_before_its_first_round_starts_at_the_first_position(tmp_path):
    state = StateDirectory(root=tmp_path)
    fabricate_everything(state=state)

    page = render_assignment(
        state=state,
        identifier="GH44-20260819-184158-assignment",
    )

    assert 'id="position" name="position" value="0:0"' in page
    assert '<p id="empty-feed" class="empty">-- no feed yet --</p>' in page


def test_assignment_page_ids_are_unique(tmp_path):
    state = StateDirectory(root=tmp_path)
    fabricate_everything(state=state)

    page = render_assignment(
        state=state,
        identifier="GH13-20260819-184158-assignment",
    )
    identifiers = re.findall(r'\bid="([^"]+)"', page)

    assert len(identifiers) == len(set(identifiers))


def test_agent_work_script_follows_only_when_the_feed_was_at_its_end(tmp_path):
    state = StateDirectory(root=tmp_path)
    state.bootstrap()
    application = _create_app(
        state=state, clock=lambda: LOOKED_AT, zone=DISPLAY_TIME_ZONE
    )

    response = application.test_client().get("/static/agent-work.js")
    script = response.get_data(as_text=True)

    assert response.status_code == 200
    assert 'feed.addEventListener("htmx:beforeSwap"' in script
    assert 'feed.addEventListener("htmx:afterSwap"' in script
    assert re.search(r'feed\.addEventListener\(\s+"scroll"', script)
    assert "shouldFollowFeed = isFeedAtEnd();" in script
    assert "wheel" not in script
    assert "if (shouldFollowFeed) {" in script
    assert 'agentWorkSidebar.addEventListener("click"' in script
    assert 'currentRoundLink?.setAttribute("aria-current", "true")' in script
    assert "focusedRoundLink?.focus({ preventScroll: true })" in script


def test_ended_assignment_cards_are_separated_by_rules(tmp_path):
    state = StateDirectory(root=tmp_path)
    fabricate_everything(state=state)

    page = render_home(state=state)
    application = _create_app(
        state=state, clock=lambda: LOOKED_AT, zone=DISPLAY_TIME_ZONE
    )
    stylesheet = (
        application.test_client().get("/static/matrix.css").get_data(as_text=True)
    )

    ended = page[page.index('<details class="ended-work">') :]
    assert 'class="agent-work-card is-ended"' in ended
    assert re.search(
        r"\.agent-work-card,[^{]*\{[^}]*border-bottom: var\(--line\) solid",
        stylesheet,
        re.DOTALL,
    )


def test_ended_assignments_are_ordered_by_when_they_ended(tmp_path):
    state = StateDirectory(root=tmp_path)
    state.bootstrap()
    write_daemon_run(state=state, pid=DAEMON_PID)
    write_assignment_with_rounds(
        state=state,
        issue=10,
        records=[
            compose_ended_round(minute=1),
            compose_ended_round(minute=2, number=2),
        ],
        round_inputs={2: MERGED_INPUT},
    )
    write_assignment_with_rounds(
        state=state,
        issue=20,
        records=[
            compose_ended_round(minute=1),
            compose_ended_round(minute=20, number=2),
        ],
        round_inputs={2: MERGED_INPUT},
    )
    write_assignment_with_rounds(
        state=state, issue=30, records=[compose_ended_round(minute=1)]
    )
    cancel_pull_request_work(
        work=read_agent_work_at_issue(state=state, issue=30)[0],
        at=PINNED + timedelta(minutes=10),
    )

    page = render_home(state=state)

    assert (
        "Assign an issue to yourself and label it with "
        "dream:smith to create an assignment." in page
    )
    assert "<summary>3 ended assignments</summary>" in page
    assert page.index('id="GH20-') < page.index('id="GH30-') < page.index('id="GH10-')


# Ended work of each kind that a fabrication writes, with the words its status
# shows.
ENDED_WORK = [
    (fabricate_everything, "GH12-20260819-184158-assignment", "completed"),
    (fabricate_everything, "GH70-20260819-184158-assignment", "cancelled"),
    (fabricate_campaign_report, "GH61-20260819-184158-campaign", "completed"),
]


@pytest.mark.parametrize(("fabricate", "identifier", "words"), ENDED_WORK)
def test_an_ended_work_card_shows_how_it_ended_once_as_its_status(
    tmp_path, fabricate, identifier, words
):
    state = StateDirectory(root=tmp_path)
    fabricate(state=state)

    page = render_home(state=state)
    ended = page[page.index('<details class="ended-work">') :]
    card = extract_article(page=ended, identifier=identifier)

    assert f'<span class="chip status-ended">{words}</span>' in card
    assert 'class="card-detail"' not in card


@pytest.mark.parametrize(("fabricate", "identifier", "words"), ENDED_WORK)
def test_an_ended_work_page_shows_how_it_ended_once_as_its_status(
    tmp_path, fabricate, identifier, words
):
    state = StateDirectory(root=tmp_path)
    fabricate(state=state)

    card = extract_page_card(page=render_assignment(state=state, identifier=identifier))

    assert f'<span class="chip status-ended">{words}</span>' in card
    assert 'class="card-detail"' not in card


def test_an_ended_assignment_tail_hides_the_detail(tmp_path):
    state = StateDirectory(root=tmp_path)
    fabricate_everything(state=state)
    identifier = "GH70-20260819-184158-assignment"
    application = _create_app(state=state, clock=lambda: LOOKED_AT)
    page = application.test_client().get(f"/work/{identifier}")

    tail = _read_tail(
        state=state, identifier=identifier, position=_read_position(response=page)
    )

    card = extract_page_card(page=tail.text)

    assert 'class="agent-work-page-card" hx-swap-oob="morph">' in card
    assert '<span class="chip status-ended">cancelled</span>' in card
    assert 'class="card-detail"' not in card


def test_a_cancelled_assignment_card_shows_working_while_its_round_stops(tmp_path):
    state = StateDirectory(root=tmp_path)
    fabricate_everything(state=state)
    identifier = "GH13-20260819-184158-assignment"
    assignment = find_agent_work(state=state, identifier=identifier)
    assert assignment is not None
    cancel_pull_request_work(work=assignment, at=LOOKED_AT)

    page = render_home(state=state)
    card = extract_article(page=page, identifier=identifier)

    assert 'class="agent-work-card"' in card
    assert '<span class="chip status-working">working</span>' in card
    assert '<p class="card-detail">round 2, 1 post, running' in card
    assert page.index(card) < page.index('<details class="ended-work">')


def test_an_ended_assignment_card_within_a_campaign_shows_why_it_ended(tmp_path):
    state = StateDirectory(root=tmp_path)
    fabricate_everything(state=state, other_rows=fabricate_campaigns(state=state))

    page = render_home(state=state)
    card = extract_article(
        page=page,
        identifier="GH60-20260819-184158-campaign-GH63-20260819-184158-assignment",
    )

    assert '<span class="chip status-ended">completed</span>' in card
    assert 'class="card-detail"' not in card


def test_assignment_page_shares_the_home_page_top_bar(tmp_path):
    state = StateDirectory(root=tmp_path)
    fabricate_everything(state=state)

    home = render_home(state=state)
    assignment = render_assignment(
        state=state,
        identifier="GH13-20260819-184158-assignment",
    )
    header_pattern = r'<header class="site-header">.*?</header>'
    home_headers = re.findall(header_pattern, home, re.DOTALL)
    assignment_headers = re.findall(header_pattern, assignment, re.DOTALL)

    assert len(home_headers) == 1
    assert assignment_headers == home_headers


def test_the_daemon_version_links_to_the_documentation(tmp_path):
    state = StateDirectory(root=tmp_path)
    fabricate_everything(state=state)

    page = render_home(state=state)

    assert (
        '<a class="docs-link" href="https://alimanfoo.github.io/dreamcatcher/" '
        'target="_blank" rel="noopener noreferrer">dreamcatcher '
        "v3.0.0.beta1</a>" in page
    )
    assert ">Docs</a>" not in page


def _read_daemon_status(*, page: str) -> str:
    match = re.search(r'<div class="daemon-[a-z-]+">(.*?)</div>', page)
    assert match is not None
    return match[1]


def test_a_running_daemon_shows_its_process_id_without_saying_it_runs(tmp_path):
    state = StateDirectory(root=tmp_path)
    fabricate_everything(state=state)

    status = _read_daemon_status(page=render_home(state=state))

    assert status.endswith(f"</a> · pid {DAEMON_PID}")
    assert "running" not in status


def test_a_stopped_daemon_says_it_is_not_running(tmp_path):
    state = StateDirectory(root=tmp_path)
    fabricate_a_dead_daemon(state=state)

    status = _read_daemon_status(page=render_home(state=state))

    assert status == "daemon not running"


def test_a_running_daemon_with_no_daemon_run_record_says_it_runs(tmp_path):
    state = StateDirectory(root=tmp_path)
    state.bootstrap()
    hold_daemon_lock_for_test(path=state.lock)

    status = _read_daemon_status(page=render_home(state=state))

    assert status == "daemon running"


def test_a_stopped_daemon_does_not_link_its_status_to_the_documentation(tmp_path):
    state = StateDirectory(root=tmp_path)
    fabricate_a_dead_daemon(state=state)

    page = render_home(state=state)

    assert 'class="docs-link"' not in page


def test_every_complete_page_uses_the_dreamcatcher_mark_as_its_favicon(tmp_path):
    state = StateDirectory(root=tmp_path)
    fabricate_everything(state=state)
    app = _create_app(state=state)

    pages = (
        render_home(state=state),
        render_assignment(state=state, identifier="GH13-20260819-184158-assignment"),
        app.test_client().get("/work/unknown").text,
    )

    favicon = (
        '<link rel="icon" type="image/png" href="/static/dreamcatcher-mark-ink.png">'
    )
    assert all(favicon in page for page in pages)


def test_a_theme_choice_is_validated_and_remembered(tmp_path):
    app = _create_app(state=StateDirectory(root=tmp_path))
    client = app.test_client()

    selected = client.get("/?theme=matrix")
    remembered = client.get("/")

    assert 'href="/static/nature.css"' not in selected.text
    assert 'src="/static/nature.js"' not in selected.text
    assert 'href="/static/dreamcatcher-mark-phosphor.png"' in selected.text
    assert 'data-web-theme="matrix"' in selected.text
    assert "theme=matrix;" in selected.headers["Set-Cookie"]
    assert 'href="/static/nature.css"' not in remembered.text
    assert 'src="/static/nature.js"' not in remembered.text
    assert 'href="/static/dreamcatcher-mark-phosphor.png"' in remembered.text
    assert 'data-web-theme="matrix"' in remembered.text


def test_two_repositories_remember_different_theme_choices(tmp_path):
    first_state = StateDirectory(root=tmp_path / "first")
    second_state = StateDirectory(root=tmp_path / "second")
    for state in (first_state, second_state):
        state.bootstrap()
    first_app = _create_app(state=first_state)
    second_app = _create_app(state=second_state)
    write_text(text="foo/bar-baz\n", path=first_state.repository)
    write_text(text="foo-bar/baz\n", path=second_state.repository)
    first_choice = first_app.test_client(use_cookies=False).get("/?theme=dusk")
    second_choice = second_app.test_client(use_cookies=False).get("/?theme=matrix")
    browser_cookies = "; ".join(
        (
            first_choice.headers["Set-Cookie"].partition(";")[0],
            second_choice.headers["Set-Cookie"].partition(";")[0],
        )
    )

    first_remembered = first_app.test_client(use_cookies=False).get(
        "/", headers={"Cookie": browser_cookies}
    )
    second_remembered = second_app.test_client(use_cookies=False).get(
        "/", headers={"Cookie": browser_cookies}
    )

    dusk_page = first_remembered.text
    assert 'data-web-theme="dusk"' in dusk_page
    assert (
        '<a class="theme-choice" href="?theme=dusk" aria-current="page">Dusk</a>'
        in dusk_page
    )
    assert 'href="/static/nature.css"' in dusk_page
    assert 'src="/static/nature.js"' in dusk_page
    assert dusk_page.count('"/static/dreamcatcher-mark-ink.png"') == 2
    assert 'data-web-theme="matrix"' in second_remembered.text


def test_an_unknown_theme_uses_nature_without_being_remembered(tmp_path):
    app = _create_app(state=StateDirectory(root=tmp_path))
    client = app.test_client()

    response = client.get("/?theme=unknown")
    stylesheet = client.get("/static/nature.css").get_data(as_text=True)

    assert 'href="/static/nature.css"' in response.text
    assert 'src="/static/nature.js"' in response.text
    assert 'href="/static/dreamcatcher-mark-ink.png"' in response.text
    assert 'data-web-theme="nature"' in response.text
    assert "Set-Cookie" not in response.headers
    assert "circle at var(--sun-x) 6%" in stylesheet
    assert "opacity: var(--sun-opacity);" in stylesheet
    assert ".status-unknown," in stylesheet


def test_matrix_rains_one_column_for_each_working_agent(tmp_path):
    state = StateDirectory(root=tmp_path)
    fabricate_everything(state=state)
    client = _create_app(
        state=state, clock=lambda: LOOKED_AT, zone=DISPLAY_TIME_ZONE
    ).test_client()

    page = client.get("/?theme=matrix").text

    working = re.search(r"<dd>(\d+) of \d+ working</dd>", page)
    assert working is not None
    assert int(working[1]) > 0
    assert page.count('class="rain-column"') == int(working[1])
    assert '<div class="working-motifs" aria-hidden="true" translate="no">' in page


def test_working_motifs_beyond_the_places_share_them_out_of_phase(tmp_path):
    template = _create_app(state=StateDirectory(root=tmp_path)).jinja_env.from_string(
        '{% import "partials/motifs.html" as motifs %}'
        '{{ motifs.working_motifs(theme="matrix", count=4) }}'
    )

    page = template.render()

    assert re.findall(r'style="([^"]+)"', page) == [
        "left: calc(var(--side-margin-unit) * 70); "
        "animation-duration: 9s; animation-delay: 0.0s",
        "right: calc(var(--side-margin-unit) * 90); "
        "animation-duration: 11s; animation-delay: -4.0s",
        "left: calc(var(--side-margin-unit) * 120); "
        "animation-duration: 13s; animation-delay: -7.0s",
        "left: calc(var(--side-margin-unit) * 70); "
        "animation-duration: 9s; animation-delay: -4.5s",
    ]


def test_every_rain_column_falls_in_its_own_glyphs(tmp_path):
    template = _create_app(state=StateDirectory(root=tmp_path)).jinja_env.from_string(
        '{% import "partials/motifs.html" as motifs %}'
        '{{ motifs.working_motifs(theme="matrix", count=6) }}'
    )

    columns = re.findall(r'class="rain-column"[^>]*>([^<]+)<', template.render())

    assert len(set(columns)) == 6


@pytest.mark.parametrize(
    ("fabricate", "empty_tabs"), [(fabricate_nothing, 3), (fabricate_everything, 2)]
)
def test_only_a_tab_with_nothing_active_holds_a_calm_field(
    fabricate, empty_tabs, tmp_path
):
    state = StateDirectory(root=tmp_path)
    fabricate(state=state)
    client = _create_app(
        state=state, clock=lambda: LOOKED_AT, zone=DISPLAY_TIME_ZONE
    ).test_client()

    page = client.get("/?theme=matrix").text

    assert page.count('<p class="empty">') == empty_tabs
    assert page.count('class="calm-field"') == empty_tabs
    assert page.count('<div class="calm-field" aria-hidden="true" translate="no">') == (
        empty_tabs
    )


def test_github_links_open_in_a_new_tab(tmp_path):
    state = StateDirectory(root=tmp_path)
    fabricate_everything(state=state)

    pages = render_home(state=state) + render_assignment(
        state=state, identifier="GH13-20260819-184158-assignment"
    )
    links = re.findall(r'<a [^>]*href="https://github\.com/[^>]+>', pages)

    assert links
    assert all('target="_blank" rel="noopener noreferrer"' in link for link in links)


def test_links_to_dreamcatcher_pages_stay_in_the_same_tab(tmp_path):
    state = StateDirectory(root=tmp_path)
    fabricate_everything(state=state)

    pages = render_home(state=state) + render_assignment(
        state=state, identifier="GH13-20260819-184158-assignment"
    )
    links = re.findall(r'<a [^>]*href="[/?#][^>]*>', pages)

    assert any('href="/work/' in link for link in links)
    assert not any("target=" in link for link in links)


def test_the_issues_and_pulls_links_sit_apart_from_the_repository_link(tmp_path):
    state = StateDirectory(root=tmp_path)
    fabricate_everything(state=state)

    page = render_home(state=state)

    assert (
        '<span class="repository-links"><a class="repository-link" '
        'href="https://github.com/alimanfoo/dreamcatcher" '
        'target="_blank" rel="noopener noreferrer">alimanfoo/dreamcatcher</a>'
        '<span class="repository-lists"><a class="repository-link" '
        'href="https://github.com/alimanfoo/dreamcatcher/issues" '
        'target="_blank" rel="noopener noreferrer">issues</a>'
        '<span aria-hidden="true">·</span>'
        '<a class="repository-link" '
        'href="https://github.com/alimanfoo/dreamcatcher/pulls" '
        'target="_blank" rel="noopener noreferrer">pulls</a></span></span>'
    ) in page


def test_an_unknown_assignment_renders_a_404_page(tmp_path):
    state = StateDirectory(root=tmp_path)
    state.bootstrap()
    application = _create_app(
        state=state, clock=lambda: LOOKED_AT, zone=DISPLAY_TIME_ZONE
    )

    response = application.test_client().get("/work/GH99-20260819-184158-assignment")

    assert response.status_code == 404
    assert (
        "No agent work here has identifier GH99-20260819-184158-assignment."
        in response.get_data(as_text=True)
    )


def test_an_unknown_assignment_tail_renders_a_404_page(tmp_path):
    state = StateDirectory(root=tmp_path)
    state.bootstrap()

    response = _read_tail(
        state=state,
        identifier="GH99-20260819-184158-assignment",
        position="0:0",
    )

    assert response.status_code == 404
    assert (
        "No agent work here has identifier GH99-20260819-184158-assignment."
        in response.text
    )


@pytest.mark.parametrize(
    "position",
    [
        "",
        "garbage",
        "0:1",
        "01:0",
        "-1:0",
        "99:0",
        "1:2:3",
        pytest.param("\u0661:\u0660", id="non-ASCII digits"),
        pytest.param(f"1:{'9' * 5000}", id="oversized integer"),
    ],
)
def test_an_invalid_tail_position_renders_a_400_page(tmp_path, position):
    state = StateDirectory(root=tmp_path)
    state.bootstrap()
    write_assignment_with_rounds(state=state, issue=60, records=[])

    response = _read_tail(
        state=state,
        identifier="GH60-20260819-184158-assignment",
        position=position,
    )

    assert response.status_code == 400
    assert "The feed position is invalid." in response.text


@pytest.mark.parametrize("position", [1, 99])
def test_a_tail_position_must_follow_a_complete_line(tmp_path, position):
    state = StateDirectory(root=tmp_path)
    state.bootstrap()
    directory = write_assignment_with_rounds(
        state=state, issue=60, records=[compose_running_round(minute=1)]
    )
    write_feed(
        directory=directory,
        number=1,
        lines=[FeedLine(at=LOOKED_AT, text="one line")],
    )

    response = _read_tail(
        state=state,
        identifier="GH60-20260819-184158-assignment",
        position=f"1:{position}",
    )

    assert response.status_code == 400
    assert "The feed position is invalid." in response.text


def test_a_tail_before_any_round_opens_the_first_round_when_it_arrives(tmp_path):
    state = StateDirectory(root=tmp_path)
    state.bootstrap()
    directory = write_assignment_with_rounds(state=state, issue=60, records=[])
    identifier = "GH60-20260819-184158-assignment"

    waiting = _read_tail(state=state, identifier=identifier, position="0:0")

    assert waiting.status_code == 200
    assert 'value="0:0"' in waiting.text
    assert "round 1:" not in waiting.text

    write_round(directory=directory, number=1, record=compose_running_round(minute=1))
    write_feed(
        directory=directory,
        number=1,
        lines=[FeedLine(at=LOOKED_AT, text="the first line")],
    )
    started = _read_tail(state=state, identifier=identifier, position="0:0")

    assert started.status_code == 200
    assert started.text.count("round 1: start") == 1
    assert "the first line" in started.text
    assert 'id="empty-feed" hx-swap-oob="delete"' in started.text
    assert _read_position(response=started).startswith("1:")


def test_a_tail_returns_only_complete_lines_after_its_position(tmp_path):
    state = StateDirectory(root=tmp_path)
    state.bootstrap()
    directory = write_assignment_with_rounds(
        state=state, issue=60, records=[compose_running_round(minute=1)]
    )
    identifier = "GH60-20260819-184158-assignment"
    first = FeedLine(at=LOOKED_AT, text="the first line")
    second = FeedLine(at=LOOKED_AT, text="the second line")
    write_feed(directory=directory, number=1, lines=[first])

    first_read = _read_tail(state=state, identifier=identifier, position="1:0")
    position = _read_position(response=first_read)
    feed_path = _find_feed_path(state=state, identifier=identifier, number=1)
    append_text(text=second.render().removesuffix("\n"), path=feed_path)
    incomplete_read = _read_tail(
        state=state,
        identifier=identifier,
        position=position,
    )

    assert "the first line" in first_read.text
    assert "the second line" not in first_read.text
    assert 'id="empty-feed"' not in first_read.text
    assert "the second line" not in incomplete_read.text
    assert _read_position(response=incomplete_read) == position

    append_text(text="\n", path=feed_path)
    complete_read = _read_tail(
        state=state,
        identifier=identifier,
        position=position,
    )

    assert "the first line" not in complete_read.text
    assert "the second line" in complete_read.text
    assert '<div hx-swap-oob="beforeend:#feed-round-1">' in complete_read.text
    assert _read_position(response=complete_read) != position


def test_an_ended_round_moves_to_the_next_round_after_an_empty_read(tmp_path):
    state = StateDirectory(root=tmp_path)
    state.bootstrap()
    directory = write_assignment_with_rounds(
        state=state,
        issue=60,
        records=[
            compose_ended_round(minute=1),
            compose_running_round(minute=10, number=2),
        ],
    )
    identifier = "GH60-20260819-184158-assignment"
    write_feed(
        directory=directory,
        number=1,
        lines=[FeedLine(at=LOOKED_AT, text="already read")],
    )
    write_feed(
        directory=directory,
        number=2,
        lines=[FeedLine(at=LOOKED_AT, text="new round output")],
    )
    first_feed = _find_feed_path(state=state, identifier=identifier, number=1)

    response = _read_tail(
        state=state,
        identifier=identifier,
        position=f"1:{first_feed.stat().st_size}",
    )

    assert response.status_code == 200
    assert "already read" not in response.text
    assert response.text.count("round 2: start") == 1
    assert "new round output" in response.text
    assert _read_position(response=response).startswith("2:")


def test_a_terminal_tail_returns_late_output_before_it_stops(tmp_path):
    state = StateDirectory(root=tmp_path)
    fabricate_everything(state=state)
    identifier = "GH12-20260819-184158-assignment"
    feed_path = _find_feed_path(state=state, identifier=identifier, number=2)
    append_text(
        text=FeedLine(at=LOOKED_AT, text="late output").render(),
        path=feed_path,
    )

    output = _read_tail(state=state, identifier=identifier, position="2:0")
    stopped = _read_tail(
        state=state,
        identifier=identifier,
        position=_read_position(response=output),
    )

    assert output.status_code == 200
    assert "late output" in output.text
    assert stopped.status_code == 286


def test_a_faulted_tail_keeps_polling_when_it_reads_nothing_new(tmp_path):
    state = StateDirectory(root=tmp_path)
    fabricate_everything(state=state)
    feed = _find_feed_path(
        state=state, identifier="GH9-20260819-184158-assignment", number=2
    )

    response = _read_tail(
        state=state,
        identifier="GH9-20260819-184158-assignment",
        position=f"2:{feed.stat().st_size}",
    )

    assert response.status_code == 200


def test_a_tail_fragment_matches_its_golden(tmp_path, pytestconfig):
    state = StateDirectory(root=tmp_path)
    fabricate_a_silent_round(state=state)
    identifier = "GH13-20260819-184158-assignment"
    first_feed = _find_feed_path(state=state, identifier=identifier, number=1)
    response = _read_tail(
        state=state,
        identifier=identifier,
        position=f"1:{first_feed.stat().st_size}",
    )

    assert response.status_code == 200
    assert_matches_view_golden(
        rendered=response.text,
        path=FIXTURES / "web" / "tail.html",
        config=pytestconfig,
    )
    assert 'id="agent-work-card"' in response.text


def test_a_quiet_tail_has_no_appendable_text_nodes(tmp_path):
    state = StateDirectory(root=tmp_path)
    state.bootstrap()
    write_assignment_with_rounds(
        state=state, issue=60, records=[compose_running_round(minute=1)]
    )

    response = _read_tail(
        state=state,
        identifier="GH60-20260819-184158-assignment",
        position="1:0",
    )

    assert response.text.startswith(
        '<input type="hidden" id="position" name="position" value="1:0" '
        'hx-swap-oob="true"><div id="agent-work-card"'
    )
    assert "</div><aside" in response.text
    assert '</aside><div id="agent-work-foot"' in response.text
    assert response.text.endswith("</div>")


def test_an_assignment_page_links_its_title_and_pull_request(tmp_path):
    state = StateDirectory(root=tmp_path)
    fabricate_titles_and_pull_request_states(state=state)

    page = render_assignment(state=state, identifier="GH10-20260819-184158-assignment")

    assert (
        f'href="https://github.com/{REPOSITORY}/issues/10" target="_blank" '
        'rel="noopener noreferrer">#10</a> '
        '<span class="title">Draft assignment</span></h1>' in page
    )
    assert (
        f'href="https://github.com/{REPOSITORY}/pull/52" target="_blank" '
        'rel="noopener noreferrer">PR #52 draft</a>' in page
    )


def test_assignment_rounds_link_to_the_feed_in_ascending_order(tmp_path):
    state = StateDirectory(root=tmp_path)
    fabricate_everything(state=state)

    page = render_assignment(state=state, identifier="GH13-20260819-184158-assignment")
    round_links = re.findall(
        r'class="round-link" href="#feed-round-(\d+)"[^>]*>\s*'
        r'<span class="round-number"[^>]*>(\d+)</span>',
        page,
    )

    assert round_links == [("1", "01"), ("2", "02")]
    assert 'class="agent-work-workspace"' in page
    assert 'class="feed-records"' in page
    assert 'src="/static/agent-work.js"' in page


def test_hand_resume_command_is_collapsed(tmp_path):
    state = StateDirectory(root=tmp_path)
    fabricate_everything(state=state)

    page = render_assignment(state=state, identifier="GH9-20260819-184158-assignment")
    application = _create_app(
        state=state, clock=lambda: LOOKED_AT, zone=DISPLAY_TIME_ZONE
    )
    stylesheet = (
        application.test_client().get("/static/matrix.css").get_data(as_text=True)
    )

    assert '<details class="hand-resume">' in page
    assert "<summary>resume by hand</summary>" in page
    assert "escape hatch" not in page
    assert 'class="panel resume-command"' not in page
    assert "font-size: 0.9em;" in stylesheet


def test_assignment_page_offers_a_control_that_jumps_to_the_feed_tail(tmp_path):
    state = StateDirectory(root=tmp_path)
    fabricate_everything(state=state)

    page = render_assignment(state=state, identifier="GH13-20260819-184158-assignment")
    application = _create_app(
        state=state, clock=lambda: LOOKED_AT, zone=DISPLAY_TIME_ZONE
    )
    response = application.test_client().get("/static/agent-work.js")
    script = response.get_data(as_text=True)

    assert (
        '<button class="feed-tail" type="button" aria-controls="records">'
        "TAIL ↓</button>" in page
    )
    assert response.status_code == 200
    assert "function scrollFeedToEnd() {" in script
    assert 'feedTail?.toggleAttribute("hidden", shouldFollowFeed)' in script
    assert 'top: feed.scrollHeight, behavior: "instant"' in script


def test_assignment_feed_fits_in_the_initial_viewport(tmp_path):
    state = StateDirectory(root=tmp_path)
    state.bootstrap()
    application = _create_app(
        state=state, clock=lambda: LOOKED_AT, zone=DISPLAY_TIME_ZONE
    )

    response = application.test_client().get("/static/matrix.css")
    stylesheet = response.get_data(as_text=True)

    assert response.status_code == 200
    assert re.search(
        r"\.feed-records \{[^}]*height: clamp\(240px, 50vh, 520px\);",
        stylesheet,
        re.DOTALL,
    )


def test_round_headings_are_separated_from_the_feed_content(tmp_path):
    state = StateDirectory(root=tmp_path)
    state.bootstrap()
    application = _create_app(
        state=state, clock=lambda: LOOKED_AT, zone=DISPLAY_TIME_ZONE
    )

    response = application.test_client().get("/static/matrix.css")
    stylesheet = response.get_data(as_text=True)

    assert response.status_code == 200
    assert re.search(
        r"\.feed-records \{[^}]*align-content: start;",
        stylesheet,
        re.DOTALL,
    )
    assert re.search(
        r"\.round-boundary \{[^}]*top: calc\(var\(--space-7\) \* -1\);"
        r"[^}]*border-bottom: var\(--line\) solid var\(--rule\);",
        stylesheet,
        re.DOTALL,
    )


def test_assignment_reporting_remains_without_a_repository_record(tmp_path):
    state = StateDirectory(root=tmp_path)
    fabricate_titles_and_pull_request_states(state=state)
    state.repository.unlink()

    page = render_assignment(state=state, identifier="GH10-20260819-184158-assignment")

    assert '<strong class="issue-number">#10</strong>' in page
    assert '<span class="pr-chip">PR #52 draft</span>' in page


def test_an_assignment_page_marks_a_pull_request_that_is_ready_for_review(tmp_path):
    state = StateDirectory(root=tmp_path)
    fabricate_titles_and_pull_request_states(state=state)

    page = render_assignment(state=state, identifier="GH11-20260819-184158-assignment")

    assert (
        f'<a class="pr-chip pr-chip-ready" href="https://github.com/{REPOSITORY}/pull/52"'
        in page
    )


def test_an_assignment_page_reports_a_repository_record_that_will_not_read(tmp_path):
    state = StateDirectory(root=tmp_path)
    fabricate_everything(state=state)
    state.repository.unlink()
    state.repository.mkdir()
    application = _create_app(
        state=state, clock=lambda: LOOKED_AT, zone=DISPLAY_TIME_ZONE
    )

    response = application.test_client().get("/work/GH13-20260819-184158-assignment")

    assert response.status_code == 500
    assert "cannot read" in response.get_data(as_text=True)


def test_the_assignment_page_preserves_and_escapes_an_unparseable_feed_line(tmp_path):
    state = StateDirectory(root=tmp_path)
    fabricate_everything(state=state)
    feed = state.work / "GH13-20260819-184158-assignment" / "rounds" / "2" / "feed.txt"
    append_text(text="<script>alert('no')</script>\n", path=feed)

    page = render_assignment(state=state, identifier="GH13-20260819-184158-assignment")

    assert "&lt;script&gt;alert(&#39;no&#39;)&lt;/script&gt;" in page
    assert "<script>alert('no')</script>" not in page


def test_the_same_state_renders_as_the_same_home_page(tmp_path):
    state = StateDirectory(root=tmp_path)
    fabricate_everything(state=state)

    first_page = render_home(state=state)
    second_page = render_home(state=state)

    assert second_page == first_page


def test_every_home_page_id_is_unique(tmp_path):
    state = StateDirectory(root=tmp_path)
    fabricate_everything(state=state)

    identifiers = re.findall(r' id="([^"]+)"', render_home(state=state))

    assert identifiers
    assert len(identifiers) == len(set(identifiers))


def test_the_home_page_autoescapes_feed_output(tmp_path):
    state = StateDirectory(root=tmp_path)
    fabricate_everything(state=state)
    feed = state.work / "GH13-20260819-184158-assignment" / "rounds" / "2" / "feed.txt"
    line = FeedLine(at=LOOKED_AT, text="<script>alert('no')</script>")
    append_text(text=line.render(), path=feed)

    page = render_home(state=state)

    assert "&lt;script&gt;alert(&#39;no&#39;)&lt;/script&gt;" in page
    assert "<script>alert('no')</script>" not in page


def test_the_home_page_displays_a_worktree_marker_literally(tmp_path):
    state = StateDirectory(root=tmp_path)
    fabricate_everything(state=state)
    feed = state.work / "GH13-20260819-184158-assignment" / "rounds" / "2" / "feed.txt"
    line = FeedLine(at=LOOKED_AT, text="[Bash] cd <worktree>/src")
    append_text(text=line.render(), path=feed)

    page = render_home(state=state)

    assert "cd &lt;worktree&gt;/src" in page


def test_issue_and_pull_request_numbers_link_to_github_with_hash_notation(tmp_path):
    state = StateDirectory(root=tmp_path)
    fabricate_everything(state=state)

    page = render_home(state=state)

    issue_url = f"https://github.com/{REPOSITORY}/issues/50"
    pull_request_url = f"https://github.com/{REPOSITORY}/pull/61"
    github_attributes = 'target="_blank" rel="noopener noreferrer"'
    assert f'href="{issue_url}" {github_attributes}>#50</a>' in page
    issue_link = (
        f'<a class="issue-number" href="{issue_url}" {github_attributes}>#50</a>'
    )
    assert f'<span class="issue-state">open, blocked by {issue_link}</span>' in page
    assert (
        f'<span class="issue-state">open, blocked by {issue_link}, '
        '<a class="issue-number" '
        'href="https://github.com/alimanfoo/dream/issues/1016" '
        f"{github_attributes}>alimanfoo/dream#1016</a>, linked to PR "
        f'<a class="issue-number" href="{pull_request_url}" '
        f"{github_attributes}>#61</a></span>" in page
    )
    assert '<span class="issue-state">open, multiple assignment labels</span>' in page
    assert (
        '<p class="card-detail">remove all but one: dream:less, dream:smith</p>' in page
    )


def test_a_consumed_request_card_explains_how_to_ask_for_another_attempt(tmp_path):
    state = StateDirectory(root=tmp_path)
    write_running_daemon(state=state)
    write_tick(
        state=state,
        tick=SchedulerRecord(
            at=LOOKED_AT,
            finished=LOOKED_AT,
            rows=[compose_request_row(issue=20, finding=RequestConsumedFinding())],
        ),
    )

    page = render_home(state=state)

    assert "open, label&#39;s request already used" in page
    assert (
        '<p class="card-detail">remove and re-add the label for another attempt</p>'
        in page
    )


def test_a_campaign_sub_issue_waiting_for_the_campaign_links_to_its_parent(tmp_path):
    state = StateDirectory(root=tmp_path)
    write_running_daemon(state=state)
    write_tick(
        state=state,
        tick=SchedulerRecord(
            at=LOOKED_AT,
            finished=LOOKED_AT,
            rows=[
                compose_request_row(
                    issue=20,
                    finding=CampaignPullRequestUnavailableFinding(
                        parent=IssueReference(number=30)
                    ),
                )
            ],
        ),
    )

    page = render_home(state=state)

    assert "open, no campaign pull request available for" in page
    assert f'href="https://github.com/{REPOSITORY}/issues/30"' in page


def test_a_pull_request_links_to_github_before_its_state_is_observed(tmp_path):
    state = StateDirectory(root=tmp_path)
    fabricate_everything(state=state)

    page = render_home(state=state)

    pull_request_url = f"https://github.com/{REPOSITORY}/pull/52"
    assert (
        f'href="{pull_request_url}" target="_blank" '
        'rel="noopener noreferrer">PR #52</a>' in page
    )


def test_dashboard_groups_assignment_requests_with_assignments(tmp_path):
    state = StateDirectory(root=tmp_path)
    fabricate_everything(state=state)

    page = render_home(state=state)

    assert page.index('id="assignment-panel"') < page.index(
        'id="request-50-dream%3Asmith"'
    )
    assert 'id="issue-tab"' not in page


def test_a_scheduler_failure_is_listed_apart_from_the_facts(tmp_path):
    state = StateDirectory(root=tmp_path)
    WEB_STATUS_REPORTS["at-cap"](state=state)

    page = render_home(state=state)

    facts = page[page.index('<dl class="facts">') : page.index("</dl>")]
    failures = page[page.index('<section class="scheduler-failures"') :]
    assert "<dt>agent capacity</dt>" in facts
    assert "scheduler failures" not in facts
    assert failures.count("<li>") == 1
    assert "<li>could not list issues: " in failures


def test_next_update_is_left_out_when_no_daemon_is_running(tmp_path):
    state = StateDirectory(root=tmp_path)
    WEB_STATUS_REPORTS["nothing"](state=state)

    page = render_home(state=state)

    assert "<dt>next update</dt>" not in page


def test_a_running_update_pulses_and_a_countdown_does_not(tmp_path):
    state = StateDirectory(root=tmp_path)
    fabricate_everything(state=state)

    counting_down = render_home(state=state)
    write_tick(state=state, tick=SchedulerRecord(at=PINNED, finished=PINNED))
    updating = render_home(state=state)

    assert "in-progress" not in counting_down
    assert '<div class="fact in-progress">' in updating
    assert "<dd>updating</dd>" in updating


def test_an_active_cooldown_is_a_warning_fact(tmp_path):
    state = StateDirectory(root=tmp_path)
    fabricate_everything(state=state)
    write_tick(
        state=state,
        tick=SchedulerRecord(
            at=PINNED,
            finished=PINNED,
            cooldown=GlobalCooldown(
                started=LOOKED_AT, ends=LOOKED_AT + timedelta(minutes=15)
            ),
        ),
    )

    page = render_home(state=state)

    assert page.count('<div class="fact warning">') == 1
    assert "<dt>global cooldown</dt>" in page
    assert "<dd>ends in 15m</dd>" in page
    assert "scheduler-failures" not in page


def test_an_inactive_cooldown_is_not_shown(tmp_path):
    state = StateDirectory(root=tmp_path)
    fabricate_everything(state=state)

    page = render_home(state=state)

    assert "global cooldown" not in page


def test_pull_request_summary_remains_without_a_repository_record(tmp_path):
    state = StateDirectory(root=tmp_path)
    fabricate_titles_and_pull_request_states(state=state)
    state.repository.unlink()

    page = render_home(state=state)

    for pull_request_summary, chip_class in (
        ("draft", "pr-chip"),
        ("ready", "pr-chip pr-chip-ready"),
        ("merged", "pr-chip"),
        ("closed", "pr-chip"),
        ("ready, behind, checks running", "pr-chip pr-chip-ready"),
        ("ready, checks failing", "pr-chip pr-chip-ready"),
        ("ready, conflicts", "pr-chip pr-chip-ready"),
    ):
        assert (
            f'<span class="{chip_class}">PR #52 {pull_request_summary}</span>' in page
        )


def test_a_record_that_will_not_read_renders_an_error_page(tmp_path):
    state = StateDirectory(root=tmp_path)
    fabricate_everything(state=state)
    record = state.work / "GH13-20260819-184158-assignment" / "work.json"
    write_text(text="not json\n", path=record)
    application = _create_app(
        state=state, clock=lambda: LOOKED_AT, zone=DISPLAY_TIME_ZONE
    )

    response = application.test_client().get("/")

    assert response.status_code == 500
    assert "Invalid JSON" in response.get_data(as_text=True)


def test_the_home_page_rejects_a_non_loopback_host(tmp_path):
    state = StateDirectory(root=tmp_path)
    state.bootstrap()
    application = _create_app(
        state=state, clock=lambda: LOOKED_AT, zone=DISPLAY_TIME_ZONE
    )

    response = application.test_client().get("/", headers={"Host": "attacker.test"})

    assert response.status_code == 400


def test_one_repository_always_derives_the_same_starting_port(tmp_path):
    state = StateDirectory(root=tmp_path)
    state.bootstrap()
    write_text(text=f"{REPOSITORY}\n", path=state.repository)

    assert web_server_module._derive_starting_port(state=state) == 8262


def test_an_occupied_starting_port_makes_the_scan_move_on(tmp_path, monkeypatch):
    state = StateDirectory(root=tmp_path)
    state.bootstrap()
    write_text(text=f"{REPOSITORY}\n", path=state.repository)
    ports = []
    reverse_lookup = MagicMock()
    monkeypatch.setattr(socket, "getfqdn", reverse_lookup)

    def record_port(*, server):
        ports.append(server.server_port)

    serve_web(
        state=state,
        browser_opener=lambda address: None,
        server_runner=record_port,
    )
    with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as occupied:
        occupied.bind((WEB_HOST, ports[0]))
        occupied.listen()
        serve_web(
            state=state,
            browser_opener=lambda address: None,
            server_runner=record_port,
        )

    assert ports[1] == ports[0] + 1
    reverse_lookup.assert_not_called()


def test_a_pinned_port_that_is_taken_is_refused(tmp_path):
    state = StateDirectory(root=tmp_path)
    state.bootstrap()
    with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as occupied:
        occupied.bind((WEB_HOST, 0))
        occupied.listen()
        port = occupied.getsockname()[1]

        with pytest.raises(ReportableError, match=rf"--port {port} is already in use"):
            serve_web(
                state=state,
                port=port,
                browser_opener=lambda address: None,
                server_runner=lambda *, server: None,
            )


def test_the_base_port_starts_a_scan_with_no_repository_record(tmp_path):
    state = StateDirectory(root=tmp_path)
    state.bootstrap()

    assert web_server_module._derive_starting_port(state=state) == _WEB_BASE_PORT


def test_the_browser_receives_the_address_the_server_listens_on(
    tmp_path, capsys, monkeypatch
):
    state = StateDirectory(root=tmp_path)
    state.bootstrap()
    opened = []
    ports = []
    werkzeug_logger = logging.getLogger("werkzeug")
    monkeypatch.setattr(werkzeug_logger, "level", logging.NOTSET)

    def record_port(*, server):
        ports.append(server.server_port)

    def record_address(address, /):
        assert capsys.readouterr().out == ""
        opened.append(address)

    serve_web(
        state=state,
        port=0,
        browser_opener=record_address,
        server_runner=record_port,
    )

    address = f"http://{WEB_HOST}:{ports[0]}/"
    assert opened == [address]
    assert capsys.readouterr().out == f"{address}\n"
    assert werkzeug_logger.level == logging.ERROR


def test_the_background_web_server_opens_for_its_context(tmp_path, capsys):
    state = StateDirectory(root=tmp_path)
    state.bootstrap()
    opened = []

    with serve_web_in_background(state=state, browser_opener=opened.append):
        address = opened[0]
        assert capsys.readouterr().out == f"{address}\n"

    assert opened == [address]


def test_a_web_address_that_cannot_be_written_is_reportable(tmp_path, monkeypatch):
    state = StateDirectory(root=tmp_path)
    state.bootstrap()
    monkeypatch.setattr("builtins.print", MagicMock(side_effect=OSError("closed")))

    with pytest.raises(ReportableError, match="Could not write the web address"):
        serve_web(
            state=state,
            port=0,
            browser_opener=lambda address: None,
            server_runner=lambda *, server: None,
        )


def test_a_browser_that_cannot_open_is_reportable(tmp_path):
    state = StateDirectory(root=tmp_path)
    state.bootstrap()

    def refuse(address, /):
        raise OSError("no browser")

    with pytest.raises(ReportableError, match="Could not open the web interface"):
        serve_web(
            state=state,
            port=0,
            browser_opener=refuse,
            server_runner=lambda *, server: None,
        )


def test_the_background_server_starts_before_the_browser_opens(tmp_path, monkeypatch):
    state = StateDirectory(root=tmp_path)
    state.bootstrap()
    events = []

    @contextmanager
    def run_in_background(*, server):
        events.append("serving")
        try:
            yield
        finally:
            events.append("stopped")

    def open_browser(address, /):
        assert events == ["serving"]
        events.append("opened")

    monkeypatch.setattr(
        web_app_module,
        "run_web_server_in_background",
        run_in_background,
    )

    with serve_web_in_background(state=state, browser_opener=open_browser):
        assert events == ["serving", "opened"]

    assert events == ["serving", "opened", "stopped"]


def test_an_interruption_ends_the_server_without_an_error(tmp_path):
    state = StateDirectory(root=tmp_path)
    state.bootstrap()
    servers = []

    def interrupt(*, server):
        servers.append(server)
        raise KeyboardInterrupt

    serve_web(
        state=state,
        port=0,
        browser_opener=lambda address: None,
        server_runner=interrupt,
    )

    assert servers[0].socket.fileno() == -1


def test_an_interruption_while_opening_the_browser_ends_without_an_error(tmp_path):
    state = StateDirectory(root=tmp_path)
    state.bootstrap()

    def interrupt(address, /):
        raise KeyboardInterrupt

    serve_web(
        state=state,
        port=0,
        browser_opener=interrupt,
        server_runner=lambda *, server: None,
    )


def test_a_scan_with_no_free_port_says_so(tmp_path, monkeypatch):
    state = StateDirectory(root=tmp_path)
    state.bootstrap()
    monkeypatch.setattr(web_server_module, "WEB_MAX_PORT", _WEB_BASE_PORT)
    failure = web_server_module._WebServerBindError(
        error=OSError(errno.EADDRINUSE, "address already in use")
    )
    monkeypatch.setattr(
        web_server_module, "_ExclusiveWebServer", MagicMock(side_effect=failure)
    )

    with pytest.raises(ReportableError, match="no free port"):
        serve_web(
            state=state,
            browser_opener=lambda address: None,
            server_runner=lambda *, server: None,
        )


def test_a_bind_failure_other_than_contention_is_reported(tmp_path, monkeypatch):
    state = StateDirectory(root=tmp_path)
    state.bootstrap()
    failure = web_server_module._WebServerBindError(
        error=OSError(errno.EACCES, "permission denied")
    )
    monkeypatch.setattr(
        web_server_module, "_ExclusiveWebServer", MagicMock(side_effect=failure)
    )

    with pytest.raises(ReportableError, match="permission denied"):
        serve_web(
            state=state,
            port=0,
            browser_opener=lambda address: None,
            server_runner=lambda *, server: None,
        )


def test_the_web_server_refuses_address_reuse():
    assert web_server_module._ExclusiveWebServer.allow_reuse_address is False
    assert web_server_module._ExclusiveWebServer.daemon_threads is True
    assert web_server_module._ExclusiveWebServer.multithread is True


def test_the_default_server_runner_serves_forever():
    server = MagicMock()

    web_server_module.run_web_server(server=server)

    server.serve_forever.assert_called_once_with()


def test_a_background_server_runs_until_its_context_ends():
    server_started = Event()
    server_stopped = Event()
    server_finished = Event()
    server = MagicMock()

    def serve_forever():
        server_started.set()
        server_stopped.wait(timeout=1)
        server_finished.set()

    server.serve_forever.side_effect = serve_forever
    server.shutdown.side_effect = server_stopped.set

    with run_web_server_in_background(server=server):
        assert server_started.wait(timeout=1)

    assert server_stopped.is_set()
    assert server_finished.is_set()
    server.shutdown.assert_called_once_with()
    server.server_close.assert_called_once_with()


def test_a_background_server_stops_when_its_action_fails():
    server_started = Event()
    server_stopped = Event()
    server_finished = Event()
    server = MagicMock()

    def serve_forever():
        server_started.set()
        server_stopped.wait(timeout=1)
        server_finished.set()

    def fail():
        assert server_started.wait(timeout=1)
        raise ReportableError("the daemon failed")

    server.serve_forever.side_effect = serve_forever
    server.shutdown.side_effect = server_stopped.set

    with (
        pytest.raises(ReportableError, match="the daemon failed"),
        run_web_server_in_background(server=server),
    ):
        fail()

    assert server_stopped.is_set()
    assert server_finished.is_set()
    server.shutdown.assert_called_once_with()
    server.server_close.assert_called_once_with()


def test_a_background_server_failure_reaches_its_caller(monkeypatch):
    notified = Event()
    server = MagicMock()
    server.serve_forever.side_effect = OSError("socket failed")
    monkeypatch.setattr(web_server_module, "interrupt_main", notified.set)

    with (
        pytest.raises(ReportableError, match="web server failed"),
        run_web_server_in_background(server=server),
    ):
        assert notified.wait(timeout=1)

    server.server_close.assert_called_once_with()


def test_a_background_server_that_returns_is_a_failure(monkeypatch):
    notified = Event()
    server = MagicMock()
    monkeypatch.setattr(web_server_module, "interrupt_main", notified.set)

    with (
        pytest.raises(ReportableError, match="stopped unexpectedly"),
        run_web_server_in_background(server=server),
    ):
        assert notified.wait(timeout=1)

    server.server_close.assert_called_once_with()


def test_a_background_server_that_already_ended_stops_at_once(monkeypatch, tmp_path):
    notified = Event()
    server = create_web_server(
        state=StateDirectory(root=tmp_path),
        port=0,
        application=lambda environ, start: [],
    )
    monkeypatch.setattr(web_server_module, "interrupt_main", notified.set)

    def end_serving():
        server.shutdown()
        assert notified.wait(timeout=1)

    with (
        pytest.raises(ReportableError, match="stopped unexpectedly"),
        run_web_server_in_background(server=server),
    ):
        end_serving()


def test_a_background_thread_that_cannot_start_still_closes_the_server(monkeypatch):
    thread = MagicMock()
    thread.start.side_effect = RuntimeError("cannot start")
    thread.ident = None
    server = MagicMock()
    monkeypatch.setattr(
        web_server_module,
        "Thread",
        lambda *, target: thread,
    )

    with (
        pytest.raises(RuntimeError, match="cannot start"),
        run_web_server_in_background(server=server),
    ):
        raise AssertionError("unreachable")

    server.shutdown.assert_not_called()
    server.server_close.assert_called_once_with()
