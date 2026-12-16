import json
import os
import signal
import sys
from collections.abc import Sequence
from contextlib import contextmanager
from datetime import timedelta
from io import BytesIO, TextIOWrapper
from operator import attrgetter
from unittest.mock import Mock, call

import psutil
import pytest
from clocks import DISPLAY_TIME_ZONE, PINNED, Ticking
from conftest import (
    FILED,
    LATER,
    POST_LIST_PATHS,
    POSTED_BY,
    REPOSITORY,
    SMITH_CLAUDE,
    compose_assignment_issues,
    configure,
    offer_listing,
    wait_for_exit,
)
from fakes import Line
from records import (
    write_assignment,
    write_conversation,
    write_daemon_run,
    write_round,
)
from rows import compose_request_row

from dreamcatcher.agent_rounds import (
    AgentRound,
    AgentRoundOutcome,
    AgentRoundRecord,
    _compose_agent_round_ending,
    request_agent_round_stop,
)
from dreamcatcher.agent_work import find_agent_work
from dreamcatcher.clock import read_boot_time, read_current_time
from dreamcatcher.config import DREAMCATCHER_CONFIG_NAME, AgentHarness
from dreamcatcher.daemon import DreamcatcherDaemon
from dreamcatcher.daemon_runs import DaemonRunRecord, RecordedRoute
from dreamcatcher.documents import read_json, write_json, write_text
from dreamcatcher.errors import ReportableError
from dreamcatcher.harness_adapters import AgentWorkKind
from dreamcatcher.lock import _HeldDaemonLock, hold_daemon_lock, is_daemon_lock_held
from dreamcatcher.scheduler import Scheduler, SchedulingContext
from dreamcatcher.scheduler.models import (
    GlobalCooldown,
    SchedulerRecord,
    StartedRound,
)
from dreamcatcher.state import StateDirectory
from dreamcatcher.version import DREAMCATCHER_VERSION

ASSIGNMENT_ID = "GH13-20260819-184158-assignment"

# How long a scripted harness waits after its first line, so a round the daemon
# launched is certainly still running at the next tick. The waits these tests
# give the daemon take no real time, so its ticks are milliseconds apart.
STILL_RUNNING = 30

# The identifier of the assignment created for issue 8.
CREATED_ASSIGNMENT_ID = "GH8-20260819-184158-assignment"

# Where gh keeps the conversation on the pull request that the assignment on disk
# has open.
CONVERSATION = POST_LIST_PATHS["conversation"]


@pytest.fixture
def isolated_installer(fake, stand_ins, monkeypatch):
    """Return a factory installing these stand-ins and nothing else at all.

    A harness the developer installed for their own use sits on the PATH of
    the machine the suite runs on, and would answer a startup check that a
    test means to fail. So the PATH holds the stand-ins alone.
    """

    def install(*, programs: Sequence[str]) -> None:
        for program in programs:
            fake(program=program)
        monkeypatch.setenv("PATH", str(stand_ins))

    return install


class Interrupting:
    """A wait that lets the daemon tick, then interrupts it like a user would.

    The settle runs before each wait is counted, so a test that needs the round
    a tick launched to have finished waits for it there.
    """

    def __init__(self, *, ticks: int, settle=lambda: None) -> None:
        self.ticks = ticks
        self.settle = settle
        self.waited: list[float] = []

    def __call__(self, seconds: float, /) -> None:
        self.settle()
        self.waited.append(seconds)
        if len(self.waited) == self.ticks:
            raise KeyboardInterrupt


def create_idle_daemon(
    *, root, ticks: int = 2, max_agents: int = 1
) -> tuple[DreamcatcherDaemon, Interrupting, Ticking]:
    waiting = Interrupting(ticks=ticks)
    ticking = Ticking(step=300)
    daemon = DreamcatcherDaemon(
        root=root,
        preferred_harness=AgentHarness.CLAUDE,
        interval=300,
        max_agents=max_agents,
        zone=DISPLAY_TIME_ZONE,
    )
    daemon.clock = ticking
    daemon.wait = waiting
    return daemon, waiting, ticking


def create_scheduler(*, daemon: DreamcatcherDaemon) -> Scheduler:
    """Create the scheduler for one daemon test."""
    return Scheduler(
        context=SchedulingContext(
            repository=REPOSITORY,
            account=POSTED_BY,
            config=daemon.config,
            state=daemon.state,
            clock=daemon.clock,
        ),
        preferred_harness=daemon.preferred_harness,
        rounds=daemon.rounds,
    )


