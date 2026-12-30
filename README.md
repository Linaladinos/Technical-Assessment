# Technical-Assessment for IoT

# 1. Problem description
A manufacturing plant requires a reliable connected IoT controller to monitor and protect an industrial machine in real time. Unchecked overheating, excessive mechanical vibration, or faulty sensor signals can cause equipment damage, unplanned downtime, and safety hazards.

This prototype addresses those challenges by implementing a deterministic local control pipeline that:
1. Periodically acquires **temperature (°C)** and **vibration (mm/s RMS)** sensor readings.
2. Validates readings against physical sensor limits and smooths valid data with a moving-average filter.
3. Evaluates clear state-machine rules (`NORMAL`, `ALERT`, `FAULT`, `SAFE_STATE`) and drives simulated actuators (motor relay, cooling fan, alarm, emergency stop).
4. Automatically enters and latches a **Safe State** when a critical threshold or consecutive sensor failure occurs.
5. Publishes structured **JSON** telemetry and alerts via MQTT (with safe local fallback) and retains a complete event history.

In addition to real-time dual-sensor simulation, the alarm logic was validated against a 2,500-record historical plant dataset (`examples/SampleData1.csv`) to evaluate threshold calibration and anomaly detection under realistic operating conditions.

## 2. Solution Architecture

The prototype follows a modular **Acquire → Validate & Filter → Control (FSM & Safety) → Communicate & Log** pipeline backed by an explicit configuration contract (`ControllerConfig` in `src/controller.py`).

```text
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
```
### Repository Structure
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

### Signal Validation & Safety Policy (Fail-Safe Pattern)

- **Physical Range Validation (`OUT_OF_RANGE` → discard & count streak):** Raw sensor samples outside hardware transducer limits (`-40.0` to `200.0 °C` for temperature; `0.0` to `100.0 mm/s` for vibration) or malformed telemetry packets (missing fields, invalid timestamps, duplicate records, or negative counters when replaying `SampleData1.csv`) are rejected before entering the filter buffer and logged as `OUT_OF_RANGE`. Reaching `3` consecutive invalid samples triggers a hardware sensor `FAULT`.
- **Noise Filtering (`Moving Average, N = 3`):** Validated readings are smoothed across a 3-sample sliding window to suppress single-cycle transients and avoid false `ALERT` chatter, while keeping critical over-temperature spikes immediately detectable.
- **Finite State Machine (`NORMAL` → `ALERT` → `FAULT` → `SAFE_STATE`):**
  - `NORMAL`: Filtered temperature `< 75.0 °C` and vibration `< 4.5 mm/s` (`motor_enabled = True`, `cooling_fan_pct = 30`, `alarm_active = False`).
  - `ALERT`: Filtered temperature `>= 75.0 °C` or vibration `>= 4.5 mm/s` (`motor_enabled = True`, `cooling_fan_pct = 80`, `alarm_active = True`).
  - `FAULT`: Filtered temperature `>= 95.0 °C`, vibration `>= 8.0 mm/s`, or `3` consecutive invalid readings—transitions immediately into `SAFE_STATE`.
- **Latched Safe State & Operator Reset (`SAFE_STATE`):** Engaging `SAFE_STATE` immediately cuts motor power (`motor_enabled = False`), activates `emergency_stop = True`, and forces `cooling_fan_pct = 100`. The state remains latched even if readings drop back within nominal limits until an operator calls `manual_reset()` with a verified healthy reading.
- **Fault-Tolerant Telemetry & Audit Trail:** `src/communication.py` publishes JSON payloads to `factory/line1/motor01/telemetry` and `factory/line1/motor01/alerts` over MQTT (`QoS 1`). If no broker is reachable, it falls back seamlessly to local structured logging and exports the full telemetry and `event_history` trace to `examples/sample_output.json` without interrupting local safety control.


# 3. Technologies used

- **Python 3.10+**: Core programming language (`argparse`, `collections`, `csv`, `dataclasses`, `datetime`, `enum`, `json`, `logging`, `random`, `time`).
- **JSON**: Standardized payload format for telemetry packets, alert messages, and saved session event logs.
- **GitHub & GitHub Pages**: Version control, structured commits, repository hosting, and public project page deployment.
- **`paho-mqtt` (`>=2.0.0`)**: Lightweight MQTT client for publishing device telemetry and alerts (with automatic fallback to simulated console/JSON output if no broker is running).
- **`pytest` (`>=8.0.0`)**: Automated unit testing framework.

# 4. Installation instructions

