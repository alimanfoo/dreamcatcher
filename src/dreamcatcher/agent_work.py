"""Read and record agent work of every kind.

Every assignment, campaign and conversation is a piece of agent work, with a
directory under `work/` and a worktree under `worktrees/`, both named by its
identifier. Creation writes the work record once, and nothing writes it again.
Every fact that changes later has a file of its own in the work's directory,
and each write replaces that file whole without merging into what was there. So
writers in different processes or threads never erase each other's facts.
"""

import re
from collections.abc import Callable, Sequence
from dataclasses import dataclass, field
from datetime import UTC, datetime
from enum import StrEnum
from pathlib import Path
from typing import Annotated, Literal

from pydantic import AwareDatetime, ConfigDict, Field, RootModel

from dreamcatcher.agent_rounds import (
    AgentRoundPaths,
    AgentRoundRecord,
    read_agent_round_records,
    request_agent_round_stop,
)
from dreamcatcher.commands import CommandError
from dreamcatcher.config import (
    AgentHarness,
    AssignmentRoute,
    CampaignRoute,
    ConversationRoute,
    QuotableText,
    identify_label,
)
from dreamcatcher.documents import (
    DreamcatcherDocument,
    WriteOnceDreamcatcherDocument,
    read_json,
    read_json_if_exists,
    write_json,
    write_json_if_absent,
)
from dreamcatcher.errors import ReportableError
from dreamcatcher.git import is_linked_worktree, remove_worktree
from dreamcatcher.harness_adapters import (
    AgentWorkKind,
    HarnessConfig,
    HarnessSessionIdentifier,
    require_valid_harness_session_identifier,
)
from dreamcatcher.harnesses import find_harness_session_identifier
from dreamcatcher.prompts import compose_issue_instructions
from dreamcatcher.state import StateDirectory

# The file in a work directory saying what the work was created with.
_WORK_RECORD_NAME = "work.json"

# The file in a work directory naming the harness session that its rounds
# continue.
_HARNESS_SESSION_RECORD_NAME = "harness-session.json"

# The file in a work directory saying when the user last asked it to run again.
_RETRY_REQUEST_RECORD_NAME = "retry-request.json"

# The file in a work directory saying when and why the work ended.
_ENDING_RECORD_NAME = "ended.json"

# The directory in a work directory holding a directory per round.
_AGENT_ROUNDS_DIRECTORY_NAME = "rounds"

# An agent work identifier as a person may type it: the issue, the time and the
# kind, in any case, with ASCII digits alone.
_AGENT_WORK_IDENTIFIER_PATTERN = re.compile(
    rf"gh(\d+)-(\d{{8}}-\d{{6}})-({'|'.join(AgentWorkKind)})\Z",
    re.IGNORECASE | re.ASCII,
)


@dataclass(frozen=True, kw_only=True)
class PullRequestDispatchRequest:
    """Hold the route and application time for an assignment or campaign request.

    The application time identifies the request an assignment or campaign
    consumes. A named base records a choice of a branch other than the default.
    """

    route: AssignmentRoute | CampaignRoute
    label_applied_at: datetime
    base_branch: str | None = None


@dataclass(frozen=True, kw_only=True)
class ConversationDispatchRequest:
    """Hold the route for a conversation request."""

    route: ConversationRoute


type DispatchRequest = PullRequestDispatchRequest | ConversationDispatchRequest


class _AgentWorkRecord(WriteOnceDreamcatcherDocument):
    """Model the issue, title, label and recipe of a piece of agent work.

    Creation writes the record once, and nothing writes it again. Every round
    reads this record, so later config edits do not change work in progress.
    """

    issue: int
    title: str
    dispatch_label: str
    harness: AgentHarness
    model: QuotableText
    effort: QuotableText
    harness_config: HarnessConfig = Field(default_factory=dict)
    instructions: str
    base_branch: str | None = None


class PullRequestWorkRecord(_AgentWorkRecord):
    """Record the application time of the request an assignment or campaign consumed."""

    kind: Literal[AgentWorkKind.ASSIGNMENT, AgentWorkKind.CAMPAIGN]
    label_applied_at: AwareDatetime


class ConversationWorkRecord(_AgentWorkRecord):
    """Record a conversation, whose dispatch label acts as a switch."""

    kind: Literal[AgentWorkKind.CONVERSATION]


type AgentWorkRecord = PullRequestWorkRecord | ConversationWorkRecord


class _AgentWorkRecordDocument(
    RootModel[Annotated[AgentWorkRecord, Field(discriminator="kind")]],
    WriteOnceDreamcatcherDocument,
):
    # The root has no fields of its own. Each record still rejects extra fields.
    model_config = ConfigDict(extra=None)