def test_the_daemon_ticks_on_the_interval_until_the_user_interrupts(
    configured_repo, harnesses, gh
):
    daemon, waiting, _ = create_idle_daemon(root=configured_repo)

    daemon.run()

    assert waiting.waited == [300, 300]


def test_the_daemon_keeps_its_companion_inside_its_established_lifetime(
    configured_repo, harnesses, gh
):
    daemon, _, _ = create_idle_daemon(root=configured_repo, ticks=1)
    events = []

    @contextmanager
    def record_companion_lifetime():
        assert daemon.state.daemon_run_record.exists()
        events.append("started")
        try:
            yield
        finally:
            events.append("stopped")

    daemon.run(companion=record_companion_lifetime())

    assert events == ["started", "stopped"]
    assert not is_daemon_lock_held(path=daemon.state.lock)


def test_the_daemon_reports_when_it_has_started_before_its_first_tick(
    configured_repo, harnesses, gh, monkeypatch, capsys
):
    daemon, _, _ = create_idle_daemon(root=configured_repo)

    def verify_report(*, scheduler, at):
        assert (
            capsys.readouterr().out
            == f"2026-08-20 02:41:58  dreamcatcher v{DREAMCATCHER_VERSION} is running\n"
        )
        raise KeyboardInterrupt

    monkeypatch.setattr(daemon, "run_scheduler_tick", verify_report)
    daemon.run()


def test_the_daemon_flushes_every_report(configured_repo, harnesses, gh, monkeypatch):
    daemon, _, _ = create_idle_daemon(root=configured_repo, ticks=1)
    reports = []

    def record_report(line, /, *, flush):
        reports.append((line, flush))

    monkeypatch.setattr("builtins.print", record_report)
    daemon.run()

    assert reports == [
        (
            f"2026-08-20 02:41:58  dreamcatcher v{DREAMCATCHER_VERSION} is running",
            True,
        ),
        ("2026-08-20 02:41:58  nothing launched", True),
    ]


def test_a_tick_output_the_daemon_cannot_write_is_a_named_failure(
    configured_repo, harnesses, gh, monkeypatch
):
    daemon, _, _ = create_idle_daemon(root=configured_repo, ticks=1)
    writes = 0

    def fail_on_the_tick(_line, /, *, flush):
        nonlocal writes
        assert flush
        writes += 1
        if writes == 2:
            raise BrokenPipeError

    monkeypatch.setattr("builtins.print", fail_on_the_tick)

    with pytest.raises(ReportableError, match="Could not write daemon output"):
        daemon.run()

    assert daemon.state.scheduler_record.exists()


def test_every_tick_records_when_it_started_and_finished(
    configured_repo, harnesses, gh, capsys
):
    daemon, _, ticking = create_idle_daemon(root=configured_repo)

    daemon.run()

    recorded = SchedulerRecord.model_validate_json(
        daemon.state.scheduler_record.read_text(encoding="utf-8")
    )
    assert len(ticking.readings) == 4
    assert recorded.at == ticking.readings[-2]
    assert recorded.finished == ticking.readings[-1]
    assert capsys.readouterr().out == (
        f"2026-08-20 02:41:58  dreamcatcher v{DREAMCATCHER_VERSION} is running\n"
        "2026-08-20 02:41:58  nothing launched\n"
        "2026-08-20 02:51:58  nothing launched\n"
    )


def test_a_successful_scheduler_tick_is_recorded_and_reported(
    configured_repo, capsys, monkeypatch
):
    daemon, _, _ = create_idle_daemon(root=configured_repo, ticks=1)
    scheduler = create_scheduler(daemon=daemon)
    scheduler_record = SchedulerRecord(
        at=PINNED,
        finished=PINNED,
        rows=[
            compose_request_row(
                issue=13,
                agent_work_identifier=ASSIGNMENT_ID,
                started_round=StartedRound(number=1),
            )
        ],
    )

    def launch(*, at):
        assert at == PINNED
        return scheduler_record

    monkeypatch.setattr(scheduler, "tick", launch)

    daemon.run_scheduler_tick(scheduler=scheduler, at=PINNED)

    assert read_tick_record(daemon=daemon) == scheduler_record
    written_record = daemon.state.scheduler_record.read_text(encoding="utf-8")
    assert [
        row["agent_work_identifier"] for row in json.loads(written_record)["rows"]
    ] == [ASSIGNMENT_ID]
    assert (
        capsys.readouterr().out
        == f"2026-08-20 02:41:58  launched round for {ASSIGNMENT_ID}\n"
    )


