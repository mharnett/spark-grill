#!/usr/bin/env python3
"""Read fan characteristic properties and test what value ranges the grill accepts."""

import asyncio
import struct
from bleak import BleakClient, BleakScanner

SERVICE_UUID = "d9960001-fcb8-4457-850f-3114bd9d89e9"
CHAR_STOKE_FAN = "d9960100-fcb8-4457-850f-3114bd9d89e9"
CHAR_COOL_FAN = "d9960101-fcb8-4457-850f-3114bd9d89e9"

ADDRESS = "50303045-6E8D-ACDA-439A-71F0B8A612AC"


def encode_float(v): return struct.pack("<f", v)
def decode_float(d): return struct.unpack("<f", d)[0]


async def main():
    print("Connecting...")
    async with BleakClient(ADDRESS) as client:
        print(f"Connected: {client.is_connected}\n")

        # Read current values
        stoke = decode_float(await client.read_gatt_char(CHAR_STOKE_FAN))
        cool = decode_float(await client.read_gatt_char(CHAR_COOL_FAN))
        print(f"Current stoke fan: {stoke:.1f}")
        print(f"Current cool fan:  {cool:.1f}\n")

        # Try writing 0 to cool fan (should turn it off)
        print("--- TEST: Write 0.0 to cool fan ---")
        await client.write_gatt_char(CHAR_COOL_FAN, encode_float(0.0))
        await asyncio.sleep(1)
        cool = decode_float(await client.read_gatt_char(CHAR_COOL_FAN))
        print(f"Cool fan after writing 0.0: {cool:.1f}")

        await asyncio.sleep(2)

        # Restore cool fan
        print("\n--- TEST: Write 980.0 to cool fan (restore) ---")
        await client.write_gatt_char(CHAR_COOL_FAN, encode_float(980.0))
        await asyncio.sleep(1)
        cool = decode_float(await client.read_gatt_char(CHAR_COOL_FAN))
        print(f"Cool fan after writing 980.0: {cool:.1f}")

        # Final state
        await asyncio.sleep(1)
        stoke = decode_float(await client.read_gatt_char(CHAR_STOKE_FAN))
        cool = decode_float(await client.read_gatt_char(CHAR_COOL_FAN))
        print(f"\nFinal stoke: {stoke:.1f}")
        print(f"Final cool:  {cool:.1f}")


if __name__ == "__main__":
    asyncio.run(main())
