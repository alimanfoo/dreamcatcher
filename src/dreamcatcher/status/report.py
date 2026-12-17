"""Read status reports for a dreamcatcher instance."""

from collections import Counter
from collections.abc import Callable, Iterable, Sequence
from dataclasses import dataclass
from datetime import datetime, timedelta
from typing import cast

from dreamcatcher.agent_work import (
    AgentWork,
    AgentWorkEnding,
    read_agent_work,
)
from dreamcatcher.campaigns import CampaignChild
from dreamcatcher.clock import read_current_time
from dreamcatcher.config import AgentHarness
from dreamcatcher.daemon_runs import DaemonRunRecord
from dreamcatcher.documents import read_json_if_exists, read_text
from dreamcatcher.harness_adapters import AgentWorkKind
from dreamcatcher.lock import is_daemon_lock_held
from dreamcatcher.scheduler.faults import read_scheduler_record
from dreamcatcher.scheduler.models import (
    GlobalCooldown,
    RequestRow,
    SchedulerRecord,
    StartTimeFinding,
)
from dreamcatcher.state import StateDirectory
from dreamcatcher.status.agent_work import (
    AGENT_WORK_ENDING_WORDS,
    AGENT_WORK_STATUS_VALUES_IN_ATTENTION_ORDER,
    AgentWorkStatus,
    AgentWorkStatusReader,
    AgentWorkStatusValue,
)
from dreamcatcher.status.findings import describe_issue_state
from dreamcatcher.status.requests import (
    RequestStatus,
    RequestStatusValue,
    describe_request,
)
from dreamcatcher.words import describe_count, describe_span

# The address of the documentation site, which the views link to.
DOCUMENTATION_URL = "https://alimanfoo.github.io/dreamcatcher/"

# The words that the chips under a campaign can show, in the order that its
# summary counts them: how open assignments stand, in attention order, then how
# ended ones ended, then the words that only requests show.
_CHILD_WORDS_IN_SUMMARY_ORDER = tuple(
    dict.fromkeys(
        [
            *(
                str(value)
                for value in AGENT_WORK_STATUS_VALUES_IN_ATTENTION_ORDER
                if value is not AgentWorkStatusValue.ENDED
            ),
            *AGENT_WORK_ENDING_WORDS.values(),
            *(str(value) for value in RequestStatusValue),
        ]
    )
)

# The guidance that an empty section of each kind gives, naming its labels.
_EMPTY_SECTION_GUIDANCE = {
    AgentWorkKind.ASSIGNMENT: (
        "Assign an issue to yourself and label it with {labels} "
        "to create an assignment."
    ),
    AgentWorkKind.CAMPAIGN: (
        "Assign a parent issue to yourself and label it with {labels} "
        "to start a campaign."
    ),
    AgentWorkKind.CONVERSATION: (
        "Assign an issue to yourself, label it with {labels} "
        "and post a comment to start a conversation."
    ),
}


@dataclass(frozen=True, kw_only=True)
class StatusFact:
    """Hold one labelled fact that a view shows.

    A fact in progress names work that is working now, which the web page
    marks with motion.
    """

    label: str
    value: str
    is_warning: bool = False
    is_in_progress: bool = False


@dataclass(frozen=True, kw_only=True)
class DaemonStatusFact:
    """Describe the labelled daemon state that both status views show."""

    label: str
    state: str
    version: str | None
    process: str | None

    @property
    def value(self) -> str:
        """The daemon state, version and process in display order."""
        return " · ".join(filter(None, (self.state, self.version, self.process)))


@dataclass(frozen=True, kw_only=True)
class DocumentationLink:
    """Name one page or section of the documentation site, with its address."""

    title: str
    url: str


@dataclass(frozen=True, kw_only=True)
class SectionGuidance:
    """Say how to start work of a kind whose section has nothing active.

    Guidance for a kind that the daemon does not route links to how to route it.
    """

    message: str
    documentation: DocumentationLink | None


@dataclass(frozen=True, kw_only=True)
class AgentWorkStatusSection:
    """Describe one kind of agent work as a status view shows it."""

    heading: str
    guidance: SectionGuidance | None


# The documentation that says how to route each kind, for a kind the daemon
# does not route.
_CONFIGURE_DOCUMENTATION = DocumentationLink(
    title="Configure labels and harnesses", url=f"{DOCUMENTATION_URL}configure/"
)
_ROUTE_DOCUMENTATION = {
    AgentWorkKind.ASSIGNMENT: _CONFIGURE_DOCUMENTATION,
    AgentWorkKind.CAMPAIGN: DocumentationLink(
        title="Configure a campaign route",
        url=f"{DOCUMENTATION_URL}start-a-campaign/#configure-a-campaign-route",
    ),
    AgentWorkKind.CONVERSATION: _CONFIGURE_DOCUMENTATION,
}