def test_multiple_launches_are_recorded_and_reported(
    configured_repo, capsys, monkeypatch
):
    daemon, _, _ = create_idle_daemon(root=configured_repo, ticks=1)
    scheduler = create_scheduler(daemon=daemon)
    scheduler_record = SchedulerRecord(
        at=PINNED,
        finished=PINNED,
        rows=[
            compose_request_row(
                issue=13,
                agent_work_identifier=ASSIGNMENT_ID,
                started_round=StartedRound(number=1),
            ),
            compose_request_row(
                issue=8,
                kind=AgentWorkKind.CONVERSATION,
                agent_work_identifier="GH8-20260819-184158-conversation",
                started_round=StartedRound(number=1),
            ),
        ],
        failures=["could not refresh assignments"],
    )
    monkeypatch.setattr(scheduler, "tick", lambda *, at: scheduler_record)

    daemon.run_scheduler_tick(scheduler=scheduler, at=PINNED)

    assert read_tick_record(daemon=daemon) == scheduler_record
    assert capsys.readouterr().out == (
        f"2026-08-20 02:41:58  launched rounds for {ASSIGNMENT_ID}, "
        "GH8-20260819-184158-conversation; could not refresh assignments\n"
    )


def test_a_round_that_errored_before_its_harness_ran_is_reported_from_its_row(
    configured_repo, capsys, monkeypatch
):
    daemon, _, _ = create_idle_daemon(root=configured_repo, ticks=1)
    scheduler = create_scheduler(daemon=daemon)
    scheduler_record = SchedulerRecord(
        at=PINNED,
        finished=PINNED,
        rows=[
            compose_request_row(
                issue=13,
                agent_work_identifier=ASSIGNMENT_ID,
                started_round=StartedRound(
                    number=1, launch_failure="git push failed\nhook refused"
                ),
            )
        ],
    )
    monkeypatch.setattr(scheduler, "tick", lambda *, at: scheduler_record)

    daemon.run_scheduler_tick(scheduler=scheduler, at=PINNED)

    assert scheduler_record.failures == []
    assert capsys.readouterr().out == (
        f"2026-08-20 02:41:58  nothing launched; {ASSIGNMENT_ID} round 1 errored: "
        "git push failed hook refused\n"
    )


def test_a_cooldown_report_names_its_local_end(configured_repo, capsys, monkeypatch):
    daemon, _, _ = create_idle_daemon(root=configured_repo, ticks=1)
    scheduler = create_scheduler(daemon=daemon)
    scheduler_record = SchedulerRecord(
        at=PINNED,
        finished=PINNED,
        cooldown=GlobalCooldown(started=PINNED, ends=PINNED + timedelta(minutes=15)),
    )

    monkeypatch.setattr(scheduler, "tick", lambda *, at: scheduler_record)

    daemon.run_scheduler_tick(scheduler=scheduler, at=PINNED)

    assert capsys.readouterr().out == (
        "2026-08-20 02:41:58  nothing launched; global cooldown ends "
        "2026-08-20 02:56:58\n"
    )


def test_a_tick_at_capacity_reports_capacity_before_its_failures(
    configured_repo, capsys, monkeypatch
):
    daemon, _, _ = create_idle_daemon(root=configured_repo, ticks=1)
    scheduler = create_scheduler(daemon=daemon)
    monkeypatch.setitem(scheduler.rounds, ASSIGNMENT_ID, Mock())
    scheduler_record = SchedulerRecord(
        at=PINNED, finished=PINNED, failures=["could not refresh assignments"]
    )
    monkeypatch.setattr(scheduler, "tick", lambda *, at: scheduler_record)

    daemon.run_scheduler_tick(scheduler=scheduler, at=PINNED)

    assert capsys.readouterr().out == (
        "2026-08-20 02:41:58  nothing launched; agent capacity full; "
        "could not refresh assignments\n"
    )


def test_the_daemon_bootstraps_the_state_directory_and_releases_the_lock(
    configured_repo, harnesses, gh
):
    daemon, _, _ = create_idle_daemon(root=configured_repo)

    daemon.run()

    assert (daemon.state.path.parent / ".gitignore").exists()
    assert daemon.state.repository.read_text(encoding="utf-8") == f"{REPOSITORY}\n"
    assert read_json(
        model=DaemonRunRecord,
        path=daemon.state.daemon_run_record,
    ) == DaemonRunRecord(
        pid=os.getpid(),
        started=PINNED,
        preferred_harness=AgentHarness.CLAUDE,
        version=DREAMCATCHER_VERSION,
        max_agents=1,
        interval_seconds=300,
        routes=[RecordedRoute(label="dream:smith", kind=AgentWorkKind.ASSIGNMENT)],
    )
    assert not is_daemon_lock_held(path=daemon.state.lock)