class AgentWorkEndReason(StrEnum):
    """The reasons agent work ends."""

    COMPLETED = "completed"
    CANCELLED = "cancelled"
    ISSUE_CLOSED = "issue closed"


class AgentWorkEnding(WriteOnceDreamcatcherDocument):
    """Model when and why a piece of agent work ended."""

    at: AwareDatetime
    reason: AgentWorkEndReason


@dataclass(frozen=True, kw_only=True)
class AgentWork:
    """Represent one piece of agent work as its persisted state currently reads.

    The directory name is the agent work identifier. The record holds the
    settings that the dispatch chose, and every fact that changes later is read
    from a file of its own beside the record. The rounds are ordered from oldest
    to newest.

    Agent work is open until its ending is recorded.
    """

    directory: Path
    worktree: Path
    record: AgentWorkRecord
    harness_session_identifier: HarnessSessionIdentifier | None = None
    retry_requested_at: datetime | None = None
    ending: AgentWorkEnding | None = None
    rounds: Sequence[AgentRoundRecord] = field(default_factory=list)

    @property
    def identifier(self) -> str:
        """The identifier that the directory, worktree and messages all carry."""
        return self.directory.name

    @property
    def is_open(self) -> bool:
        """Whether the work has not ended."""
        return self.ending is None

    def answers_request(self, *, issue: int, kind: AgentWorkKind, label: str) -> bool:
        """Return whether this work answers the request of a label at an issue.

        Open pull request work answers every label of its kind on its issue.
        An open conversation answers only its own label. Ended work answers
        nothing.
        """
        if (
            not self.is_open
            or issue != self.record.issue
            or kind is not self.record.kind
        ):
            return False
        if kind.is_pull_request_work:
            return True
        return identify_label(name=label) == identify_label(
            name=self.record.dispatch_label
        )

    @property
    def is_round_running(self) -> bool:
        """Whether the latest round has no ending."""
        return bool(self.rounds and self.rounds[-1].ending is None)

    def list_relayed_round_paths(self) -> list[AgentRoundPaths]:
        """Return the paths of the rounds whose input is relayed, newest first.

        The inputs of these rounds are behind the cursor. A round that did not
        consume its input is left out, so what it was given is given again. Every
        other round given an input has relayed it, a running round included.
        """
        paths = (
            self.compose_round_paths(number=record.number)
            for record in reversed(self.rounds)
            if not record.is_unfinished
        )
        return [path for path in paths if path.round_input.exists()]

    @property
    def rounds_directory(self) -> Path:
        """The directory holding a directory per round."""
        return self.directory / _AGENT_ROUNDS_DIRECTORY_NAME

    @property
    def next_round_number(self) -> int:
        """The number the work's next round will carry."""
        return self.rounds[-1].number + 1 if self.rounds else 1

    def find_harness_session_identifier(self) -> HarnessSessionIdentifier | None:
        """Return the recorded harness session identifier, or one found in output."""
        return find_harness_session_identifier(
            harness=self.record.harness,
            agent_work_identifier=self.identifier,
            recorded=self.harness_session_identifier,
            raw_outputs=(
                self.compose_round_paths(number=round_record.number).raw_output
                for round_record in reversed(self.rounds)
            ),
        )

    def compose_round_paths(self, *, number: int) -> AgentRoundPaths:
        """Return the worktree and file paths for a numbered round.

        Every round runs in the work's worktree, and writes into a directory
        named by the number of the round it is. Round numbers start at one and
        increase in execution order.
        """
        return AgentRoundPaths(
            worktree=self.worktree,
            rounds_directory=self.rounds_directory,
            number=number,
        )


def _compose_agent_work_identifier(
    *, issue: int, kind: AgentWorkKind, at: datetime
) -> str:
    """Return the identifier of the work of this kind created at the issue at `at`."""
    return f"GH{issue}-{at:%Y%m%d-%H%M%S}-{kind}"


def parse_agent_work_identifier(*, text: str) -> str | None:
    """Return the agent work identifier that the text spells, as its work spells it.

    Text in any case, or with zeros before the issue number, reads as the
    identifier that names the work's directory.
    """
    identifier_match = _AGENT_WORK_IDENTIFIER_PATTERN.match(text)
    if identifier_match is None:
        return None
    issue, time, kind = identifier_match.groups()
    return f"GH{int(issue)}-{time}-{kind.lower()}"


