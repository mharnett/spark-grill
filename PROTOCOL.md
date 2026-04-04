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
- Fan speeds observed: stoke ~1010-1050, cool ~936-982 when running
- Fan control: write float32 LE to the fan speed characteristics (0.0 = off, TBD for on)
