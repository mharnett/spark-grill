# Bletchley Park Would Have Been Proud

My Spark Grill's app vanished from the Play Store when the company went bankrupt. $1,500 smart grill. Still works. Bluetooth still broadcasting. App? Gone forever.

So I asked Claude Code to reverse-engineer it.

**10 minutes:** Found the grill broadcasting over BLE, dumped its entire protocol. Every characteristic labeled by the firmware engineers — "Kettle Temperature," "Stoke Fan Speed," "Setpoint."

**30 minutes:** Live dashboard streaming real-time temperatures from the grill to my browser over WebSocket.

**60 minutes:** Cracked the serial protocol. Sniffed the physical dial, caught the grill's proprietary framing — `DA...DB` delimiters, one's complement checksums, SLIP-style byte escaping. Classic codebreaking: known plaintext, frequency analysis, hypothesis testing.

**2 hours:** Full replacement app. Open-source. Runs from any phone browser via Web Bluetooth. No app store. No server. No company required.

The repo is public: [github.com/mharnett/spark-grill](https://github.com/mharnett/spark-grill)

Every "smart" device you own is one bankruptcy away from becoming a brick. But the protocol it speaks is right there in the air, waiting to be read.

The Enigma machine took years. This took a Friday afternoon.

---

**Suggested images:**

1. Dashboard screenshot (take from http://localhost:8000 while grill is running)
2. Spark Grill product shot — source from [Uncrate](https://uncrate.com/spark-precision-charcoal-grill/) or [Gear Patrol](https://www.gearpatrol.com/home/a702893/spark-grills/) (credit the source)
3. Bletchley Park Bombe machine — [Wikimedia Commons (public domain)](https://commons.wikimedia.org/wiki/File:Bombe-rebuild.jpg)
