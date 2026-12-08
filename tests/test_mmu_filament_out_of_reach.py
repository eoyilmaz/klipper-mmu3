"""Tests for filament at the switch sensor that FINDA doesn't detect (#101).

The filament broke in the extruder, or the filament switch sensor is falsely
triggered. The real unload steps run against a simulated filament here.
"""

# Standard Library Imports
import contextlib
import sys
import types

# Third-Party Imports
import pytest

# The real module imports Klipper's ``extras.manual_stepper``; stub it so the
# module under test can be imported standalone.
sys.modules.setdefault(
    "extras.manual_stepper",
    types.SimpleNamespace(ManualStepper=object),
)

# Local Imports
import extras.mmu as mmu_module  # noqa: E402
from extras.mmu import (  # noqa: E402
    MMU,
    FilamentPos,
    FilamentSwitchSensorPosition,
    Operation,
    OperationKind,
    auto_pause,
)

ERROR = "broken in the extruder or the sensor is falsely triggered"
PRE_GEARS = FilamentSwitchSensorPosition.PreGears
ON_GEARS = FilamentSwitchSensorPosition.OnGears


class CommandError(Exception):
    """Stands in for Klipper's ``command_error``."""


class FakePulley:
    """Records the moves, a homing move pulls the filament out of FINDA."""

    def __init__(self, mmu: MMU) -> None:
        self.mmu = mmu

    def do_set_position(self, position):
        pass

    def do_move(self, movepos, speed, accel, sync=True):
        self.mmu.calls.append(("pulley", movepos))

    def do_homing_move(self, movepos, **kwargs):
        self.mmu.calls.append(("pulley_home", movepos))
        if not self.mmu.jammed:
            self.mmu.finda = False


@pytest.fixture(autouse=True)
def no_klipper_managers(monkeypatch):
    """Replace the context managers that need a running Klipper."""
    for name in (
        "ExtruderSynchronizer",
        "FilamentSwitchSensorManager",
        "FilamentMotionSensorManager",
    ):
        monkeypatch.setattr(
            mmu_module, name, lambda *args, **kwargs: contextlib.nullcontext()
        )


def make_mmu(position=PRE_GEARS, finda=True, switch=True) -> MMU:
    """Build a bare MMU3 with gate 1 loaded, the switch sensor never clears."""
    mmu = object.__new__(MMU)
    mmu.calls = []
    mmu.finda = finda
    mmu.switch = switch
    mmu.jammed = False
    mmu.printer = types.SimpleNamespace(
        command_error=CommandError, lookup_object=lambda name, default=None: default
    )
    mmu.toolhead = types.SimpleNamespace(wait_moves=lambda: None)
    mmu.reactor = None
    mmu.filament_switch_sensor = None
    mmu.filament_motion_sensor = None
    mmu.filament_tracker = types.SimpleNamespace(
        track=lambda *args, **kwargs: contextlib.nullcontext()
    )
    mmu.pulley_stepper = FakePulley(mmu)
    mmu.gcode = types.SimpleNamespace(
        run_script_from_command=lambda script: mmu.calls.append(("gcode", script))
    )
    mmu.is_enabled = True
    mmu.is_paused = False
    mmu.is_homed = False
    mmu.debug = False
    mmu.ttg_map = list(range(5))
    mmu.selected_tool = None
    mmu.filament_pos = FilamentPos.LOADED
    mmu.current_gate = 1
    mmu.loaded_gate = 1
    mmu.current_operation = None
    mmu.pending_operation = None
    mmu.tip_formed = True
    mmu.enable_no_selector_mode = False
    mmu.filament_switch_sensor_position = position
    mmu.unload_retry = 3
    mmu.tool_change_retry = 5
    mmu.hotend_unload_length = 55
    mmu.hotend_unload_speed = 20
    mmu.bowden_unload_length = 600
    mmu.bowden_unload_speed = 100
    mmu.bowden_unload_accel = 100
    mmu.finda_unload_length = 12
    mmu.finda_unload_speed = 20
    mmu.finda_unload_accel = 50
    mmu.finda_unload_retry = 2
    mmu.messages = []
    mmu.display_status_msg = mmu.messages.append
    mmu.respond_info = mmu.messages.append
    mmu.respond_debug = lambda msg: None
    mmu.set_action = lambda action: None
    mmu.validate_extruder_is_hot_enough = lambda: True
    mmu.is_filament_in_finda = lambda: mmu.finda
    mmu.is_filament_in_switch_sensor = lambda: mmu.switch
    return mmu


def names(mmu: MMU) -> list:
    """The kinds of the moves, in order."""
    return [call[0] for call in mmu.calls]


def test_stuck_sensor_stops_the_unload_once_finda_is_empty() -> None:
    mmu = make_mmu()
    with pytest.raises(CommandError, match=ERROR):
        mmu.unload_gate()
    # one retract, the pull to FINDA, and the filament parked out of the
    # selector. No retries.
    assert names(mmu) == ["gcode", "pulley_home", "pulley"]
    assert mmu.calls[-1] == ("pulley", -12)
    assert mmu.filament_pos is FilamentPos.UNLOADED
    assert mmu.loaded_gate is None


@pytest.mark.parametrize("loaded_gate", [1, None])
def test_unload_with_finda_already_empty_moves_nothing(loaded_gate) -> None:
    mmu = make_mmu(finda=False)
    mmu.loaded_gate = loaded_gate
    with pytest.raises(CommandError, match=ERROR):
        mmu.unload_gate()
    assert mmu.calls == []