def create_agent_work(
    *,
    state: StateDirectory,
    request: DispatchRequest,
    preferred_harness: AgentHarness,
    issue: int,
    title: str,
    at: datetime,
) -> AgentWork:
    """Record the work that the route asks for at the issue, with no rounds run yet.

    The route's kind is the work's kind. The route selects a recipe in response
    to the preferred harness, and the recipe supplies the settings that the
    record keeps. Creation writes the record alone, and the rounds prepare
    everything else.
    """
    route = request.route
    harness = route.choose_harness(preferred_harness=preferred_harness)
    recipe = route.recipes[harness]
    instructions = compose_issue_instructions(template=recipe.prompt, issue=issue)
    record: AgentWorkRecord
    if isinstance(request, PullRequestDispatchRequest):
        record = PullRequestWorkRecord(
            issue=issue,
            title=title,
            dispatch_label=route.label,
            kind=request.route.kind,
            harness=harness,
            model=recipe.model,
            effort=recipe.effort,
            harness_config=recipe.config,
            instructions=instructions,
            base_branch=request.base_branch,
            label_applied_at=request.label_applied_at.astimezone(UTC),
        )
    else:
        record = ConversationWorkRecord(
            issue=issue,
            title=title,
            dispatch_label=route.label,
            kind=request.route.kind,
            harness=harness,
            model=recipe.model,
            effort=recipe.effort,
            harness_config=recipe.config,
            instructions=instructions,
        )
    return _record_agent_work(
        state=state,
        identifier=_compose_agent_work_identifier(issue=issue, kind=record.kind, at=at),
        record=record,
    )


def _record_agent_work(
    *, state: StateDirectory, identifier: str, record: AgentWorkRecord
) -> AgentWork:
    """Write the record that makes the agent work exist, and return the work."""
    directory = state.work / identifier
    write_json(document=record, path=directory / _WORK_RECORD_NAME)
    return AgentWork(
        directory=directory, worktree=state.worktrees / identifier, record=record
    )


def read_agent_work(*, state: StateDirectory) -> list[AgentWork]:
    """Return every piece of agent work of every kind, ordered by identifier.

    A directory under `work/` is agent work once its record exists, so a
    directory without one is omitted. An invalid record raises ReportableError.

    The state directory is also what the round records are read through, so a
    process that reads the same one again reads only the records that can have
    changed since.
    """
    return _read_selected_agent_work(
        state=state,
        pattern="*",
        is_selected=lambda record: True,
    )


def read_agent_work_at_issue(*, state: StateDirectory, issue: int) -> list[AgentWork]:
    """Return the agent work of every kind at the issue, oldest first.

    Only directories whose identifier names this issue have their records read,
    so other work that cannot be read does not hide this work.
    """
    return _read_selected_agent_work(
        state=state,
        pattern=f"GH{issue}-*",
        is_selected=lambda record: record.issue == issue,
    )


def find_agent_work(*, state: StateDirectory, identifier: str) -> AgentWork | None:
    """Return the agent work with this exact identifier, if it exists.

    Only that work's own files are read, so another piece of work that cannot be
    read does not hide this one.
    """
    if not _is_agent_work_recorded(state=state, identifier=identifier):
        return None
    directory = state.work / identifier
    return _read_agent_work(
        state=state,
        directory=directory,
        record=_read_agent_work_record(path=directory / _WORK_RECORD_NAME),
    )


def refresh_agent_work(*, state: StateDirectory, work: AgentWork) -> AgentWork:
    """Return the agent work as its persisted state reads now.

    The record is written once, so only the facts that change beside it are
    read again.
    """
    return _read_agent_work(state=state, directory=work.directory, record=work.record)


def _is_agent_work_recorded(*, state: StateDirectory, identifier: str) -> bool:
    """Return whether agent work with this exact identifier has its record.

    The identifier names a directory directly under `work/`, so one that would
    reach elsewhere, such as `..`, names no work.
    """
    directory = state.work / identifier
    return (
        directory.resolve().parent == state.work.resolve()
        and (directory / _WORK_RECORD_NAME).is_file()
    )


def _read_selected_agent_work(
    *,
    state: StateDirectory,
    pattern: str,
    is_selected: Callable[[AgentWorkRecord], bool],
) -> list[AgentWork]:
    """Return the agent work matching `pattern` whose record is selected.

    The work is ordered by identifier. Each record is read first, so work that
    is not selected costs one read. An absent `work/`, as on first use, holds
    no work.
    """
    selected = []
    # A glob over an absent directory yields nothing, where from Python 3.13
    # iterdir raises at once.
    for directory in sorted(state.work.glob(pattern)):
        path = directory / _WORK_RECORD_NAME
        if not path.is_file():
            continue
        record = _read_agent_work_record(path=path)
        if is_selected(record):
            selected.append(
                _read_agent_work(state=state, directory=directory, record=record)
            )
    return selected


def _read_agent_work_record(*, path: Path) -> AgentWorkRecord:
    return read_json(model=_AgentWorkRecordDocument, path=path).root