### Prerequisites
- Python 3.10 or higher
- Git

### Setup Steps 

1. Clone the repository:

   ```bash
   git clone [https://github.com/Linaladinos/Technical-Assessment.git](https://github.com/Linaladinos/Technical-Assessment.git)
   cd Technical-Assessment
   ```

2. Create and activate a virtual environment:

   ```bash
   python -m venv .venv
   ```

   - **Windows (PowerShell):**

     ```powershell
     .\.venv\Scripts\Activate.ps1
     ```

     *(If PowerShell blocks script execution, run `Set-ExecutionPolicy -Scope CurrentUser RemoteSigned` first, or invoke Python directly via `.\.venv\Scripts\python.exe`.)*

   - **macOS / Linux:**

     ```bash
     source .venv/bin/activate
     ```

3. Install dependencies:

   ```bash
   pip install -r requirements.txt
   ```
# 5. Run instructions
### 1. Run the 10-Cycle Deterministic Demo (Default)
Runs a scripted scenario that exercises `NORMAL` operation, an out-of-range hardware glitch (`245.0 °C`), transient smoothing, `ALERT`, `FAULT` → `SAFE_STATE`, and safe-state latching without requiring an external MQTT broker:

```bash
python -m src.main --scenario demo --cycles 10 --interval 0.5 --output examples/sample_output.json
```

### 2. Run Continuous Random Simulation
Simulates ongoing industrial operation with randomized baseline noise, alerts, faults, and occasional sensor glitches (press `Ctrl+C` to stop cleanly):

```bash
python -m src.main --scenario random --cycles 0 --interval 1.0
```

### 3. Publish to a Live MQTT Broker (Optional)
If a local or remote MQTT broker (such as Mosquitto) is available, enable live MQTT publishing on topics `factory/line1/motor01/telemetry` and `factory/line1/motor01/alerts`:

```bash
python -m src.main --mode mqtt --broker localhost --port 1883 --scenario demo
```

If the broker cannot be reached, the publisher logs a warning and automatically falls back to local simulated publishing so safety supervision is never interrupted.

# 6. Sample results
### A. Simulated Dual-Sensor Telemetry (`examples/sample_output.json`)

Running the 10-cycle demo produces a complete JSON trace demonstrating each stage of the pipeline:
- **Cycles 1–3 (`NORMAL`):** Motor enabled, fan at 30%, alarm inactive.
- **Cycle 4 (`OUT_OF_RANGE`):** Raw temperature spike (`245.0 °C`) exceeds the physical sensor ceiling (`200.0 °C`) and is discarded before reaching the moving-average buffer.
- **Cycle 5 (`NORMAL`):** A single elevated reading (`82.0 °C`) smooths to `65.0 °C`, avoiding a premature false alarm.
- **Cycles 6–7 (`ALERT`):** Filtered temperature rises to `76.0 °C` and `87.33 °C`; cooling fan increases to 80% and the alarm activates.
- **Cycle 8 (`FAULT` → `SAFE_STATE`):** Filtered temperature reaches `95.0 °C`; emergency stop engages, motor power cuts (`motor_enabled: false`), and cooling locks at 100%.
- **Cycles 9–10 (`SAFE_STATE` latched):** Even after readings drop to `50.0 °C`, the motor remains locked off until explicit operator reset.

Excerpt from `examples/sample_output.json` (Cycle 8 — Safe-State Activation):

```json
{
  "timestamp": "2026-01-01T12:00:08+00:00",
  "state": "SAFE_STATE",
  "reading_valid": true,
  "raw": { "temperature_c": 105.0, "vibration_mm_s": 9.2 },
  "filtered": { "temperature_c": 95.0, "vibration_mm_s": 6.8 },
  "actuators": {
    "motor_enabled": false,
    "cooling_fan_pct": 100,
    "alarm_active": true,
    "emergency_stop": true
  },
  "alerts": [
    "FAULT: Temperature 95.0 C >= fault limit 95.0 C"
  ]
}
```

### B. Validation Against Plant Dataset (`examples/SampleData1.csv`)

Replaying the 2,500 historical records across 8 machines (`MC-001`–`MC-008`, `2026-11-02` to `2026-11-07`) with plant-calibrated thresholds (clean fleet mean `44.87 °C`, alert `>= 53.5 °C`, critical fault `>= 60.0 °C` or `Downtime`) yielded:

| Metric | Observed Result |
| :--- | :--- |
| **Total records evaluated** | `2,500` across 8 machines (`MC-001`–`MC-008`) |
| **Sensor / telemetry anomalies caught** | `18` rows (`0.72%`): 4 missing cycle times, 3 missing temps, 2 missing machine IDs, 2 invalid timestamps, 2 negative cycle times (`-5.0 s`), 2 negative defect counts (`-1`), 1 duplicate packet, and 2 extreme `145.00 °C` spikes (`MC-001`, `MC-003`) |
| **Critical thermal faults (`>= 60.0 °C`)** | `5` events (`2` spikes at `145.00 °C` + `3` peaks of `60.00–62.28 °C` on `MC-008`) |
| **Unplanned `Downtime` faults** | `115` events (`MC-001` highest with 21) |
| **Quality `Rejected` alerts** | `167` cycles (`383` total valid defects; `MC-006` highest with 28 rejections) |
| **Filtered thermal alerts (`>= 53.5 °C`)** | `29` cycles (`25` concentrated on `MC-008`, whose baseline mean is `51.10 °C` vs. `38.45 °C` on `MC-001`) |

# 7. Tests performed
All automated unit tests reside in `tests/test_controller.py` and execute via `python -m pytest -v`.

| Test Case | Verified Behavior |
| :--- | :--- |
| `test_initial_state_is_normal` | Controller initializes in `NORMAL` with motor enabled and E-Stop off |
| `test_moving_average_smoothing_filters_transient_spike` | 3-sample moving average smooths a single-cycle spike and prevents false alerts |
| `test_out_of_range_reading_is_discarded_and_logged` | Physically impossible reading (`250.0 °C`) is rejected, logged as `OUT_OF_RANGE`, and excluded from filter buffers |
| `test_consecutive_invalid_readings_trigger_fault_and_safe_state` | 3 consecutive invalid samples trigger sensor `FAULT` → `SAFE_STATE` |
| `test_valid_reading_resets_consecutive_invalid_counter` | A valid reading resets the consecutive invalid fault streak |
| `test_transition_normal_to_alert_and_back_to_normal` | TemperatureCrossing `>= 75.0 °C` enters `ALERT` (fan 80%, alarm on) and recovers to `NORMAL` when cooled |
| `test_vibration_triggers_alert_and_fault_safe_state` | Vibration crossing `>= 4.5 mm/s` triggers `ALERT` and `>= 8.0 mm/s` triggers `SAFE_STATE` |
| `test_safe_state_is_latched_and_ignores_auto_recovery` | `FAULT` → `SAFE_STATE` transition is logged and subsequent normal readings do **not** auto-restart the motor |
| `test_manual_reset_requires_healthy_reading` | `manual_reset()` rejects unsafe or out-of-range readings and only restores `NORMAL` on a verified healthy reading |


# 8. Known limitations
- **Software-simulated hardware:** Sensor inputs and actuator relays are simulated in Python rather than wired to physical ADC/GPIO peripherals (e.g., ESP32 or PLC I/O).
- **No hysteresis deadband on `ALERT` → `NORMAL`:** Readings oscillating directly around `75.0 °C` or `4.5 mm/s` could cause rapid state chatter; production firmware should add a recovery deadband (e.g., clear `ALERT` below `72.0 °C`).
- **Moving-average lag on sudden single-cycle spikes:** Replaying `SampleData1.csv` showed that a 3-sample average can dilute an isolated single-cycle `145.00 °C` spike; production safety interlocks should always evaluate raw validated readings directly for critical `FAULT` limits while reserving smoothing for `ALERT` warnings.
- **Static fleet thresholds:** Analysis of `SampleData1.csv` revealed distinct thermal baselines per machine (`38.45 °C` on `MC-001` up to `51.10 °C` on `MC-008`), indicating that production deployments should use per-machine adaptive thresholds rather than one global limit.
- **Basic MQTT security & persistence:** MQTT connects over plain TCP (`1883`) without TLS or Last Will & Testament (LWT), and event history is stored in memory until exported to JSON at shutdown.

# 9. AI tools used and what you used each one for
In accordance with the assessment's AI transparency, understanding, and responsibility guidelines:

| AI Tool | Purpose |
| :--- | :--- |
| **Google Gemini** | Assisted in designing the modular repository structure, drafting initial Python modules (`sensors.py`, `controller.py`, `communication.py`, `main.py`), building Mermaid architecture diagrams, designing edge-case unit tests in `pytest`, and analyzing anomaly/alarm patterns in `SampleData1.csv`. Safety-latching logic, test cases, and output results were reviewed, executed, and verified by the author. |
