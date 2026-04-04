"""BLE service layer for Spark Grills."""

import asyncio
import struct
import logging
from dataclasses import dataclass, field
from enum import Enum

from bleak import BleakClient, BleakScanner

logger = logging.getLogger(__name__)

# Spark Grills GATT UUIDs
SERVICE_UUID = "d9960001-fcb8-4457-850f-3114bd9d89e9"
CHAR_KETTLE_TEMP = "d9960002-fcb8-4457-850f-3114bd9d89e9"
CHAR_PROBE_0_TEMP = "d9960003-fcb8-4457-850f-3114bd9d89e9"
CHAR_PROBE_1_TEMP = "d9960004-fcb8-4457-850f-3114bd9d89e9"
CHAR_STOKE_FAN = "d9960100-fcb8-4457-850f-3114bd9d89e9"
CHAR_COOL_FAN = "d9960101-fcb8-4457-850f-3114bd9d89e9"
CHAR_SETPOINT = "d9960005-fcb8-4457-850f-3114bd9d89e9"
CHAR_IGNITION = "d9960006-fcb8-4457-850f-3114bd9d89e9"

PROBE_DISCONNECTED_THRESHOLD = -10.0  # Values around -20°F = probe not connected


class FanMode(str, Enum):
    HEAT = "heat"
    COOL = "cool"
    OFF = "off"


@dataclass
class GrillState:
    kettle_temp: float = 0.0
    probe_0_temp: float | None = None  # None = not connected
    probe_1_temp: float | None = None
    stoke_fan_speed: float = 0.0
    cool_fan_speed: float = 0.0
    setpoint: float = 0.0
    ignition: bool = False
    connected: bool = False
    fan_mode: FanMode = FanMode.OFF
    _lock: asyncio.Lock = field(default_factory=asyncio.Lock, repr=False)


def _decode_float(data: bytes) -> float:
    return struct.unpack("<f", data)[0]


def _encode_float(value: float) -> bytes:
    return struct.pack("<f", value)