def _read_agent_work(
    *, state: StateDirectory, directory: Path, record: AgentWorkRecord
) -> AgentWork:
    """Return the agent work whose record is read and whose files are here."""
    return AgentWork(
        directory=directory,
        worktree=state.worktrees / directory.name,
        record=record,
        harness_session_identifier=_read_harness_session_identifier(
            directory=directory
        ),
        retry_requested_at=_read_retry_requested_at(directory=directory),
        ending=read_agent_work_ending(directory=directory),
        rounds=read_agent_round_records(
            cache=state.document_cache,
            directory=directory / _AGENT_ROUNDS_DIRECTORY_NAME,
        ),
    )


class _UserRequestRecord(DreamcatcherDocument):
    """Model when the user asked something of agent work."""

    at: AwareDatetime


class _HarnessSessionRecord(WriteOnceDreamcatcherDocument):
    """Model the harness session that every round of agent work continues."""

    identifier: HarnessSessionIdentifier


def _read_harness_session_identifier(
    *, directory: Path
) -> HarnessSessionIdentifier | None:
    """Return the harness session recorded in the directory, if any."""
    record = read_json_if_exists(
        model=_HarnessSessionRecord, path=directory / _HARNESS_SESSION_RECORD_NAME
    )
    return None if record is None else record.identifier


def record_harness_session_identifier(*, work: AgentWork, identifier: str) -> None:
    """Record the harness session that every round of the agent work continues.

    Recording the session that is already recorded changes nothing. A different
    session raises ReportableError, because all the rounds of one piece of agent
    work continue one session.
    """
    safe_identifier = require_valid_harness_session_identifier(
        agent_work_identifier=work.identifier, identifier=identifier
    )
    recorded = _read_harness_session_identifier(directory=work.directory)
    if recorded == safe_identifier:
        return
    if recorded is not None:
        raise ReportableError(
            f"{work.identifier} reported harness session {safe_identifier}, "
            f"but it already recorded {recorded}."
        )
    write_json(
        document=_HarnessSessionRecord(identifier=safe_identifier),
        path=work.directory / _HARNESS_SESSION_RECORD_NAME,
    )


def _read_user_request_time(*, path: Path) -> datetime | None:
    """Return when the user made the request that the file at path records."""
    record = read_json_if_exists(model=_UserRequestRecord, path=path)
    return None if record is None else record.at


def _record_user_request(*, path: Path, at: datetime) -> None:
    """Write the time of the user's request to path, replacing any earlier one."""
    write_json(document=_UserRequestRecord(at=at), path=path)


def _read_retry_requested_at(*, directory: Path) -> datetime | None:
    """Return when the user last asked the agent work here to run again."""
    return _read_user_request_time(path=directory / _RETRY_REQUEST_RECORD_NAME)


def request_agent_work_retry(*, work: AgentWork, at: datetime) -> None:
    """Record when the user asked faulted agent work to run again."""
    _record_user_request(path=work.directory / _RETRY_REQUEST_RECORD_NAME, at=at)


def request_round_stop_if_ended(*, work: AgentWork, paths: AgentRoundPaths) -> None:
    """Ask a round that has just started to stop if its work has ended.

    Call this once the round's record exists, so that an ending recorded at the
    same moment either lands before this read or finds the round itself.
    """
    if read_agent_work_ending(directory=work.directory) is not None:
        request_agent_round_stop(paths=paths)


def end_agent_work(
    *, work: AgentWork, reason: AgentWorkEndReason, at: datetime
) -> bool:
    """Record that the agent work ended, and why, unless an ending is recorded.

    Return whether this ending is the one recorded. The first ending recorded
    is the work's ending for good, whichever process records it, and an ending
    that comes after it changes nothing.
    """
    return write_json_if_absent(
        document=AgentWorkEnding(at=at, reason=reason),
        path=work.directory / _ENDING_RECORD_NAME,
    )


def remove_agent_work_worktree(*, state: StateDirectory, work: AgentWork) -> None:
    """Remove the work's worktree, whatever is left in it, and keep its records.

    A worktree that is not there is already removed. A removal that Git refuses
    raises ReportableError.
    """
    if not is_linked_worktree(path=work.worktree):
        return
    try:
        remove_worktree(root=state.root, path=work.worktree)
    except CommandError as failure:
        raise ReportableError(
            f"could not remove the worktree of {work.identifier}: {failure.reason}"
        ) from failure


def read_agent_work_ending(*, directory: Path) -> AgentWorkEnding | None:
    """Return the ending currently recorded for the work in directory."""
    return read_json_if_exists(
        model=AgentWorkEnding, path=directory / _ENDING_RECORD_NAME
    )
