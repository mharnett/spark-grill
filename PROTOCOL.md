# Spark Grills BLE Protocol

**Device:** Spark482065  
**Firmware:** 3.4.0 | Hardware Rev: 3  
**Manufacturer:** Spark Grills  
**BLE Address (macOS):** 50303045-6E8D-ACDA-439A-71F0B8A612AC

## Service: d9960001-fcb8-4457-850f-3114bd9d89e9

All values are **IEEE-754 32-bit float, little-endian**.

| Characteristic | UUID Suffix | Properties | Description |
|---|---|---|---|
| Kettle Temperature | `0002` | read, notify | Grill body temperature (°F) |
| User Probe 0 | `0003` | read, notify | Food probe 0 (°F). -20°F = not connected |
| User Probe 1 | `0004` | read, notify | Food probe 1 (°F). -20°F = not connected |
| Stoke Fan Speed | `0100` | read, write, notify | Stoking fan (heats coals). Float value, likely RPM |
| Cool Fan Speed | `0101` | read, write, notify | Cooling fan. Float value, likely RPM |
| Setpoint | `0005` | read, notify | Target temperature (°F) |
| Ignition Switch | `0006` | read, notify | uint8: 0=off |
| Spark Access TX | `1001` | notify | Serial TX port (firmware) |
| Spark Access RX | `1000` | write, write-no-resp | Serial RX port (firmware) |

## Service: Device Information (0x180A)

- Manufacturer: "Spark Grills"
- Hardware Rev: "3"
- Firmware Rev: "3.4.0"

## Service: Nordic DFU (0xFE59)

- Buttonless DFU characteristic for firmware updates

## Notes

- Notification rate: ~1Hz per characteristic
- Probe sentinel value: approximately -20.0°F when not connected
- Fan speeds observed: stoke ~1010-1050, cool ~936-982 at moderate load; cool up to ~7400 at full blast
- DFU mode: writing 0x01 to the DFU characteristic reboots into bootloader ("Spark S1" name, DFU-only service). Recovers automatically after ~60s timeout.

## Findings from Live Testing

### Fan Speed Characteristics (writable but PID-controlled)
- Writes are accepted but the internal PID controller overrides them within seconds
- The PID controller manages fan speeds to maintain the setpoint temperature
- Fan values appear to be actual RPM readings, not user-settable targets
- Continuously writing (every 0.5s) can briefly influence fan speed but the controller wins

### Setpoint Characteristic (read-only via GATT)
- NOT writable via GATT (Write Not Permitted error with response=True)
- Write-without-response silently succeeds but has no effect
- Setpoint is controlled by the physical dial (potentiometer) on the grill
- The original Spark Grills app may have used the serial RX/TX port for setpoint changes

### Serial Port (Spark Access RX/TX)
- Exhaustive testing of command formats produced NO responses on TX and NO state changes:
  - Single bytes (0x00-0xFF range), common headers (0xAA, 0x55, 0xA5)
  - Text/AT commands, JSON, protobuf-style encoding
  - Length-prefixed, checksum-based, STX/ETX framed
  - Float32 LE/BE, uint16 LE/BE, with various command prefixes
- The serial port may require an authentication handshake or use an undiscovered protocol
- Reverse-engineering the original APK would reveal the command format

### What Works
- Temperature monitoring (kettle + 2 probes): fully functional, real-time via notifications
- Fan speed monitoring: fully functional
- Setpoint monitoring: fully functional
- Physical dial: partially working (limited range due to hardware wear)
