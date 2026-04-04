#!/usr/bin/env python3
"""Connect to a BLE device and enumerate all GATT services, characteristics, and descriptors.

Usage:
    python enumerate.py <device_address_or_uuid>
    python enumerate.py           # interactive — picks from scan results
"""

import asyncio
import sys
import struct
from datetime import datetime
from bleak import BleakClient, BleakScanner


async def enumerate_device(address: str):
    print(f"Connecting to {address}...")
    async with BleakClient(address) as client:
        print(f"Connected: {client.is_connected}")
        print(f"MTU: {client.mtu_size}\n")

        output_lines = []
        output_lines.append(f"GATT Dump — {address}")
        output_lines.append(f"Timestamp: {datetime.now().isoformat()}")
        output_lines.append(f"MTU: {client.mtu_size}")
        output_lines.append("")

        for service in client.services:
            svc_line = f"SERVICE: {service.uuid}  [{service.description or 'Unknown'}]"
            print(svc_line)
            output_lines.append(svc_line)

            for char in service.characteristics:
                props = ", ".join(char.properties)
                char_line = f"  CHAR: {char.uuid}  [{char.description or 'Unknown'}]  props=({props})"
                print(char_line)
                output_lines.append(char_line)

                # Try to read the value
                if "read" in char.properties:
                    try:
                        value = await client.read_gatt_char(char.uuid)
                        val_line = f"    VALUE: {value.hex()} ({len(value)} bytes)"
                        print(val_line)
                        output_lines.append(val_line)

                        # Try common decodings
                        decodings = _decode_value(value)
                        for dec in decodings:
                            dec_line = f"    DECODE: {dec}"
                            print(dec_line)
                            output_lines.append(dec_line)
                    except Exception as e:
                        err_line = f"    READ ERROR: {e}"
                        print(err_line)
                        output_lines.append(err_line)

                # List descriptors
                for desc in char.descriptors:
                    desc_line = f"    DESC: {desc.uuid}  [{desc.description or 'Unknown'}]"
                    print(desc_line)
                    output_lines.append(desc_line)
                    try:
                        dval = await client.read_gatt_descriptor(desc.handle)
                        dval_line = f"      VALUE: {dval.hex()} ({_try_utf8(dval)})"
                        print(dval_line)
                        output_lines.append(dval_line)
                    except Exception as e:
                        derr_line = f"      READ ERROR: {e}"
                        print(derr_line)
                        output_lines.append(derr_line)

            output_lines.append("")
            print()

        # Subscribe to notify characteristics and collect samples
        notify_chars = []
        for service in client.services:
            for char in service.characteristics:
                if "notify" in char.properties or "indicate" in char.properties:
                    notify_chars.append(char)

        if notify_chars:
            print("=" * 60)
            print(f"SUBSCRIBING TO {len(notify_chars)} NOTIFY CHARACTERISTICS (10s)...")
            print("=" * 60)
            output_lines.append("=" * 60)
            output_lines.append("NOTIFICATION DATA (10s sample)")
            output_lines.append("=" * 60)

            notifications = {}

            def make_handler(char_uuid):
                def handler(sender, data):
                    key = str(char_uuid)
                    if key not in notifications:
                        notifications[key] = []
                    notifications[key].append(data)
                    decodings = _decode_value(data)
                    dec_str = " | ".join(decodings) if decodings else ""
                    print(f"  NOTIFY {char_uuid}: {data.hex()} {dec_str}")
                return handler

            for char in notify_chars:
                try:
                    await client.start_notify(char.uuid, make_handler(char.uuid))
                except Exception as e:
                    print(f"  Could not subscribe to {char.uuid}: {e}")

            await asyncio.sleep(10)

            for char in notify_chars:
                try:
                    await client.stop_notify(char.uuid)
                except Exception:
                    pass

            # Summarize notifications
            print("\n" + "=" * 60)
            print("NOTIFICATION SUMMARY")
            print("=" * 60)
            output_lines.append("")
            output_lines.append("NOTIFICATION SUMMARY")
            for uuid, samples in notifications.items():
                summary = f"  {uuid}: {len(samples)} notifications, sizes={set(len(s) for s in samples)}"
                print(summary)
                output_lines.append(summary)
                # Show first and last
                if samples:
                    first_line = f"    first: {samples[0].hex()}"
                    last_line = f"    last:  {samples[-1].hex()}"
                    print(first_line)
                    print(last_line)
                    output_lines.append(first_line)
                    output_lines.append(last_line)

        # Save to file
        dump_path = "gatt_dump.txt"
        with open(dump_path, "w") as f:
            f.write("\n".join(output_lines))
        print(f"\nDump saved to {dump_path}")


def _decode_value(data: bytes) -> list[str]:
    """Try common decodings for a byte array."""
    results = []

    # UTF-8 string
    try:
        s = data.decode("utf-8")
        if s.isprintable() and len(s) > 0:
            results.append(f'utf8="{s}"')
    except (UnicodeDecodeError, ValueError):
        pass

    # Integer decodings for common sizes
    if len(data) == 1:
        results.append(f"uint8={data[0]}")
    elif len(data) == 2:
        results.append(f"uint16_le={struct.unpack('<H', data)[0]}")
        results.append(f"int16_le={struct.unpack('<h', data)[0]}")
        # Temperature: common encoding is value/10 for °F or °C
        val = struct.unpack('<h', data)[0]
        results.append(f"temp_div10={val/10:.1f}")
    elif len(data) == 4:
        results.append(f"uint32_le={struct.unpack('<I', data)[0]}")
        results.append(f"int32_le={struct.unpack('<i', data)[0]}")
        results.append(f"float32={struct.unpack('<f', data)[0]:.4f}")
    elif len(data) > 4:
        # Try pulling multiple int16 values (common for multi-probe temp data)
        if len(data) % 2 == 0:
            int16s = struct.unpack(f'<{len(data)//2}h', data)
            results.append(f"int16s_le={list(int16s)}")
            temps = [v / 10 for v in int16s]
            results.append(f"temps_div10={[f'{t:.1f}' for t in temps]}")

    return results


def _try_utf8(data: bytes) -> str:
    try:
        s = data.decode("utf-8")
        return f'"{s}"' if s.isprintable() else data.hex()
    except (UnicodeDecodeError, ValueError):
        return data.hex()


async def interactive_pick():
    """Scan and let user pick a device."""
    print("Scanning for BLE devices (5s)...\n")
    devices = await BleakScanner.discover(timeout=5.0, return_adv=True)

    device_list = []
    for device, adv in devices.values():
        name = device.name or adv.local_name or "(unknown)"
        device_list.append((device.address, name, adv.rssi))

    device_list.sort(key=lambda x: x[2], reverse=True)

    for i, (addr, name, rssi) in enumerate(device_list):
        print(f"  [{i}] {name:30s}  {addr}  ({rssi} dBm)")

    print()
    choice = input("Enter device number (or address): ").strip()

    if choice.isdigit() and int(choice) < len(device_list):
        return device_list[int(choice)][0]
    return choice


async def main():
    if len(sys.argv) > 1:
        address = sys.argv[1]
    else:
        address = await interactive_pick()

    await enumerate_device(address)


if __name__ == "__main__":
    asyncio.run(main())