def test_a_second_daemon_refuses_while_the_first_holds_the_repo(
    configured_repo, harnesses, gh, capsys
):
    daemon, _, _ = create_idle_daemon(root=configured_repo, max_agents=4)
    daemon.state.bootstrap()
    write_daemon_run(state=daemon.state, pid=os.getpid(), max_agents=2)
    (daemon.state.path.parent / "repository").write_bytes(b"legacy\n")

    with (
        hold_daemon_lock(path=daemon.state.lock),
        pytest.raises(ReportableError, match="already running"),
    ):
        daemon.run()

    assert (
        read_json(
            model=DaemonRunRecord,
            path=daemon.state.daemon_run_record,
        ).max_agents
        == 2
    )
    assert capsys.readouterr().out == ""


def test_the_daemon_prefers_the_harness_it_was_given(configured_repo):
    assert (
        DreamcatcherDaemon(
            root=configured_repo, preferred_harness=AgentHarness.CODEX
        ).preferred_harness
        is AgentHarness.CODEX
    )


def test_a_checkout_with_no_config_names_the_file_it_needs(repo):
    with pytest.raises(ReportableError, match=DREAMCATCHER_CONFIG_NAME):
        DreamcatcherDaemon(root=repo, preferred_harness=AgentHarness.CLAUDE)


def test_a_directory_that_is_not_a_repository_is_refused(tmp_path):
    with pytest.raises(ReportableError, match="main checkout"):
        DreamcatcherDaemon(root=tmp_path, preferred_harness=AgentHarness.CLAUDE)


def test_a_linked_worktree_is_refused(tmp_path):
    (tmp_path / ".git").write_text("gitdir: elsewhere\n", encoding="utf-8")

    with pytest.raises(ReportableError, match="main checkout"):
        DreamcatcherDaemon(root=tmp_path, preferred_harness=AgentHarness.CLAUDE)


def test_the_state_directory_sits_in_the_checkout(configured_repo):
    daemon = DreamcatcherDaemon(
        root=configured_repo, preferred_harness=AgentHarness.CLAUDE
    )

    assert daemon.state == StateDirectory(root=configured_repo)


def test_a_daemon_run_refuses_when_a_harness_it_could_dispatch_to_is_not_installed(
    configured_repo, isolated_installer
):
    isolated_installer(programs=["claude"])
    daemon, _, _ = create_idle_daemon(root=configured_repo)

    with pytest.raises(ReportableError, match="codex is not on the PATH"):
        daemon.run()


def test_a_daemon_run_refuses_when_the_harness_it_was_named_is_not_installed(
    repo, isolated_installer
):
    (repo / DREAMCATCHER_CONFIG_NAME).write_text(SMITH_CLAUDE, encoding="utf-8")
    isolated_installer(programs=["claude"])
    daemon = DreamcatcherDaemon(root=repo, preferred_harness=AgentHarness.CODEX)
    daemon.wait = Interrupting(ticks=1)

    with pytest.raises(ReportableError, match="codex is not on the PATH"):
        daemon.run()


def test_a_round_the_daemon_before_this_one_left_running_is_ended(
    configured_repo, harnesses, gh, orphan_round_process
):
    directory = write_assignment(
        state=StateDirectory(root=configured_repo), identifier=ASSIGNMENT_ID, issue=13
    )
    write_round(
        directory=directory,
        number=1,
        record=AgentRoundRecord(
            number=1, started=read_current_time(), pid=orphan_round_process.pid
        ),
    )
    daemon, _, _ = create_idle_daemon(root=configured_repo)

    daemon.run()

    assert wait_for_exit(pid=orphan_round_process.pid)
    record = AgentRoundRecord.model_validate_json(
        (directory / "rounds" / "1" / "round.json").read_text(encoding="utf-8")
    )
    assert record.outcome is AgentRoundOutcome.INTERRUPTED


def test_a_sweep_of_a_fresh_state_directory_finds_no_work(configured_repo):
    DreamcatcherDaemon(
        root=configured_repo, preferred_harness=AgentHarness.CLAUDE
    )._sweep_orphans()

    assert not StateDirectory(root=configured_repo).work.exists()


