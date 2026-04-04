#!/usr/bin/env python3
"""Scan for nearby BLE devices and identify the Spark Grill."""

import asyncio
from bleak import BleakScanner


async def scan(timeout: float = 10.0):
    print(f"Scanning for BLE devices ({timeout}s)...\n")
    devices = await BleakScanner.discover(timeout=timeout, return_adv=True)

    spark_devices = []
    other_devices = []

    for device, adv in devices.values():
        info = {
            "name": device.name or adv.local_name or "(unknown)",
            "address": device.address,
            "rssi": adv.rssi,
            "manufacturer_data": dict(adv.manufacturer_data) if adv.manufacturer_data else {},
            "service_uuids": adv.service_uuids or [],
        }

        # Check if this looks like a Spark Grill
        name_lower = (info["name"] or "").lower()
        if any(kw in name_lower for kw in ["spark", "grill", "bbq", "smoker"]):
            spark_devices.append(info)
        else:
            other_devices.append(info)

    # Print Spark devices first
    if spark_devices:
        print("=" * 60)
        print("🔥 POSSIBLE SPARK GRILL DEVICES")
        print("=" * 60)
        for d in spark_devices:
            _print_device(d)
    else:
        print("No devices with 'spark/grill/bbq/smoker' in name found.")
        print("Your grill may use a different name — check the full list below.\n")

    # Print all other devices
    print("=" * 60)
    print(f"ALL OTHER BLE DEVICES ({len(other_devices)} found)")
    print("=" * 60)
    for d in sorted(other_devices, key=lambda x: x["rssi"], reverse=True):
        _print_device(d)


def _print_device(d):
    print(f"  Name:    {d['name']}")
    print(f"  Address: {d['address']}")
    print(f"  RSSI:    {d['rssi']} dBm")
    if d["manufacturer_data"]:
        for company_id, data in d["manufacturer_data"].items():
            print(f"  Mfr ID:  0x{company_id:04X} → {data.hex()}")
    if d["service_uuids"]:
        for uuid in d["service_uuids"]:
            print(f"  Service: {uuid}")
    print()


if __name__ == "__main__":
    asyncio.run(scan())
