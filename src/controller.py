"""Signal filtering, finite state machine control, safety interlock, and event history."""

from collections import deque
from dataclasses import asdict, dataclass
from enum import Enum
from typing import Any, Optional

from src.sensors import (
    SensorReading,
    TEMP_PHYSICAL_MAX_C,
    TEMP_PHYSICAL_MIN_C,
    VIB_PHYSICAL_MAX_MM_S,
    VIB_PHYSICAL_MIN_MM_S,
)


class SystemState(str, Enum):
    """Operational and safety states of the industrial device."""

    NORMAL = "NORMAL"
    ALERT = "ALERT"
    FAULT = "FAULT"
    SAFE_STATE = "SAFE_STATE"


@dataclass(frozen=True)
class ControllerConfig:
    """Configurable thresholds and signal-processing parameters."""

    temp_alert_c: float = 75.0
    temp_fault_c: float = 95.0
    vib_alert_mm_s: float = 4.5
    vib_fault_mm_s: float = 8.0
    filter_window_size: int = 3
    max_consecutive_invalid: int = 3


@dataclass
class ActuatorState:
    """Outputs controlled by the industrial controller."""

    motor_enabled: bool = True
    cooling_fan_pct: int = 30
    alarm_active: bool = False
    emergency_stop: bool = False