def test_a_round_left_preparing_is_interrupted_with_nothing_to_end(
    configured_repo, monkeypatch
):
    directory = write_assignment(
        state=StateDirectory(root=configured_repo), identifier=ASSIGNMENT_ID, issue=13
    )
    write_round(
        directory=directory,
        number=1,
        record=AgentRoundRecord(number=1, started=PINNED),
    )
    ended = Mock()
    monkeypatch.setattr("dreamcatcher.daemon.teardown.end_process_tree", ended)

    DreamcatcherDaemon(
        root=configured_repo, preferred_harness=AgentHarness.CLAUDE
    )._sweep_orphans()

    ended.assert_not_called()
    record = AgentRoundRecord.model_validate_json(
        (directory / "rounds" / "1" / "round.json").read_text(encoding="utf-8")
    )
    assert record.outcome is AgentRoundOutcome.INTERRUPTED


def test_a_pending_stop_survives_daemon_restart(
    configured_repo, harnesses, gh, orphan_round_process
):
    state = StateDirectory(root=configured_repo)
    directory = write_assignment(state=state, identifier=ASSIGNMENT_ID, issue=13)
    write_round(
        directory=directory,
        number=1,
        record=AgentRoundRecord(
            number=1, started=read_current_time(), pid=orphan_round_process.pid
        ),
    )
    assignment = find_agent_work(state=state, identifier=ASSIGNMENT_ID)
    assert assignment is not None
    request_agent_round_stop(paths=assignment.compose_round_paths(number=1))
    daemon, _, _ = create_idle_daemon(root=configured_repo)

    daemon.run()

    assert wait_for_exit(pid=orphan_round_process.pid)
    record = AgentRoundRecord.model_validate_json(
        (directory / "rounds" / "1" / "round.json").read_text(encoding="utf-8")
    )
    assert record.outcome is AgentRoundOutcome.STOPPED


def test_a_conversation_round_left_running_is_ended(
    configured_repo, harnesses, gh, orphan_round_process
):
    directory = write_conversation(state=StateDirectory(root=configured_repo), issue=8)
    write_round(
        directory=directory,
        number=1,
        record=AgentRoundRecord(
            number=1,
            started=read_current_time(),
            pid=orphan_round_process.pid,
        ),
    )
    daemon, _, _ = create_idle_daemon(root=configured_repo)

    daemon.run()

    assert wait_for_exit(pid=orphan_round_process.pid)
    record = AgentRoundRecord.model_validate_json(
        (directory / "rounds" / "1" / "round.json").read_text(encoding="utf-8")
    )
    assert record.outcome is AgentRoundOutcome.INTERRUPTED


@pytest.mark.parametrize(
    ("is_stop_requested", "outcome"),
    [
        (False, AgentRoundOutcome.INTERRUPTED),
        (True, AgentRoundOutcome.STOPPED),
    ],
)
def test_the_sweep_ends_no_pid_of_a_round_from_before_the_machine_booted(
    configured_repo, harnesses, gh, orphan_round_process, is_stop_requested, outcome
):
    state = StateDirectory(root=configured_repo)
    directory = write_assignment(state=state, identifier=ASSIGNMENT_ID, issue=13)
    write_round(
        directory=directory,
        number=1,
        record=AgentRoundRecord(
            number=1,
            started=read_boot_time() - timedelta(hours=1),
            pid=orphan_round_process.pid,
        ),
    )
    if is_stop_requested:
        assignment = find_agent_work(state=state, identifier=ASSIGNMENT_ID)
        assert assignment is not None
        request_agent_round_stop(paths=assignment.compose_round_paths(number=1))
    daemon, _, _ = create_idle_daemon(root=configured_repo)

    daemon.run()

    assert psutil.pid_exists(orphan_round_process.pid)
    record = AgentRoundRecord.model_validate_json(
        (directory / "rounds" / "1" / "round.json").read_text(encoding="utf-8")
    )
    assert record.outcome is outcome


def test_a_round_that_recorded_an_ending_is_left_running_by_the_sweep(
    configured_repo, harnesses, gh, orphan_round_process
):
    directory = write_assignment(
        state=StateDirectory(root=configured_repo), identifier=ASSIGNMENT_ID, issue=13
    )
    write_round(
        directory=directory,
        number=1,
        record=AgentRoundRecord(
            number=1,
            started=PINNED,
            pid=orphan_round_process.pid,
            ending=_compose_agent_round_ending(at=PINNED, status=0),
        ),
    )
    daemon, _, _ = create_idle_daemon(root=configured_repo)

    daemon.run()

    assert psutil.pid_exists(orphan_round_process.pid)


def read_sole_failure(*, daemon) -> str:
    """The one failure that held back the daemon's most recent tick."""
    [failure] = read_tick_record(daemon=daemon).failures
    return failure