def test_load_with_finda_empty_moves_nothing() -> None:
    mmu = make_mmu(finda=False)
    mmu.filament_pos = FilamentPos.AT_EXTRUDER
    with pytest.raises(CommandError, match=ERROR):
        mmu.load_gate(2)
    assert mmu.calls == []


def test_homing_with_finda_empty_moves_nothing_and_is_not_homed() -> None:
    mmu = make_mmu(finda=False)
    with pytest.raises(CommandError, match=ERROR):
        mmu.home_mmu()
    assert mmu.calls == []
    assert mmu.is_homed is False


def test_filament_stuck_in_the_extruder_is_still_retried() -> None:
    mmu = make_mmu()
    mmu.jammed = True
    assert mmu.unload_gate() is False
    assert names(mmu) == ["gcode", "pulley_home", "gcode", "gcode", "gcode"]
    assert "Filament stuck in extruder, cannot retract to FINDA!" in mmu.messages


@pytest.mark.parametrize("position", [PRE_GEARS, ON_GEARS])
@pytest.mark.parametrize("clears_after", [1, 3])
def test_retries_stop_when_finda_clears(position, clears_after) -> None:
    mmu = make_mmu(position)
    mmu.jammed = True
    retries = []

    def retry() -> bool:
        retries.append(1)
        mmu.finda = len(retries) < clears_after
        return True

    mmu.retry_unload_filament_from_hotend = retry
    with pytest.raises(CommandError, match=ERROR):
        mmu.unload_gate()
    assert len(retries) == clears_after
    assert mmu.calls[-1] == ("pulley", -12)


def test_working_sensor_unloads() -> None:
    mmu = make_mmu()
    home = mmu.pulley_stepper.do_homing_move

    def do_homing_move(movepos, **kwargs):
        home(movepos, **kwargs)
        mmu.switch = False

    mmu.pulley_stepper.do_homing_move = do_homing_move
    assert mmu.unload_gate() is True
    assert names(mmu) == ["gcode", "pulley_home", "pulley"]
    assert mmu.filament_pos is FilamentPos.UNLOADED


def test_no_selector_mode_has_no_finda_to_compare_with() -> None:
    mmu = make_mmu(finda=False)
    mmu.enable_no_selector_mode = True
    mmu.check_filament_within_reach()


def test_tool_change_is_not_retried_and_the_prompt_shows_the_reason() -> None:
    mmu = make_mmu()
    mmu.is_printer_printing = lambda: True
    prompts = []
    mmu.show_recovery_prompt = lambda: prompts.append(mmu.pending_operation.describe())

    def pause() -> None:
        mmu.is_paused = True

    mmu.pause = pause
    # cmd_tx without the stats and stepper decorators
    tool_change = auto_pause(MMU.cmd_tx.__wrapped__.__wrapped__.__wrapped__.__wrapped__)
    mmu.current_operation = Operation(OperationKind.TOOL_CHANGE, 1, 2, 1, 2)
    assert tool_change(mmu, None, tool_id=2) is False
    assert names(mmu) == ["gcode", "pulley_home", "pulley"]
    assert mmu.is_paused is True
    assert len(prompts) == 1
    assert ERROR in prompts[0]


def test_retry_keeps_the_operation_until_the_sensor_is_fixed() -> None:
    mmu = make_mmu(finda=False)
    operation = Operation(OperationKind.TOOL_CHANGE, 1, 2, 1, 2)
    mmu.pending_operation = operation
    mmu.is_paused = True
    # still stuck, RESUME_MMU reports it and doesn't resume
    assert mmu.resume() is False
    assert mmu.is_paused is True
    assert mmu.pending_operation is operation
    assert ERROR in operation.error
    assert mmu.calls == []

    # fixed, the new tool is loaded
    mmu.switch = False
    loaded = []

    def load_gate(gate: int) -> bool:
        loaded.append(gate)
        return True

    mmu.load_gate = load_gate
    assert mmu.retry_pending_operation() is True
    assert loaded == [2]
    assert mmu.is_paused is False
    assert mmu.pending_operation is None


@pytest.mark.parametrize(
    "command",
    ["cmd_tx", "cmd_load_gate", "cmd_unload_gate", "cmd_home_mmu", "cmd_m702"],
)
def test_disabled_mmu_ignores_filament_fed_by_hand(command) -> None:
    mmu = make_mmu(finda=False)
    mmu.is_enabled = False
    assert getattr(mmu, command)(None) is False
    assert mmu.messages == ["MMU is not enabled!"]
    assert mmu.calls == []
    assert mmu.is_paused is False


@pytest.mark.parametrize("is_enabled", [True, False])
def test_unlock_before_homing_only_moves_the_idler(is_enabled) -> None:
    mmu = make_mmu(finda=False)
    mmu.is_enabled = is_enabled
    mmu.is_paused = True
    moves = []
    mmu.idler_stepper = types.SimpleNamespace(
        do_set_position=lambda position: None,
        do_move=lambda movepos, *args, **kwargs: moves.append(movepos),
        do_homing_move=lambda **kwargs: moves.append("home"),
    )
    mmu.idler_homing_move_lengths = [-10, 2, -5]
    mmu.idler_homing_speed = mmu.idler_homing_accel = 100
    mmu.idler_speed = mmu.idler_accel = 100
    mmu.idler_positions = [1, 2, 3, 4, 5, 99]
    assert mmu.unlock() is True
    assert moves == ["home", 2, "home", 99]
    assert mmu.calls == []
    assert mmu.is_paused is False
    assert mmu.current_gate is None
