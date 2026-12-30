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
## 2. Solution Architecture

The prototype follows a modular **Acquire → Validate & Filter → Control (FSM & Safety) → Communicate & Log** pipeline backed by an explicit configuration contract (`ControllerConfig` in `src/controller.py`).


                      ┌──────────────────────────────────┐
                      │  ControllerConfig (Thresholds)   │
                      │ Physical Limits, Alerts & Faults │
                      └──────────────────────────────────┘
                                       │ defines rules for
                                       ▼
┌────────────────────┐    ┌──────────────────────────┐    ┌──────────────────────────┐
│   src/sensors.py   │ ─▶ │    src/controller.py     │ ─▶ │   Actuators & History    │
│ • Temp & Vibration │    │ Validate & Control:      │    │ • Motor, Fan & Alarm     │
│ • Periodic (main)  │    │ • Physical range check   │    │ • Emergency Stop Relay   │
│ • Demo / CSV mode  │    │ • Moving average (N = 3) │    │ • Event history log      │
└────────────────────┘    │ • FSM & SAFE_STATE latch │    └──────────────────────────┘
                          └──────────────────────────┘                 │
                                       │                               ▼
                                       │                  ┌──────────────────────────┐
                                       └────────────────▶ │   src/communication.py   │
                                                          │ • MQTT Broker (QoS 1)    │
                                                          │ • Simulated Fallback     │
                                                          │ • sample_output.json     │
                                                          └──────────────────────────┘

### Repository Structure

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


# Technologies used

# Installation instructions

# Run instructions

# Sample results

# Tests performed

# Known limitations

# AI tools used and what you used each one for
