"""MQTT telemetry publisher with automatic fallback to local simulated output."""

import json
import logging
from pathlib import Path
from typing import Any, Optional

try:
    import paho.mqtt.client as mqtt
except ImportError:  # Allows running simulated mode even without paho-mqtt installed
    mqtt = None

logger = logging.getLogger(__name__)


class TelemetryPublisher:
    """Publishes device telemetry and alerts via MQTT or local simulation."""

    def __init__(
        self,
        mode: str = "simulated",
        broker_host: str = "localhost",
        broker_port: int = 1883,
        topic_prefix: str = "factory/line1/motor01",
        client_id: str = "industrial-monitor-01",
    ) -> None:
        if mode not in {"simulated", "mqtt"}:
            raise ValueError(f"Unsupported mode '{mode}'. Use 'simulated' or 'mqtt'.")

        self.mode = mode
        self.broker_host = broker_host
        self.broker_port = broker_port
        self.telemetry_topic = f"{topic_prefix}/telemetry"
        self.alerts_topic = f"{topic_prefix}/alerts"
        self._client: Optional[Any] = None
        self._connected = False

        if self.mode == "mqtt":
            self._connect_mqtt(client_id)

    def _connect_mqtt(self, client_id: str) -> None:
        """Attempt to connect to an MQTT broker; fall back to simulated mode on failure."""
        if mqtt is None:
            logger.warning(
                "paho-mqtt is not installed. Falling back to simulated publishing."
            )
            self._connected = False
            return

        try:
            client = mqtt.Client(
                callback_api_version=mqtt.CallbackAPIVersion.VERSION2,
                client_id=client_id,
            )
            client.connect(self.broker_host, self.broker_port, keepalive=60)
            client.loop_start()
            self._client = client
            self._connected = True
            logger.info("Connected to MQTT broker at %s:%s", self.broker_host, self.broker_port)
        except OSError as exc:
            logger.warning(
                "MQTT broker unreachable at %s:%s (%s). Falling back to simulated publishing.",
                self.broker_host,
                self.broker_port,
                exc,
            )
            self._connected = False

    def publish_telemetry(self, payload: dict[str, Any]) -> None:
        """Publish sensor telemetry and, if present, separate alert messages."""
        serialized = json.dumps(payload)

        if self._connected and self._client is not None:
            self._client.publish(self.telemetry_topic, serialized, qos=1)
            if payload.get("alerts"):
                alert_payload = json.dumps(
                    {
                        "timestamp": payload["timestamp"],
                        "state": payload["state"],
                        "alerts": payload["alerts"],
                    }
                )
                self._client.publish(self.alerts_topic, alert_payload, qos=1)
        else:
            logger.info("[SIMULATED MQTT] %s -> %s", self.telemetry_topic, serialized)
            if payload.get("alerts"):
                logger.warning(
                    "[SIMULATED MQTT] %s -> %s",
                    self.alerts_topic,
                    json.dumps(payload["alerts"]),
                )

    def save_session_report(
        self,
        output_path: str,
        telemetry_log: list[dict[str, Any]],
        event_history: list[dict[str, Any]],
    ) -> None:
        """Persist telemetry snapshots and event history to a JSON file."""
        report = {
            "device_id": "motor01",
            "telemetry_topic": self.telemetry_topic,
            "total_cycles": len(telemetry_log),
            "telemetry": telemetry_log,
            "event_history": event_history,
        }
        path = Path(output_path)
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(json.dumps(report, indent=2), encoding="utf-8")
        logger.info("Saved session output to %s", path)

    def close(self) -> None:
        """Disconnect cleanly from the MQTT broker if connected."""
        if self._client is not None:
            self._client.loop_stop()
            self._client.disconnect()
            self._connected = False
