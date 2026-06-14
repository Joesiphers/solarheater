import machine, onewire, ds18x20, time
from pin_map import DS18B20_PIN

# DS18B20 on DS18B20_PIN (D6 = GPIO12 by default — see pin_map.py)
ds_sensor = ds18x20.DS18X20(onewire.OneWire(machine.Pin(DS18B20_PIN)))
ds_roms = []

def get_safe_temp():
    """Reads sensor. Returns 999.0 on failure to trigger safety shutdown."""
    global ds_roms
    try:
        if not ds_roms:
            ds_roms = ds_sensor.scan()
        if not ds_roms: return 999
        
        ds_sensor.convert_temp()
        time.sleep_ms(750)
        t = ds_sensor.read_temp(ds_roms[0])
        
        # Check for common sensor error values
        if t == 85.0 or t < -20 or t > 100: return 999.9
        return round(t, 2)
    except:
        return 999.99
