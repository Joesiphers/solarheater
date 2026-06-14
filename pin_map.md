# NodeMCU v3 (ESP8266) Pin Reference Card

Use the **silkscreen label** (D0, D1, …) — that's the marking you see on the board — and look up the matching **GPIO number** here. Then use the GPIO number in MicroPython code, or import the constant from `pin_map.py`.

## Quick Map: Silkscreen → GPIO

| Silkscreen | GPIO | Safe to use? | PWM | Interrupt | I²C | SPI | OneWire | Notes |
|:----------:|:----:|:------------:|:---:|:---------:|:---:|:---:|:-------:|:------|
| **D0** | GPIO16 | ✅ | ❌ | ❌ | ❌ | ❌ | ❌ | Used for wake-from-deep-sleep. No PWM, no I²C, no interrupt. |
| **D1** | GPIO5  | ✅ | ✅ | ✅ | SCL | ❌ | ✅ | Default I²C SCL. Most common "general purpose" pin. |
| **D2** | GPIO4  | ✅ | ✅ | ✅ | SDA | ❌ | ✅ | Default I²C SDA. |
| **D3** | GPIO0  | ⚠️ boot | ✅ | ✅ | ❌ | ❌ | ✅ | **Boot mode pin** — must be **HIGH** at boot, or board enters flash mode. Has 10 kΩ pull-up. |
| **D4** | GPIO2  | ⚠️ boot | ✅ | ✅ | ❌ | ❌ | ✅ | **Onboard blue LED** (active LOW). Must be **floating/HIGH** at boot. Has 10 kΩ pull-up. |
| **D5** | GPIO14 | ✅ | ✅ | ✅ | ❌ | CLK | ✅ | HSPI clock. |
| **D6** | GPIO12 | ⚠️ boot | ✅ | ✅ | ❌ | MISO | ✅ | **Do not pull LOW at boot** (it'll prevent normal boot on some boards). |
| **D7** | GPIO13 | ✅ | ✅ | ✅ | ❌ | MOSI | ✅ | HSPI MOSI. |
| **D8** | GPIO15 | ⚠️ boot | ✅ | ✅ | ❌ | CS  | ✅ | **Must be LOW at boot** (has 10 kΩ pull-down to GND). Often used as SPI CS. |
| **A0** | ADC(0) | ✅ (analog only) | — | — | — | — | — | Single ADC pin, 0–1 V range. |

Legend:  ✅ = OK   ⚠️ = OK with boot-mode restrictions   ❌ = not supported

## How to use in code

### Option A — Import the constant (recommended)
```python
from pin_map import PIN_D1, PIN_D2

relay  = machine.Pin(PIN_D1, machine.Pin.OUT, value=0)   # D1 on the board
sensor = machine.Pin(PIN_D2)                              # D2 on the board
```
This is the **safest** way: read the silkscreen, change one number in `pin_map.py`, done.

### Option B — Use the runtime lookup
```python
from pin_map import PIN_MAP
print(PIN_MAP["D1"])   # → 5
```

### Option C — Use raw GPIO (works but easy to mis-wire)
```python
relay = machine.Pin(5, machine.Pin.OUT, value=0)   # 5 = D1 = GPIO5
```

## Current Project Wiring

| Function | Silkscreen | GPIO | File / Constant |
|---|---|---|---|
| Relay control | **D1** | GPIO5  | `pin_map.RELAY_PIN`     |
| DS18B20 data  | **D2** | GPIO4  | `pin_map.DS18B20_PIN`   |
| NTC thermistor | **A0** | ADC(0) | `pin_map.NTC_ADC_PIN`   |

If you re-wire the relay or sensor, just edit the corresponding line in `pin_map.py`:

```python
RELAY_PIN   = PIN_D5   # was PIN_D1
DS18B20_PIN = PIN_D6   # was PIN_D2
```

…and the rest of the project will follow.

## Boot-Mode Cheat Sheet

When the ESP8266 boots, three pins are sampled to decide boot mode. If any of them is at the wrong level, your board won't boot normally.

| Pin | Required at boot | Why |
|---|---|---|
| GPIO15 (D8) | **LOW** | 10 kΩ pull-down on the board already handles this — don't add an external pull-up |
| GPIO0  (D3) | **HIGH** (for normal boot) | 10 kΩ pull-up on the board. If you pull it LOW, board enters **flash mode** |
| GPIO2  (D4) | **HIGH / floating** | 10 kΩ pull-up on the board. If you pull it LOW, boot fails |

Practical rule: **don't use D3, D4, D6, or D8 for things that are forced LOW at power-up** (relays, sensors with strong pull-downs, etc.). D1, D2, D5, D7, D0 are the safe choices.

## Pulled-up / Pulled-down reference

| Pin | Onboard resistor |
|---|---|
| D0 (GPIO16) | none |
| D1 (GPIO5)  | none |
| D2 (GPIO4)  | none |
| D3 (GPIO0)  | 10 kΩ pull-up to 3V3 |
| D4 (GPIO2)  | 10 kΩ pull-up to 3V3 |
| D5 (GPIO14) | none |
| D6 (GPIO12) | none |
| D7 (GPIO13) | none |
| D8 (GPIO15) | 10 kΩ pull-down to GND |
