"""Simulated industrial sensor module for temperature and vibration monitoring."""

from dataclasses import dataclass
from datetime import datetime, timezone
import random
from typing import Optional

# Physical measurement limits of the simulated hardware sensors.
# Values outside these bounds indicate a faulty sensor, loose wire, or ADC saturation.
TEMP_PHYSICAL_MIN_C = -40.0
TEMP_PHYSICAL_MAX_C = 200.0
VIB_PHYSICAL_MIN_MM_S = 0.0
VIB_PHYSICAL_MAX_MM_S = 100.0


@dataclass(frozen=True)
class SensorReading:
    """Single timestamped snapshot from the temperature and vibration sensors."""

    timestamp: str
    temperature_c: float
    vibration_mm_s: float


class SimulatedSensorArray:
    """Generates simulated industrial motor temperature (C) and vibration (mm/s RMS)."""

    # Scripted sequence designed to demonstrate every system state and safety rule:
    # 1-3: Normal | 4: Sensor glitch (>200 C) | 5: Ramp | 6-7: Alert | 8: Fault -> Safe State | 9-10: Latch check
    _DEMO_SEQUENCE = [
        (52.0, 1.8),
        (55.0, 2.1),
        (58.0, 2.4),
        (245.0, 2.5),  # Physically impossible spike (discarded by validation)
        (82.0, 3.8),
        (88.0, 5.2),
        (92.0, 6.0),
        (105.0, 9.2),
        (60.0, 1.5),   # Conditions cool down, but SAFE_STATE must remain latched
        (50.0, 1.2),
    ]

    def __init__(self, scenario: str = "demo", seed: Optional[int] = None) -> None:
        if scenario not in {"demo", "random"}:
            raise ValueError(f"Unsupported scenario '{scenario}'. Use 'demo' or 'random'.")
        self.scenario = scenario
        self._rng = random.Random(seed)
        self._step = 0

    def read(self) -> SensorReading:
        """Read one sample from both sensors."""
        timestamp = datetime.now(timezone.utc).isoformat(timespec="seconds")

        if self.scenario == "demo":
            idx = min(self._step, len(self._DEMO_SEQUENCE) - 1)
            temp_c, vib_mm_s = self._DEMO_SEQUENCE[idx]
            self._step += 1
        else:
            temp_c, vib_mm_s = self._generate_random_sample()

        return SensorReading(
            timestamp=timestamp,
            temperature_c=round(temp_c, 2),
            vibration_mm_s=round(vib_mm_s, 2),
        )

    def _generate_random_sample(self) -> tuple[float, float]:
        """Generate realistic baseline readings with occasional alerts, faults, or glitches."""
        roll = self._rng.random()

        if roll < 0.05:
            # 5% chance of sensor wiring fault / out-of-range spike
            return self._rng.choice([(-99.0, 2.0), (250.0, 2.2), (55.0, -5.0)])
        if roll < 0.12:
            # 7% chance of critical overheating or severe mechanical vibration
            return self._rng.uniform(96.0, 115.0), self._rng.uniform(8.2, 12.0)
        if roll < 0.30:
            # 18% chance of elevated operating stress (alert range)
            return self._rng.uniform(76.0, 92.0), self._rng.uniform(4.6, 7.5)

        # 70% nominal operating band
        return self._rng.uniform(48.0, 68.0), self._rng.uniform(1.2, 3.5)