@dataclass(frozen=True, kw_only=True)
class UnrequestedSubIssue:
    """Describe a campaign's sub-issue that has no assignment or request."""

    child: CampaignChild

    @property
    def issue_state(self) -> str:
        """Whether the child's issue is open or closed, in words."""
        return describe_issue_state(state=self.child.state)


@dataclass(frozen=True, kw_only=True)
class CampaignChildOverview:
    """Hold an active campaign's sub-issue statuses in the order they appear."""

    summary: str
    active: Sequence[AgentWorkStatus]
    requests: Sequence[RequestStatus]
    unrequested: Sequence[UnrequestedSubIssue]
    ended: Sequence[AgentWorkStatus]


@dataclass(frozen=True, kw_only=True)
class DreamcatcherDaemonStatus:
    """Describe whether a daemon is running, and the current or latest daemon run."""

    is_running: bool
    run: DaemonRunRecord | None

    @property
    def pid(self) -> int | None:
        """The running daemon's process ID, from the latest daemon run record.

        A daemon writes its daemon run record just after it takes the lock, so for
        that moment a starting daemon reports the previous daemon run's record.
        """
        return None if not self.is_running or self.run is None else self.run.pid

    @property
    def preferred_harness(self) -> AgentHarness | None:
        """The preferred harness given to the current or latest `dreamcatcher run`."""
        return None if self.run is None else self.run.preferred_harness

    @property
    def dreamcatcher_version(self) -> str | None:
        """The version used by the current or latest daemon run."""
        return None if self.run is None else self.run.version

    @property
    def max_agents(self) -> int | None:
        """The agent capacity selected for the current or latest daemon run."""
        return None if self.run is None else self.run.max_agents

    @property
    def status_fact(self) -> DaemonStatusFact:
        """Whether the daemon runs, with its version and process ID when it does."""
        if not self.is_running:
            return DaemonStatusFact(
                label="daemon", state="not running", version=None, process=None
            )
        version = (
            None
            if self.dreamcatcher_version is None
            else f"dreamcatcher v{self.dreamcatcher_version}"
        )
        process = None if self.pid is None else f"pid {self.pid}"
        return DaemonStatusFact(
            label="daemon", state="running", version=version, process=process
        )


