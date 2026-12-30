# Technical-Assessment for IoT

# Problem description
A manufacturing plant requires a reliable connected IoT controller to monitor and protect an industrial machine in real time. Unchecked overheating, excessive mechanical vibration, or faulty sensor signals can cause equipment damage, unplanned downtime, and safety hazards.

This prototype simulates an industrial edge monitoring device that:
- Periodically acquires **temperature (°C)** and **vibration (mm/s RMS)** sensor readings.
- Validates incoming data against physical sensor limits and filters short-term signal noise.
- Evaluates deterministic state transitions (`NORMAL`, `ALERT`, `FAULT`, and latched `SAFE_STATE`).
- Drives safety and cooling actuators automatically when thresholds or sensor faults occur.
- Publishes structured telemetry and alerts over **MQTT** (with local fallback) and maintains an auditable event history.
- Supports replaying plant production data (`examples/SampleData1.csv`) to validate data quality and calculate machine-level alarms.

# Solution architecture

# Technologies used

# Installation instructions

# Run instructions

# Sample results

# Tests performed

# Known limitations

# AI tools used and what you used each one for