class IndustrialController:
    """Processes sensor data, manages state transitions, and enforces a latched safe state."""

    def __init__(self, config: Optional[ControllerConfig] = None) -> None:
        self.config = config or ControllerConfig()
        self.state: SystemState = SystemState.NORMAL
        self.actuators: ActuatorState = ActuatorState()

        self._temp_window: deque[float] = deque(maxlen=self.config.filter_window_size)
        self._vib_window: deque[float] = deque(maxlen=self.config.filter_window_size)
        self._consecutive_invalid: int = 0
        self.event_history: list[dict[str, Any]] = []

    def process_reading(self, reading: SensorReading) -> dict[str, Any]:
        """Validate, filter, evaluate control rules, and return a telemetry record."""
        alerts: list[str] = []

        # Step 1: Validate physical sensor bounds
        if not self._is_within_physical_range(reading):
            self._consecutive_invalid += 1
            reason = (
                f"Out-of-range raw reading discarded "
                f"(temp={reading.temperature_c} C, vib={reading.vibration_mm_s} mm/s; "
                f"streak={self._consecutive_invalid}/{self.config.max_consecutive_invalid})"
            )
            alerts.append(reason)
            self._record_event(reading.timestamp, "OUT_OF_RANGE", reason)

            if (
                self.state != SystemState.SAFE_STATE
                and self._consecutive_invalid >= self.config.max_consecutive_invalid
            ):
                fault_reason = (
                    f"Sensor fault: {self._consecutive_invalid} consecutive invalid readings"
                )
                alerts.append(fault_reason)
                self._trigger_fault_and_safe_state(reading.timestamp, fault_reason)

            return self._build_telemetry(
                reading=reading,
                reading_valid=False,
                alerts=alerts,
            )

        # Valid sample: reset invalid counter and update moving-average buffers
        self._consecutive_invalid = 0
        self._temp_window.append(reading.temperature_c)
        self._vib_window.append(reading.vibration_mm_s)

        filtered_temp = self.filtered_temperature
        filtered_vib = self.filtered_vibration

        # Step 2: If latched in SAFE_STATE, hold actuators safe until manual reset
        if self.state == SystemState.SAFE_STATE:
            alerts.append("System latched in SAFE_STATE; awaiting manual reset")
            return self._build_telemetry(
                reading=reading,
                reading_valid=True,
                alerts=alerts,
            )

        # Step 3: Evaluate fault conditions (highest priority)
        fault_reasons = self._check_fault_thresholds(filtered_temp, filtered_vib)
        if fault_reasons:
            combined_reason = "; ".join(fault_reasons)
            alerts.append(f"FAULT: {combined_reason}")
            self._trigger_fault_and_safe_state(reading.timestamp, combined_reason)
            return self._build_telemetry(
                reading=reading,
                reading_valid=True,
                alerts=alerts,
            )

        # Step 4: Evaluate alert conditions
        alert_reasons = self._check_alert_thresholds(filtered_temp, filtered_vib)
        if alert_reasons:
            combined_reason = "; ".join(alert_reasons)
            alerts.append(f"ALERT: {combined_reason}")
            if self.state != SystemState.ALERT:
                self._transition_state(reading.timestamp, SystemState.ALERT, combined_reason)
            else:
                self._record_event(reading.timestamp, "ALERT_ACTIVE", combined_reason)
            self._apply_alert_actuators()
            return self._build_telemetry(
                reading=reading,
                reading_valid=True,
                alerts=alerts,
            )

        # Step 5: Nominal operating state
        if self.state != SystemState.NORMAL:
            self._transition_state(
                reading.timestamp,
                SystemState.NORMAL,
                "Filtered readings returned within nominal thresholds",
            )
        self._apply_normal_actuators()

        return self._build_telemetry(
            reading=reading,
            reading_valid=True,
            alerts=alerts,
        )

    def manual_reset(self, verification_reading: SensorReading) -> bool:
        """
        Clear SAFE_STATE latch only after operator intervention verifies a healthy reading.

        Returns True if the system successfully returned to NORMAL, False otherwise.
        """
        if self.state != SystemState.SAFE_STATE:
            return False

        if not self._is_within_physical_range(verification_reading):
            self._record_event(
                verification_reading.timestamp,
                "RESET_DENIED",
                "Verification reading is outside physical sensor range",
            )
            return False

        temp_ok = verification_reading.temperature_c < self.config.temp_alert_c
        vib_ok = verification_reading.vibration_mm_s < self.config.vib_alert_mm_s

        if not (temp_ok and vib_ok):
            self._record_event(
                verification_reading.timestamp,
                "RESET_DENIED",
                (
                    f"Unsafe conditions persist "
                    f"(temp={verification_reading.temperature_c} C, "
                    f"vib={verification_reading.vibration_mm_s} mm/s)"
                ),
            )
            return False

        # Clear stale pre-fault samples so old spikes do not re-trigger immediately
        self._temp_window.clear()
        self._vib_window.clear()
        self._temp_window.append(verification_reading.temperature_c)
        self._vib_window.append(verification_reading.vibration_mm_s)
        self._consecutive_invalid = 0

        self._transition_state(
            verification_reading.timestamp,
            SystemState.NORMAL,
            "Operator manual reset succeeded with healthy verification reading",
        )
        self._apply_normal_actuators()
        return True

    @property
    def filtered_temperature(self) -> Optional[float]:
        """Current moving-average temperature in Celsius."""
        if not self._temp_window:
            return None
        return round(sum(self._temp_window) / len(self._temp_window), 2)

    @property
    def filtered_vibration(self) -> Optional[float]:
        """Current moving-average vibration in mm/s RMS."""
        if not self._vib_window:
            return None
        return round(sum(self._vib_window) / len(self._vib_window), 2)

    @staticmethod
    def _is_within_physical_range(reading: SensorReading) -> bool:
        temp_valid = TEMP_PHYSICAL_MIN_C <= reading.temperature_c <= TEMP_PHYSICAL_MAX_C
        vib_valid = VIB_PHYSICAL_MIN_MM_S <= reading.vibration_mm_s <= VIB_PHYSICAL_MAX_MM_S
        return temp_valid and vib_valid

    def _check_fault_thresholds(
        self, temp: Optional[float], vib: Optional[float]
    ) -> list[str]:
        reasons: list[str] = []
        if temp is not None and temp >= self.config.temp_fault_c:
            reasons.append(f"Temperature {temp} C >= fault limit {self.config.temp_fault_c} C")
        if vib is not None and vib >= self.config.vib_fault_mm_s:
            reasons.append(f"Vibration {vib} mm/s >= fault limit {self.config.vib_fault_mm_s} mm/s")
        return reasons

    def _check_alert_thresholds(
        self, temp: Optional[float], vib: Optional[float]
    ) -> list[str]:
        reasons: list[str] = []
        if temp is not None and temp >= self.config.temp_alert_c:
            reasons.append(f"Temperature {temp} C >= alert limit {self.config.temp_alert_c} C")
        if vib is not None and vib >= self.config.vib_alert_mm_s:
            reasons.append(f"Vibration {vib} mm/s >= alert limit {self.config.vib_alert_mm_s} mm/s")
        return reasons

    def _trigger_fault_and_safe_state(self, timestamp: str, reason: str) -> None:
        self._transition_state(timestamp, SystemState.FAULT, reason)
        self._apply_safe_state_actuators()
        self._transition_state(
            timestamp,
            SystemState.SAFE_STATE,
            "Emergency stop engaged; motor disabled and cooling set to 100%",
        )

    def _transition_state(self, timestamp: str, new_state: SystemState, reason: str) -> None:
        previous_state = self.state
        self.state = new_state
        self._record_event(
            timestamp,
            "STATE_TRANSITION",
            reason,
            extra={"from_state": previous_state.value, "to_state": new_state.value},
        )

    def _record_event(
        self,
        timestamp: str,
        event_type: str,
        message: str,
        extra: Optional[dict[str, Any]] = None,
    ) -> None:
        entry: dict[str, Any] = {
            "timestamp": timestamp,
            "event_type": event_type,
            "message": message,
        }
        if extra:
            entry.update(extra)
        self.event_history.append(entry)

    def _apply_normal_actuators(self) -> None:
        self.actuators = ActuatorState(
            motor_enabled=True,
            cooling_fan_pct=30,
            alarm_active=False,
            emergency_stop=False,
        )

    def _apply_alert_actuators(self) -> None:
        self.actuators = ActuatorState(
            motor_enabled=True,
            cooling_fan_pct=80,
            alarm_active=True,
            emergency_stop=False,
        )

    def _apply_safe_state_actuators(self) -> None:
        self.actuators = ActuatorState(
            motor_enabled=False,
            cooling_fan_pct=100,
            alarm_active=True,
            emergency_stop=True,
        )

    def _build_telemetry(
        self,
        reading: SensorReading,
        reading_valid: bool,
        alerts: list[str],
    ) -> dict[str, Any]:
        return {
            "timestamp": reading.timestamp,
            "state": self.state.value,
            "reading_valid": reading_valid,
            "raw": {
                "temperature_c": reading.temperature_c,
                "vibration_mm_s": reading.vibration_mm_s,
            },
            "filtered": {
                "temperature_c": self.filtered_temperature,
                "vibration_mm_s": self.filtered_vibration,
            },
            "actuators": asdict(self.actuators),
            "alerts": alerts,
        }
