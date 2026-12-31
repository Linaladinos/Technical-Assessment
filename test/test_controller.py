"""Unit tests covering signal filtering, state transitions, and safe-state latching."""

from src.controller import ControllerConfig, IndustrialController, SystemState
from src.sensors import SensorReading


def make_reading(temp_c: float, vib_mm_s: float, step: int = 1) -> SensorReading:
    """Helper to create deterministic timestamped sensor readings."""
    return SensorReading(
        timestamp=f"2026-11-02T12:00:{step:02d}+00:00",
        temperature_c=temp_c,
        vibration_mm_s=vib_mm_s,
    )


def test_initial_state_is_normal():
    controller = IndustrialController()
    assert controller.state == SystemState.NORMAL
    assert controller.actuators.motor_enabled is True
    assert controller.actuators.emergency_stop is False


def test_moving_average_smoothing_filters_transient_spike():
    controller = IndustrialController(ControllerConfig(filter_window_size=3))

    controller.process_reading(make_reading(55.0, 2.0, step=1))
    controller.process_reading(make_reading(58.0, 2.4, step=2))
    # Single elevated sample (82.0 C) averages to 65.0 C -> stays NORMAL
    result = controller.process_reading(make_reading(82.0, 3.8, step=3))

    assert result["reading_valid"] is True
    assert result["filtered"]["temperature_c"] == 65.0
    assert result["filtered"]["vibration_mm_s"] == 2.73
    assert controller.state == SystemState.NORMAL


def test_out_of_range_reading_is_discarded_and_logged():
    controller = IndustrialController()
    controller.process_reading(make_reading(55.0, 2.0, step=1))

    # 250.0 C exceeds physical sensor max (200.0 C)
    result = controller.process_reading(make_reading(250.0, 2.1, step=2))

    assert result["reading_valid"] is False
    assert result["filtered"]["temperature_c"] == 55.0
    assert controller.state == SystemState.NORMAL
    assert any(e["event_type"] == "OUT_OF_RANGE" for e in controller.event_history)


def test_consecutive_invalid_readings_trigger_fault_and_safe_state():
    controller = IndustrialController(ControllerConfig(max_consecutive_invalid=3))

    controller.process_reading(make_reading(999.0, 2.0, step=1))
    assert controller.state == SystemState.NORMAL

    controller.process_reading(make_reading(-80.0, 2.0, step=2))
    assert controller.state == SystemState.NORMAL

    controller.process_reading(make_reading(55.0, -5.0, step=3))
    assert controller.state == SystemState.SAFE_STATE
    assert controller.actuators.motor_enabled is False
    assert controller.actuators.emergency_stop is True
    assert controller.actuators.cooling_fan_pct == 100


def test_valid_reading_resets_consecutive_invalid_counter():
    controller = IndustrialController(ControllerConfig(max_consecutive_invalid=3))

    controller.process_reading(make_reading(250.0, 2.0, step=1))
    controller.process_reading(make_reading(250.0, 2.0, step=2))
    # Valid reading interrupts the streak
    controller.process_reading(make_reading(55.0, 2.0, step=3))
    controller.process_reading(make_reading(250.0, 2.0, step=4))

    assert controller.state == SystemState.NORMAL


def test_transition_normal_to_alert_and_back_to_normal():
    controller = IndustrialController(ControllerConfig(filter_window_size=1))

    # Enter ALERT via temperature
    res_alert = controller.process_reading(make_reading(80.0, 2.0, step=1))
    assert controller.state == SystemState.ALERT
    assert controller.actuators.motor_enabled is True
    assert controller.actuators.cooling_fan_pct == 80
    assert controller.actuators.alarm_active is True
    assert len(res_alert["alerts"]) == 1

    # Return to NORMAL when temperature cools
    controller.process_reading(make_reading(60.0, 2.0, step=2))
    assert controller.state == SystemState.NORMAL
    assert controller.actuators.cooling_fan_pct == 30
    assert controller.actuators.alarm_active is False


def test_vibration_triggers_alert_and_fault_safe_state():
    controller = IndustrialController(ControllerConfig(filter_window_size=1))

    controller.process_reading(make_reading(55.0, 5.5, step=1))
    assert controller.state == SystemState.ALERT

    controller.process_reading(make_reading(55.0, 8.5, step=2))
    assert controller.state == SystemState.SAFE_STATE
    assert controller.actuators.motor_enabled is False
    assert controller.actuators.emergency_stop is True


def test_safe_state_is_latched_and_ignores_auto_recovery():
    controller = IndustrialController(ControllerConfig(filter_window_size=1))

    # Trigger FAULT -> SAFE_STATE via critical temperature
    controller.process_reading(make_reading(102.0, 2.0, step=1))
    assert controller.state == SystemState.SAFE_STATE

    # Verify FAULT was logged before SAFE_STATE
    transitions = [
        (e["from_state"], e["to_state"])
        for e in controller.event_history
        if e["event_type"] == "STATE_TRANSITION"
    ]
    assert ("NORMAL", "FAULT") in transitions
    assert ("FAULT", "SAFE_STATE") in transitions

    # Normal readings must NOT auto-restart the machine
    res = controller.process_reading(make_reading(50.0, 1.5, step=2))
    assert controller.state == SystemState.SAFE_STATE
    assert controller.actuators.motor_enabled is False
    assert any("latched" in alert.lower() for alert in res["alerts"])


def test_manual_reset_requires_healthy_reading():
    controller = IndustrialController(ControllerConfig(filter_window_size=1))
    controller.process_reading(make_reading(100.0, 2.0, step=1))
    assert controller.state == SystemState.SAFE_STATE

    # Attempt reset while temperature is still in ALERT band -> rejected
    assert controller.manual_reset(make_reading(78.0, 2.0, step=2)) is False
    assert controller.state == SystemState.SAFE_STATE

    # Attempt reset with out-of-range sensor reading -> rejected
    assert controller.manual_reset(make_reading(250.0, 2.0, step=3)) is False
    assert controller.state == SystemState.SAFE_STATE

    # Reset with verified healthy reading -> succeeds
    assert controller.manual_reset(make_reading(55.0, 1.8, step=4)) is True
    assert controller.state == SystemState.NORMAL
    assert controller.actuators.motor_enabled is True
    assert controller.actuators.emergency_stop is False
