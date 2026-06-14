"""
NTC Thermistor Temperature Reader - MicroPython
================================================
Circuit:
  3.3V ── 10kΩ (R_fixed) ──┬── NTC ── GND
                            │
                           A0 (ADC)

The ADC reads the voltage at the junction between the fixed
resistor and the NTC thermistor.
"""

import machine
import math
import time

# ── Configuration ──────────────────────────────────────────────
ADC_PIN       = 0          # A0 — only ADC pin on ESP8266
ADC_MAX       = 1023       # 10-bit ADC on ESP8266 (range: 0–1023)
V_SUPPLY      = 3.3        # Supply voltage to the resistor divider (3.3V)
                           # Matches the ADC reference — no level shifting needed.

R_FIXED       = 10_000     # 10 kΩ series resistor (Ω)

# Steinhart–Hart / Beta-equation constants for a typical 10kΩ NTC
NTC_NOMINAL   = 10_000     # NTC resistance at nominal temperature (Ω)
TEMP_NOMINAL  = 25.0       # Nominal temperature (°C)
BETA          = 3950       # Beta coefficient (K) — check your NTC datasheet
                           # Common values: 3380, 3435, 3950, 4050

KELVIN_OFFSET = 273.15     # 0 °C in Kelvin
READ_INTERVAL = 1.0        # Seconds between readings

# ── ADC Setup (ESP8266 — only one ADC pin: A0) ─────────────────
adc = machine.ADC(0)

# ── Helper Functions ───────────────────────────────────────────

def read_adc_average(samples: int = 10) -> float:
    """Average multiple ADC readings to reduce noise."""
    total = sum(adc.read() for _ in range(samples))  # ESP8266: read() returns 0–1023
    return total / samples


def adc_to_resistance(raw: float) -> float:
    """
    Convert raw ADC value to NTC resistance (Ω).

    Voltage divider:  V_adc = V_supply * R_ntc / (R_fixed + R_ntc)
    Rearranged:       R_ntc = R_fixed * V_adc / (V_supply - V_adc)
    """
    if raw <= 0:
        raise ValueError("ADC reading is zero — check wiring")
    if raw >= ADC_MAX:
        raise ValueError("ADC saturated — NTC may be open circuit")

    # Normalised voltage (0.0 – 1.0)
    v_norm = raw / ADC_MAX

    # Resistance of NTC
    r_ntc = R_FIXED * v_norm / (1.0 - v_norm)
    return r_ntc


def resistance_to_celsius(r_ntc: float) -> float:
    """
    Convert NTC resistance to temperature using the Beta equation:

        1/T = 1/T0 + (1/B) * ln(R / R0)

    Returns temperature in °C.
    """
    t0_kelvin = TEMP_NOMINAL + KELVIN_OFFSET
    inv_t = (1.0 / t0_kelvin) + (1.0 / BETA) * math.log(r_ntc / NTC_NOMINAL)
    temp_kelvin = 1.0 / inv_t
    return temp_kelvin - KELVIN_OFFSET


def celsius_to_fahrenheit(c: float) -> float:
    return c * 9.0 / 5.0 + 32.0


# ── Main Loop ──────────────────────────────────────────────────



def read_temp():
    try:
        raw      = read_adc_average(samples=10)
        r_ntc    = adc_to_resistance(raw)
        temp_c   = resistance_to_celsius(r_ntc)
        temp_f   = celsius_to_fahrenheit(temp_c)

        return raw, r_ntc, temp_c, temp_f

        print(
            f"ADC: {raw:6.0f}  |  "
            f"R_ntc: {r_ntc:8.1f} Ω  |  "
            f"Temp: {temp_c:6.2f} °C  /  {temp_f:6.2f} °F"
        )

    except ValueError as e:
        print(f"[ERROR] {e}")

