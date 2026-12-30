# Technical-Assessment for IoT

# Problem description
A manufacturing plant requires a reliable connected IoT controller to monitor and protect an industrial machine in real time. Unchecked overheating, excessive mechanical vibration, or faulty sensor signals can cause equipment damage, unplanned downtime, and safety hazards.

This prototype addresses those challenges by implementing a deterministic local control pipeline that:
1. Periodically acquires **temperature (°C)** and **vibration (mm/s RMS)** sensor readings.
2. Validates readings against physical sensor limits and smooths valid data with a moving-average filter.
3. Evaluates clear state-machine rules (`NORMAL`, `ALERT`, `FAULT`, `SAFE_STATE`) and drives simulated actuators (motor relay, cooling fan, alarm, emergency stop).
4. Automatically enters and latches a **Safe State** when a critical threshold or consecutive sensor failure occurs.
5. Publishes structured **JSON** telemetry and alerts via MQTT (with safe local fallback) and retains a complete event history.

In addition to real-time dual-sensor simulation, the alarm logic was validated against a 2,500-record historical plant dataset (`examples/SampleData1.csv`) to evaluate threshold calibration and anomaly detection under realistic operating conditions.

# Solution architecture
The repository follows a modular, single-responsibility design so sensing, control logic, and communication remain cleanly decoupled:

```text
hardware-technical-assessment/
├── README.md
├── requirements.txt
├── src/
│   ├── main.py            # Periodic acquisition loop & CLI entry point
│   ├── sensors.py         # Temperature & vibration sensor simulation
│   ├── controller.py      # Range validation, moving-average filter, FSM & latched safe state
│   └── communication.py   # JSON telemetry publisher (MQTT with local simulated fallback)
├── tests/
│   └── test_controller.py # Automated unit tests for transitions, filtering & safety
├── docs/
│   └── architecture.md    # System data-flow diagram, state diagram & design decisions
└── examples/
    ├── sample_output.json # Captured 10-cycle JSON telemetry & event log
    └── SampleData1.csv    # Plant dataset used for alarm & anomaly validation
```

### Control & Safety State Logic

| State | Entry Condition | Motor Relay | Cooling Fan | Alarm | Emergency Stop |
| :--- | :--- | :---: | :---: | :---: | :---: |
| **`NORMAL`** | Filtered Temp `< 75.0 °C` **and** Vib `< 4.5 mm/s` | Enabled | 30% | Off | Off |
| **`ALERT`** | Filtered Temp `>= 75.0 °C` **or** Vib `>= 4.5 mm/s` | Enabled | 80% | On | Off |
| **`FAULT`** | Filtered Temp `>= 95.0 °C` **or** Vib `>= 8.0 mm/s` **or** 3 consecutive invalid readings | Transitions immediately to `SAFE_STATE` | — | On | — |
| **`SAFE_STATE`** | Triggered automatically by any `FAULT`; **latched** until explicit `manual_reset()` with a healthy reading | **Disabled** | **100%** | **On** | **Engaged** |

Full architecture and state-transition diagrams are available in [`docs/architecture.md`](docs/architecture.md).

# Technologies used

# Installation instructions

# Run instructions

# Sample results

# Tests performed

# Known limitations

# AI tools used and what you used each one for
