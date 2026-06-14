# ============================================================
# pin_map.py - NodeMCU v3 (ESP8266) Pin Reference
# ============================================================
# Use these constants instead of raw GPIO numbers so that
# code reads in terms of the silkscreen labels printed on
# the board (D0, D1, D2, ...).
#
# Example:
#   from pin_map import RELAY_PIN, DS18B20_PIN
#   relay = machine.Pin(RELAY_PIN, machine.Pin.OUT, value=0)
# ============================================================

# --- Raw GPIO → Silkscreen mapping (D0 .. D8) ---
#        Silkscreen   GPIO   Notes
PIN_D0 = 16   # D0  → GPIO16  No PWM, no I2C, no interrupt; can wake from deep-sleep
PIN_D1 = 5    # D1  → GPIO5   I2C SCL; PWM OK; most common "default" pin
PIN_D2 = 4    # D2  → GPIO4   I2C SDA; PWM OK
PIN_D3 = 0    # D3  → GPIO0   Boot mode pin (must be HIGH to boot); has 10k pull-up
PIN_D4 = 2    # D4  → GPIO2   Onboard BLUE LED; must be floating/HIGH at boot; has 10k pull-up
PIN_D5 = 14   # D5  → GPIO14  HSPI CLK; PWM OK
PIN_D6 = 12   # D6  → GPIO12  HSPI MISO; PWM OK; **do not pull LOW at boot**
PIN_D7 = 13   # D7  → GPIO13  HSPI MOSI; PWM OK
PIN_D8 = 15   # D8  → GPIO15  Has 10k pull-down to GND; must be LOW at boot

# --- Convenience dictionary: silkscreen label → GPIO number ---
# Use this for runtime lookups, e.g. PIN_MAP["D1"] → 5
PIN_MAP = {
    "D0": PIN_D0,
    "D1": PIN_D1,
    "D2": PIN_D2,
    "D3": PIN_D3,
    "D4": PIN_D4,
    "D5": PIN_D5,
    "D6": PIN_D6,
    "D7": PIN_D7,
    "D8": PIN_D8,
}

# --- Capability table ---
# Quick "can I do X on this pin?" reference
PWM_PINS   = {PIN_D1, PIN_D2, PIN_D3, PIN_D4, PIN_D5, PIN_D6, PIN_D7, PIN_D8}
INTERRUPT_PINS = {PIN_D1, PIN_D2, PIN_D3, PIN_D4, PIN_D5, PIN_D6, PIN_D7, PIN_D8}
I2C_PINS   = {PIN_D1, PIN_D2}      # D1=SCL, D2=SDA
SPI_PINS   = {PIN_D5, PIN_D6, PIN_D7, PIN_D8}
ONEWIRE_PINS = {PIN_D1, PIN_D2, PIN_D3, PIN_D4, PIN_D5, PIN_D6, PIN_D7, PIN_D8}
ADC_PINS   = {"A0"}                # ADC is on TOUT / ADC(0)

# --- Project pin assignments (CHANGE THESE to match YOUR wiring) ---
# These are the pins currently used by this project. If you
# re-wire, only change them here and the rest of the code adapts.
RELAY_PIN = PIN_D1
LED_PIN = PIN_D4 # D1  → GPIO5   (onboard led control)
MANUAL_HEATING_TIME=1200
DS18B20_PIN   = PIN_D2   # D2  → GPIO4   (DS18B20 data, 4.7k pull-up to 3V3)
NTC_ADC_PIN   = "A0"     # A0 → ADC(0)  (NTC thermistor voltage divider)

# Pin validation helper
def assert_pin_ok(pin, allowed):
    """Raise a clear error if `pin` is not in the allowed set."""
    if pin not in allowed:
        raise ValueError(
            "Pin %s is not safe for this use. Allowed pins: %s" % (pin, sorted(allowed))
        )