def read_tick_record(*, daemon) -> SchedulerRecord:
    """What the daemon's most recent tick wrote down."""
    return SchedulerRecord.model_validate_json(
        daemon.state.scheduler_record.read_text(encoding="utf-8")
    )


def test_a_tick_whose_listing_failed_records_what_it_could_not_read(
    ready_repo, gh_with_available_issue, capsys
):
    gh_with_available_issue.fails(
        stderr="gh: could not connect to github.com\ngh: try again", to="issue list"
    )
    daemon, _, _ = create_idle_daemon(root=ready_repo, ticks=1)

    daemon.run()

    assert "could not connect" in read_sole_failure(daemon=daemon)
    assert read_tick_record(daemon=daemon).rows == []
    output = capsys.readouterr().out
    assert output.startswith(
        f"2026-08-20 02:41:58  dreamcatcher v{DREAMCATCHER_VERSION} is running\n"
        "2026-08-20 02:41:58  nothing launched; could not list issues: "
    )
    assert output.endswith("gh: could not connect to github.com gh: try again\n")
    assert output.count("\n") == 2


def test_tick_output_escapes_text_the_stream_cannot_encode(
    ready_repo, gh_with_available_issue, harnesses, monkeypatch
):
    gh_with_available_issue.fails(stderr="gh: wait — try again", to="issue list")
    daemon, _, _ = create_idle_daemon(root=ready_repo, ticks=1)
    buffered = BytesIO()
    output = TextIOWrapper(buffered, encoding="ascii", newline="\n")
    monkeypatch.setattr(sys, "stdout", output)

    daemon.run()
    output.flush()

    assert b"gh: wait \\u2014 try again" in buffered.getvalue()


def test_a_tick_whose_round_could_not_prepare_records_it_and_ticks_again(
    ready_repo,
):
    # A file where every worktree goes, so no assignment can be created.
    state = StateDirectory(root=ready_repo)
    state.path.mkdir(parents=True)
    state.worktrees.write_text("something else is here\n", encoding="utf-8")
    daemon, waiting, _ = create_idle_daemon(root=ready_repo, ticks=2)

    daemon.run()

    assert waiting.waited == [300, 300]
    record = read_tick_record(daemon=daemon)
    assert record.failures == []
    assert record.launched_agent_work_identifiers == []
    [row] = record.rows
    assert row.started_round is not None
    assert row.started_round.number == 2
    assert row.started_round.launch_failure is not None
    assert "git worktree add" in row.started_round.launch_failure


def test_a_daemon_run_that_cannot_be_told_which_repository_this_is_refuses(
    cloned_repo, gh, harnesses
):
    configure(root=cloned_repo)
    gh.fails(stderr="gh: no such remote", to="repo view")
    daemon = DreamcatcherDaemon(root=cloned_repo, preferred_harness=AgentHarness.CLAUDE)
    daemon.wait = Interrupting(ticks=1)

    with pytest.raises(ReportableError, match="cannot tell which repository"):
        daemon.run()

    # The daemon run names itself before it asks gh anything, so a reader that finds
    # the lock held reads this daemon run's pid.
    assert (
        read_json(model=DaemonRunRecord, path=daemon.state.daemon_run_record).pid
        == os.getpid()
    )


def test_the_daemon_ends_the_rounds_it_holds_as_it_goes_down(ready_repo, harnesses):
    harnesses["claude"].streams(
        lines=[Line(text="still working\n")], delay=STILL_RUNNING
    )
    daemon, _, _ = create_idle_daemon(root=ready_repo, ticks=1)

    daemon.run()

    agent_round = daemon.rounds[CREATED_ASSIGNMENT_ID]
    assert not agent_round.is_alive
    assert wait_for_exit(pid=agent_round.harness_process.pid)


# The signals that should end a daemon as Ctrl-C does. Windows has no hangup.
if sys.platform == "win32":
    TERMINATION_SIGNALS = [signal.SIGTERM]
else:
    TERMINATION_SIGNALS = [signal.SIGTERM, signal.SIGHUP]


@pytest.mark.parametrize("number", TERMINATION_SIGNALS, ids=attrgetter("name"))
def test_a_termination_signal_ends_the_daemon_and_its_rounds_as_an_interrupt_does(
    ready_repo, harnesses, number
):
    harnesses["claude"].streams(
        lines=[Line(text="still working\n")], delay=STILL_RUNNING
    )
    daemon, waiting, _ = create_idle_daemon(root=ready_repo)
    waiting.settle = lambda: signal.raise_signal(number)

    daemon.run()

    assert waiting.waited == []
    agent_round = daemon.rounds[CREATED_ASSIGNMENT_ID]
    assert agent_round.record.outcome is AgentRoundOutcome.INTERRUPTED
    assert wait_for_exit(pid=agent_round.harness_process.pid)