class SparkGrill:
    """Manages BLE connection to a Spark Grill."""

    # Default fan speed to write when turning on (based on observed running speeds)
    DEFAULT_STOKE_SPEED = 1050.0
    DEFAULT_COOL_SPEED = 980.0

    def __init__(self, address: str | None = None):
        self.address = address
        self.state = GrillState()
        self._client: BleakClient | None = None
        self._reconnect_task: asyncio.Task | None = None
        self._running = False

    async def discover(self) -> str | None:
        """Find the Spark Grill by scanning for the known service UUID."""
        logger.info("Scanning for Spark Grill...")
        devices = await BleakScanner.discover(timeout=5.0, return_adv=True)
        for device, adv in devices.values():
            if adv.service_uuids and SERVICE_UUID in adv.service_uuids:
                logger.info(f"Found Spark Grill: {device.name} at {device.address}")
                self.address = device.address
                return device.address
            name = (device.name or adv.local_name or "").lower()
            if "spark" in name:
                logger.info(f"Found Spark Grill by name: {device.name} at {device.address}")
                self.address = device.address
                return device.address
        logger.warning("Spark Grill not found")
        return None

    async def connect(self):
        """Connect to the grill and subscribe to notifications."""
        if not self.address:
            found = await self.discover()
            if not found:
                raise ConnectionError("Spark Grill not found during scan")

        logger.info(f"Connecting to {self.address}...")
        self._client = BleakClient(
            self.address,
            disconnected_callback=self._on_disconnect,
        )
        await self._client.connect()
        self.state.connected = True
        logger.info("Connected to Spark Grill")

        # Subscribe to temperature notifications
        await self._client.start_notify(CHAR_KETTLE_TEMP, self._on_kettle_temp)
        await self._client.start_notify(CHAR_PROBE_0_TEMP, self._on_probe_0_temp)
        await self._client.start_notify(CHAR_PROBE_1_TEMP, self._on_probe_1_temp)
        await self._client.start_notify(CHAR_STOKE_FAN, self._on_stoke_fan)
        await self._client.start_notify(CHAR_COOL_FAN, self._on_cool_fan)
        await self._client.start_notify(CHAR_SETPOINT, self._on_setpoint)

        # Read initial values
        await self._read_all()

    def _on_disconnect(self, client: BleakClient):
        logger.warning("Disconnected from Spark Grill")
        self.state.connected = False
        if self._running:
            self._reconnect_task = asyncio.ensure_future(self._reconnect_loop())

    async def _reconnect_loop(self):
        """Try to reconnect every 5 seconds."""
        while self._running and not self.state.connected:
            try:
                logger.info("Attempting reconnect...")
                await self.connect()
                logger.info("Reconnected!")
                return
            except Exception as e:
                logger.warning(f"Reconnect failed: {e}")
                await asyncio.sleep(5)

    async def _read_all(self):
        """Read all characteristic values once."""
        if not self._client or not self._client.is_connected:
            return

        try:
            data = await self._client.read_gatt_char(CHAR_KETTLE_TEMP)
            self.state.kettle_temp = _decode_float(data)

            data = await self._client.read_gatt_char(CHAR_PROBE_0_TEMP)
            val = _decode_float(data)
            self.state.probe_0_temp = None if val < PROBE_DISCONNECTED_THRESHOLD else val

            data = await self._client.read_gatt_char(CHAR_PROBE_1_TEMP)
            val = _decode_float(data)
            self.state.probe_1_temp = None if val < PROBE_DISCONNECTED_THRESHOLD else val

            data = await self._client.read_gatt_char(CHAR_STOKE_FAN)
            self.state.stoke_fan_speed = _decode_float(data)

            data = await self._client.read_gatt_char(CHAR_COOL_FAN)
            self.state.cool_fan_speed = _decode_float(data)

            data = await self._client.read_gatt_char(CHAR_SETPOINT)
            self.state.setpoint = _decode_float(data)

            data = await self._client.read_gatt_char(CHAR_IGNITION)
            self.state.ignition = data[0] != 0

            # Determine current fan mode from speeds
            self._update_fan_mode()
        except Exception as e:
            logger.error(f"Error reading characteristics: {e}")

    def _update_fan_mode(self):
        """Infer fan mode from current speeds."""
        stoke_on = self.state.stoke_fan_speed > 10
        cool_on = self.state.cool_fan_speed > 10
        if stoke_on and not cool_on:
            self.state.fan_mode = FanMode.HEAT
        elif cool_on and not stoke_on:
            self.state.fan_mode = FanMode.COOL
        elif stoke_on and cool_on:
            self.state.fan_mode = FanMode.HEAT  # stoke takes priority
        else:
            self.state.fan_mode = FanMode.OFF

    # Notification handlers
    def _on_kettle_temp(self, sender, data: bytearray):
        self.state.kettle_temp = _decode_float(data)

    def _on_probe_0_temp(self, sender, data: bytearray):
        val = _decode_float(data)
        self.state.probe_0_temp = None if val < PROBE_DISCONNECTED_THRESHOLD else val

    def _on_probe_1_temp(self, sender, data: bytearray):
        val = _decode_float(data)
        self.state.probe_1_temp = None if val < PROBE_DISCONNECTED_THRESHOLD else val

    def _on_stoke_fan(self, sender, data: bytearray):
        self.state.stoke_fan_speed = _decode_float(data)
        self._update_fan_mode()

    def _on_cool_fan(self, sender, data: bytearray):
        self.state.cool_fan_speed = _decode_float(data)
        self._update_fan_mode()

    def _on_setpoint(self, sender, data: bytearray):
        self.state.setpoint = _decode_float(data)

    async def set_fan(self, mode: FanMode):
        """Set fan mode: heat (stoke fan on), cool (cool fan on), off (both off)."""
        if not self._client or not self._client.is_connected:
            raise ConnectionError("Not connected to grill")

        if mode == FanMode.HEAT:
            await self._client.write_gatt_char(CHAR_STOKE_FAN, _encode_float(self.DEFAULT_STOKE_SPEED))
            await self._client.write_gatt_char(CHAR_COOL_FAN, _encode_float(0.0))
        elif mode == FanMode.COOL:
            await self._client.write_gatt_char(CHAR_STOKE_FAN, _encode_float(0.0))
            await self._client.write_gatt_char(CHAR_COOL_FAN, _encode_float(self.DEFAULT_COOL_SPEED))
        elif mode == FanMode.OFF:
            await self._client.write_gatt_char(CHAR_STOKE_FAN, _encode_float(0.0))
            await self._client.write_gatt_char(CHAR_COOL_FAN, _encode_float(0.0))

        self.state.fan_mode = mode
        logger.info(f"Fan mode set to {mode.value}")

    async def start(self):
        """Connect and keep running."""
        self._running = True
        await self.connect()

    async def stop(self):
        """Disconnect cleanly."""
        self._running = False
        if self._reconnect_task:
            self._reconnect_task.cancel()
        if self._client and self._client.is_connected:
            await self._client.disconnect()
        self.state.connected = False

    def get_status(self) -> dict:
        """Return current state as a JSON-serializable dict."""
        return {
            "connected": self.state.connected,
            "kettle_temp": round(self.state.kettle_temp, 1),
            "probe_0_temp": round(self.state.probe_0_temp, 1) if self.state.probe_0_temp is not None else None,
            "probe_1_temp": round(self.state.probe_1_temp, 1) if self.state.probe_1_temp is not None else None,
            "stoke_fan_speed": round(self.state.stoke_fan_speed, 1),
            "cool_fan_speed": round(self.state.cool_fan_speed, 1),
            "setpoint": round(self.state.setpoint, 1),
            "ignition": self.state.ignition,
            "fan_mode": self.state.fan_mode.value,
        }
