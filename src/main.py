"""Main entry point for the simulated industrial IoT monitoring prototype."""

import argparse
import logging
import time
from typing import Optional

from src.communication import TelemetryPublisher
from src.controller import ControllerConfig, IndustrialController
from src.sensors import SimulatedSensorArray


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(
        description="Industrial IoT temperature and vibration monitoring prototype."
    )
    parser.add_argument(
        "--interval",
        type=float,
        default=1.0,
        help="Sampling interval in seconds (default: 1.0).",
    )
    parser.add_argument(
        "--cycles",
        type=int,
        default=10,
        help="Number of polling cycles to run; 0 runs indefinitely (default: 10).",
    )
    parser.add_argument(
        "--scenario",
        choices=["demo", "random"],
        default="demo",
        help="Sensor simulation mode (default: demo).",
    )
    parser.add_argument(
        "--mode",
        choices=["simulated", "mqtt"],
        default="simulated",
        help="Communication mode (default: simulated).",
    )
    parser.add_argument(
        "--broker",
        default="localhost",
        help="MQTT broker hostname (default: localhost).",
    )
    parser.add_argument(
        "--port",
        type=int,
        default=1883,
        help="MQTT broker port (default: 1883).",
    )
    parser.add_argument(
        "--output",
        default=None,
        help="Optional path to save JSON telemetry and event history.",
    )
    return parser.parse_args()


def run_monitoring_loop(
    interval_s: float,
    cycles: int,
    scenario: str,
    comm_mode: str,
    broker: str,
    port: int,
    output_path: Optional[str],
) -> None:
    """Execute periodic sensor acquisition, control evaluation, and publishing."""
    sensors = SimulatedSensorArray(scenario=scenario)
    controller = IndustrialController(config=ControllerConfig())
    publisher = TelemetryPublisher(
        mode=comm_mode,
        broker_host=broker,
        broker_port=port,
    )

    telemetry_log = []
    cycle = 0

    try:
        while cycles == 0 or cycle < cycles:
            cycle += 1
            reading = sensors.read()
            telemetry = controller.process_reading(reading)
            telemetry_log.append(telemetry)
            publisher.publish_telemetry(telemetry)

            if cycles == 0 or cycle < cycles:
                time.sleep(interval_s)
    except KeyboardInterrupt:
        logging.info("Monitoring loop stopped by user.")
    finally:
        if output_path:
            publisher.save_session_report(
                output_path=output_path,
                telemetry_log=telemetry_log,
                event_history=controller.event_history,
            )
        publisher.close()

        logging.info(
            "Session finished after %d cycles. Final state: %s | Events recorded: %d",
            cycle,
            controller.state.value,
            len(controller.event_history),
        )


def main() -> None:
    logging.basicConfig(
        level=logging.INFO,
        format="%(asctime)s | %(levelname)-7s | %(message)s",
    )
    args = parse_args()
    run_monitoring_loop(
        interval_s=args.interval,
        cycles=args.cycles,
        scenario=args.scenario,
        comm_mode=args.mode,
        broker=args.broker,
        port=args.port,
        output_path=args.output,
    )


if __name__ == "__main__":
    main()