@pytest.mark.parametrize("number", TERMINATION_SIGNALS, ids=attrgetter("name"))
def test_a_second_termination_signal_leaves_the_rounds_to_end(
    ready_repo, harnesses, number, monkeypatch
):
    harnesses["claude"].streams(
        lines=[Line(text="still working\n")], delay=STILL_RUNNING
    )
    daemon, waiting, _ = create_idle_daemon(root=ready_repo)
    waiting.settle = lambda: signal.raise_signal(number)
    end_for_daemon_shutdown = AgentRound.end_for_daemon_shutdown

    def end_after_another_signal(agent_round: AgentRound, /) -> None:
        """Stand in for the method, which Python hands the round by position."""
        signal.raise_signal(number)
        end_for_daemon_shutdown(agent_round)

    monkeypatch.setattr(AgentRound, "end_for_daemon_shutdown", end_after_another_signal)

    daemon.run()

    agent_round = daemon.rounds[CREATED_ASSIGNMENT_ID]
    assert agent_round.record.outcome is AgentRoundOutcome.INTERRUPTED
    assert wait_for_exit(pid=agent_round.harness_process.pid)


@pytest.mark.parametrize("number", TERMINATION_SIGNALS, ids=attrgetter("name"))
def test_the_daemon_puts_back_the_signal_handler_it_found(
    configured_repo, harnesses, gh, number
):
    found = signal.getsignal(number)
    daemon, _, _ = create_idle_daemon(root=configured_repo)

    daemon.run()

    assert signal.getsignal(number) == found


def test_a_daemon_started_to_ignore_hangups_outlives_one(
    configured_repo, harnesses, gh
):
    if sys.platform == "win32":
        pytest.skip("Windows has no hangup signal")
    daemon, waiting, _ = create_idle_daemon(root=configured_repo)
    waiting.settle = lambda: signal.raise_signal(signal.SIGHUP)
    found = signal.signal(signal.SIGHUP, signal.SIG_IGN)
    try:
        daemon.run()
    finally:
        signal.signal(signal.SIGHUP, found)

    assert waiting.waited == [300, 300]


def test_a_daemon_that_loses_its_lock_runs_no_other_tick_and_stops_rounds(
    ready_repo, harnesses, monkeypatch
):
    harnesses["claude"].streams(
        lines=[Line(text="still working\n")], delay=STILL_RUNNING
    )
    daemon, _, _ = create_idle_daemon(root=ready_repo)
    interval = Mock()
    daemon.wait = interval.wait
    run_scheduler_tick = Mock(wraps=daemon.run_scheduler_tick)
    daemon.run_scheduler_tick = run_scheduler_tick

    interval.require_held.side_effect = ReportableError("the daemon lock was lost")
    monkeypatch.setattr(
        _HeldDaemonLock,
        "require_held",
        interval.require_held,
    )

    with pytest.raises(ReportableError, match="daemon lock was lost"):
        daemon.run()

    assert run_scheduler_tick.call_count == 1
    assert interval.mock_calls == [call.wait(300), call.require_held()]
    agent_round = daemon.rounds[CREATED_ASSIGNMENT_ID]
    assert not agent_round.is_alive
    assert wait_for_exit(pid=agent_round.harness_process.pid)


def test_a_daemon_run_that_cannot_read_an_assignment_refuses_to_start(ready_repo):
    state = StateDirectory(root=ready_repo)
    directory = write_assignment(state=state, identifier=ASSIGNMENT_ID, issue=13)
    (directory / "work.json").write_text("{}", encoding="utf-8")
    daemon, _, _ = create_idle_daemon(root=ready_repo, ticks=1)

    with pytest.raises(ReportableError, match=r"work\.json is not valid"):
        daemon.run()


