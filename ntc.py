import machine
import math
import time

# Initialize the ADC on pin 0 (A0 on ESP8266)
adc = machine.ADC(0) #

# NTC and Circuit Constants
B_CONSTANT = 3950    # NTC B-parameter (common: 3950 or 3435)
T0 = 298.15          # Reference temperature in Kelvin (25°C)
R0 = 10000           # NTC resistance at T0 (10k ohms)
R_SERIES = 10000     # Resistance of the fixed series resistor (10k ohms)
TEMP_OFFSET = 0.7    # Calibration: add to raw reading to match actual temp
                      # ESP8266 ADC reference is ±6% inaccurate, varies per board.
                      # Adjust this number until displayed temp = thermometer temp.

def get_temp():
    # Read the raw ADC value (0-1023)
    val = adc.read() #
    
    if val == 0 or val >= 1023:
        return None # Avoid division by zero
    
    # 1. Calculate NTC Resistance
    # Formula: R_ntc = R_series / ((ADC_max / ADC_val) - 1)
    resistance = R_SERIES / (1023 / val - 1)
    
    # 2. Steinhart-Hart Equation (simplified B-parameter version)
    steinhart = math.log(resistance / R0) / B_CONSTANT
    steinhart += 1.0 / T0
    steinhart = 1.0 / steinhart
    
    # Convert Kelvin to Celsius and apply calibration offset
    celsius = steinhart - 273.15 + TEMP_OFFSET
    return celsius