@dataclass(frozen=True, kw_only=True)
class DreamcatcherStatusReport:
    """Describe one dreamcatcher instance from its local state."""

    at: datetime
    repository: str | None
    daemon: DreamcatcherDaemonStatus
    latest_update_finished: datetime | None
    scheduler_failures: Sequence[str]
    working_agents: int
    active_global_cooldown: GlobalCooldown | None
    request_statuses: Sequence[RequestStatus]
    work_statuses: Sequence[AgentWorkStatus]

    @property
    def instance_facts(self) -> tuple[StatusFact, ...]:
        """The known instance facts, in the order that a view shows them.

        A global cooldown is a warning.
        """
        daemon = self.daemon
        cooldown = self.active_global_cooldown
        facts = (
            None
            if daemon.preferred_harness is None
            else StatusFact(
                label="preferred harness", value=str(daemon.preferred_harness)
            ),
            self._describe_next_update(),
            None
            if daemon.max_agents is None
            else StatusFact(
                label="agent capacity",
                value=f"{self.working_agents} of {daemon.max_agents} working",
            ),
            None
            if cooldown is None
            else StatusFact(
                label="global cooldown",
                value=f"ends in {describe_span(span=cooldown.ends - self.at)}",
                is_warning=True,
            ),
        )
        return tuple(fact for fact in facts if fact is not None)

    def _describe_next_update(self) -> StatusFact | None:
        """Count down to the next update, or say that one is running.

        The daemon waits its interval after each update finishes, so the next
        update is running once that wait is over, and before this daemon run's
        first update finishes. A record of an earlier daemon run's update
        finished before this daemon run started.
        """
        run = self.daemon.run
        if not self.daemon.is_running or run is None:
            return None
        finished = self.latest_update_finished
        if finished is not None and finished >= run.started:
            remaining = finished + timedelta(seconds=run.interval_seconds) - self.at
            if remaining > timedelta():
                return StatusFact(
                    label="next update", value=f"in {describe_span(span=remaining)}"
                )
        return StatusFact(label="next update", value="updating", is_in_progress=True)

    def describe_section(self, *, kind: AgentWorkKind) -> AgentWorkStatusSection:
        """Describe one kind's section, which every kind has.

        The guidance shows only while nothing of the kind is active and a daemon
        run is recorded, because the routes are those of the current or latest
        daemon run. It names the labels of the kind that the daemon run routes,
        or says how to route the kind when it routes none.
        """
        run = self.daemon.run
        is_active = any(
            status.row.kind is kind for status in self.request_statuses
        ) or any(status.is_active for status in self._list_work_statuses(kind=kind))
        return AgentWorkStatusSection(
            heading=f"{kind}s",
            guidance=(
                None
                if is_active or run is None
                else _compose_section_guidance(
                    kind=kind, labels=run.list_labels(kind=kind)
                )
            ),
        )

    def list_request_statuses(self, *, kind: AgentWorkKind) -> list[RequestStatus]:
        """Return requests of one kind in take-up order.

        Available requests come first in the tick's oldest-first issue order.
        Then take the oldest request whose listed blockers have all been
        placed, falling back to the oldest remaining request in a cycle.
        """
        requests = [
            status for status in self.request_statuses if status.row.kind is kind
        ]
        ordered = [
            status
            for status in requests
            if status.value is RequestStatusValue.AVAILABLE
        ]
        remaining = [
            (status, _collect_local_blockers(row=status.row))
            for status in requests
            if status.value is not RequestStatusValue.AVAILABLE
        ]
        while remaining:
            issues = {status.row.issue for status, _ in remaining}
            index = next(
                (
                    index
                    for index, (_, blockers) in enumerate(remaining)
                    if blockers.isdisjoint(issues)
                ),
                0,
            )
            status, _ = remaining.pop(index)
            ordered.append(status)
        return ordered

    def list_active_work_statuses(
        self, *, kind: AgentWorkKind
    ) -> list[AgentWorkStatus]:
        """Return the work of one kind that has not ended, in attention order."""
        return sorted(
            (
                status
                for status in self._list_work_statuses(kind=kind)
                if status.is_active
            ),
            key=lambda status: AGENT_WORK_STATUS_VALUES_IN_ATTENTION_ORDER.index(
                status.value
            ),
        )

    def list_ended_work_statuses(self, *, kind: AgentWorkKind) -> list[AgentWorkStatus]:
        """Return the work of one kind that has ended, most recently ended first."""
        return sorted(
            (
                status
                for status in self._list_work_statuses(kind=kind)
                if status.has_ended
            ),
            key=lambda status: cast("AgentWorkEnding", status.work.ending).at,
            reverse=True,
        )

    def describe_campaign_children(
        self, *, campaign: AgentWorkStatus
    ) -> CampaignChildOverview | None:
        """Describe an active campaign's sub-issues in the same order as the tabs.

        Use the newest local assignment at each issue, even before the next
        tick records it on the campaign. Sub-issues with no assignment or
        request keep the parent's order. An active campaign has a summary even
        when its sub-issues are unknown.
        """
        closed_summary = campaign.closed_children_summary
        if closed_summary is None:
            return None
        children = campaign.children or ()
        issues = {child.issue for child in children}
        kind = AgentWorkKind.ASSIGNMENT
        assignments = {
            status.work.record.issue: status
            for status in sorted(
                self._list_work_statuses(kind=kind),
                key=lambda status: status.work.identifier,
            )
            if status.work.record.issue in issues
        }
        identifiers = {status.work.identifier for status in assignments.values()}
        requests = [
            request
            for request in self.list_request_statuses(kind=kind)
            if request.row.issue in issues
        ]
        issues_with_cards = assignments.keys() | {
            request.row.issue for request in requests
        }
        return CampaignChildOverview(
            summary=_summarise_campaign_children(
                closed_summary=closed_summary,
                assignments=assignments.values(),
                requests=requests,
            ),
            active=[
                status
                for status in self.list_active_work_statuses(kind=kind)
                if status.work.identifier in identifiers
            ],
            requests=requests,
            unrequested=[
                UnrequestedSubIssue(child=child)
                for child in children
                if child.issue not in issues_with_cards
            ],
            ended=[
                status
                for status in self.list_ended_work_statuses(kind=kind)
                if status.work.identifier in identifiers
            ],
        )

    def _list_work_statuses(self, *, kind: AgentWorkKind) -> list[AgentWorkStatus]:
        return [
            status for status in self.work_statuses if status.work.record.kind is kind
        ]


def _summarise_campaign_children(
    *,
    closed_summary: str,
    assignments: Iterable[AgentWorkStatus],
    requests: Sequence[RequestStatus],
) -> str:
    counts = Counter(status.words for status in assignments)
    counts.update(str(request.value) for request in requests)
    words = [
        f"{counts[word]} {word}"
        for word in _CHILD_WORDS_IN_SUMMARY_ORDER
        if counts[word]
    ]
    return f"{closed_summary} · {', '.join(words)}" if words else closed_summary


def describe_ended_work_count(*, number: int, kind: AgentWorkKind) -> str:
    """Count ended work by kind in the words used by both status views."""
    return describe_count(number=number, noun=f"ended {kind}")