def test_a_tick_that_cannot_read_a_record_ends_the_daemon_run_and_its_rounds(
    ready_repo, harnesses
):
    harnesses["claude"].streams(
        lines=[Line(text="still working\n")], delay=STILL_RUNNING
    )
    daemon, waiting, _ = create_idle_daemon(root=ready_repo, ticks=3)
    last_complete_records = []
    readable_work_records = []

    def damage_the_assignment_record():
        last_complete_records.append(daemon.state.scheduler_record.read_bytes())
        assignment = find_agent_work(
            state=daemon.state, identifier=CREATED_ASSIGNMENT_ID
        )
        assert assignment is not None
        work_record = assignment.directory / "work.json"
        readable_work_records.append((work_record, work_record.read_bytes()))
        work_record.write_bytes(b"{}\n")

    waiting.settle = damage_the_assignment_record
    events = []

    @contextmanager
    def record_companion_lifetime():
        events.append("started")
        try:
            yield
        finally:
            events.append("stopped")

    with pytest.raises(ReportableError, match=r"work\.json is not valid"):
        daemon.run(companion=record_companion_lifetime())

    assert waiting.waited == [300]
    assert daemon.state.scheduler_record.read_bytes() == last_complete_records[0]
    assert events == ["started", "stopped"]
    assert not is_daemon_lock_held(path=daemon.state.lock)
    agent_round = daemon.rounds[CREATED_ASSIGNMENT_ID]
    assert agent_round.record.outcome is AgentRoundOutcome.INTERRUPTED
    assert wait_for_exit(pid=agent_round.harness_process.pid)

    [(work_record, readable_work_record)] = readable_work_records
    work_record.write_bytes(readable_work_record)
    restarted, _, _ = create_idle_daemon(root=ready_repo, ticks=1)
    restarted.run()

    [row] = read_tick_record(daemon=restarted).rows
    assert row.agent_work_identifier == CREATED_ASSIGNMENT_ID
    assert row.started_round == StartedRound(number=2)


def test_a_tick_that_cannot_write_a_work_record_ends_the_daemon_run_and_its_rounds(
    ready_repo, gh_with_available_issue, harnesses
):
    harnesses["claude"].streams(
        lines=[Line(text="still working\n")], delay=STILL_RUNNING
    )
    offer_listing(
        gh=gh_with_available_issue,
        issues=compose_assignment_issues(filed=[(8, FILED), (9, LATER)]),
    )
    daemon, _, _ = create_idle_daemon(root=ready_repo, ticks=1, max_agents=2)
    last_complete_record = SchedulerRecord(at=PINNED, finished=PINNED)
    write_json(document=last_complete_record, path=daemon.state.scheduler_record)
    # A file where the second assignment's directory goes, so its record
    # cannot be written.
    write_text(text="", path=daemon.state.work / "GH9-20260819-184158-assignment")

    with pytest.raises(ReportableError, match=r"cannot write .*GH9"):
        daemon.run()

    assert read_tick_record(daemon=daemon) == last_complete_record
    agent_round = daemon.rounds[CREATED_ASSIGNMENT_ID]
    assert agent_round.record.outcome is AgentRoundOutcome.INTERRUPTED
    assert wait_for_exit(pid=agent_round.harness_process.pid)


def test_a_tick_that_fails_after_starting_a_round_ends_that_round(
    ready_repo, harnesses, monkeypatch
):
    harnesses["claude"].streams(
        lines=[Line(text="still working\n")], delay=STILL_RUNNING
    )
    monkeypatch.setattr(
        "dreamcatcher.scheduler.tick.request_round_stop_if_ended",
        Mock(side_effect=ReportableError("cannot read the work's ending")),
    )
    daemon, _, _ = create_idle_daemon(root=ready_repo, ticks=1)

    with pytest.raises(ReportableError, match="cannot read the work's ending"):
        daemon.run()

    agent_round = daemon.rounds[CREATED_ASSIGNMENT_ID]
    assert agent_round.record.outcome is AgentRoundOutcome.INTERRUPTED
    assert wait_for_exit(pid=agent_round.harness_process.pid)


@pytest.mark.parametrize("record", ["{}", "null"])
def test_an_invalid_scheduler_record_ends_the_daemon_run(
    configured_repo, harnesses, gh, record
):
    daemon, _, _ = create_idle_daemon(root=configured_repo)
    daemon.state.bootstrap()
    write_text(text=record, path=daemon.state.scheduler_record)

    with pytest.raises(ReportableError, match=r"scheduler\.json is not valid"):
        daemon.run()


def test_a_daemon_run_that_cannot_be_told_which_account_gh_is_signed_in_as_refuses(
    cloned_repo, gh, harnesses
):
    configure(root=cloned_repo)
    gh.fails(stderr="gh: you are not logged in", to="api user")
    daemon = DreamcatcherDaemon(root=cloned_repo, preferred_harness=AgentHarness.CLAUDE)
    daemon.wait = Interrupting(ticks=1)

    with pytest.raises(ReportableError, match="cannot tell which account"):
        daemon.run()