def _collect_local_blockers(*, row: RequestRow) -> set[int]:
    finding = row.finding
    if not isinstance(finding, StartTimeFinding):
        return set()
    return {
        issue.number for issue in finding.blocking_issues if issue.repository is None
    }


def _compose_section_guidance(
    *, kind: AgentWorkKind, labels: tuple[str, ...]
) -> SectionGuidance:
    if not labels:
        return SectionGuidance(
            message=(
                f"Add a [[{kind}]] route to dreamcatcher.toml and restart "
                f"the daemon to enable {kind}s."
            ),
            documentation=_ROUTE_DOCUMENTATION[kind],
        )
    return SectionGuidance(
        message=_EMPTY_SECTION_GUIDANCE[kind].format(
            labels=_describe_route_labels(labels=labels)
        ),
        documentation=None,
    )


def _describe_route_labels(*, labels: tuple[str, ...]) -> str:
    if len(labels) == 1:
        return labels[0]
    return f"{', '.join(labels[:-1])} or {labels[-1]}"


def read_status_report(
    *, state: StateDirectory, clock: Callable[[], datetime] = read_current_time
) -> DreamcatcherStatusReport:
    """Read a status report from local state alone."""
    daemon = read_dreamcatcher_daemon_status(state=state)
    reader = _create_status_reader(state=state, daemon=daemon, clock=clock)
    scheduler_record = reader.scheduler_record
    all_work = read_agent_work(state=state)
    work_statuses = [
        reader.derive(work=work) for work in _sort_by_issue_newest_first(work=all_work)
    ]
    return DreamcatcherStatusReport(
        at=reader.at,
        repository=read_repository(state=state),
        daemon=daemon,
        latest_update_finished=(
            None if scheduler_record is None else scheduler_record.finished
        ),
        scheduler_failures=(
            ()
            if scheduler_record is None or not daemon.is_running
            else tuple(scheduler_record.failures)
        ),
        working_agents=sum(status.is_working for status in work_statuses),
        active_global_cooldown=(
            None if scheduler_record is None else scheduler_record.cooldown
        ),
        request_statuses=(
            []
            if scheduler_record is None
            else _describe_requests_without_open_work(
                rows=scheduler_record.rows, work=all_work
            )
        ),
        work_statuses=work_statuses,
    )


def _describe_requests_without_open_work(
    *, rows: Sequence[RequestRow], work: Sequence[AgentWork]
) -> list[RequestStatus]:
    """Describe each request that the tick found no work for and no work answers.

    The tick writes its record as it finishes, after it has started work, so
    for that moment the work records already show work that answers a request
    the previous tick's record still lists.
    """
    return [
        describe_request(row=row)
        for row in rows
        if row.agent_work_identifier is None
        and not any(
            item.answers_request(
                issue=row.issue, kind=row.kind, label=row.dispatch_label
            )
            for item in work
        )
    ]


def _read_status_facts(
    *, state: StateDirectory, clock: Callable[[], datetime]
) -> tuple[datetime, SchedulerRecord | None]:
    at = clock()
    return at, read_scheduler_record(state=state, at=at)


def _sort_by_issue_newest_first(*, work: list[AgentWork]) -> list[AgentWork]:
    """Return the work in ascending issue order, the newest at each issue first."""
    newest_first = sorted(work, key=lambda item: item.identifier, reverse=True)
    return sorted(newest_first, key=lambda item: item.record.issue)


def read_repository(*, state: StateDirectory) -> str | None:
    """Read the repository name after a daemon has recorded it."""
    if not state.repository.exists():
        return None
    return read_text(path=state.repository).strip()


def read_dreamcatcher_daemon_status(
    *, state: StateDirectory
) -> DreamcatcherDaemonStatus:
    """Read whether a daemon is running, and the current or latest daemon run."""
    return DreamcatcherDaemonStatus(
        is_running=is_daemon_lock_held(path=state.lock),
        run=read_json_if_exists(model=DaemonRunRecord, path=state.daemon_run_record),
    )


def read_agent_work_status(
    *,
    state: StateDirectory,
    work: AgentWork,
    daemon: DreamcatcherDaemonStatus,
    clock: Callable[[], datetime] = read_current_time,
) -> AgentWorkStatus:
    """Read the status of one piece of agent work, of any kind.

    The caller reads the daemon status, so a view that also shows it shows the
    same answer that its round statuses came from.
    """
    reader = _create_status_reader(state=state, daemon=daemon, clock=clock)
    return reader.derive(work=work)


def _create_status_reader(
    *,
    state: StateDirectory,
    daemon: DreamcatcherDaemonStatus,
    clock: Callable[[], datetime],
) -> AgentWorkStatusReader:
    at, scheduler_record = _read_status_facts(state=state, clock=clock)
    return AgentWorkStatusReader(
        state=state,
        at=at,
        is_daemon_running=daemon.is_running,
        scheduler_record=scheduler_record,
    )
