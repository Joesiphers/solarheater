import machine
import network
import time
import ntptime
import onewire
import ds18x20
import json
from umqtt.simple import MQTTClient

# --- Hardware Config ---
RELAY_PIN = 12 # GPIO12 (D6)
DS_PIN = 4     # GPIO4 (D2)
relay = machine.Pin(RELAY_PIN, machine.Pin.OUT, value=0) # Safety: Start OFF

# Setup Watchdog
wdt = machine.WDT()
wdt.feed()

# Setup DS18B20
ds_pin = machine.Pin(DS_PIN)
ds_sensor = ds18x20.DS18X20(onewire.OneWire(ds_pin))

# --- Configuration ---
WIFI_SSID = "OpenWrt"
WIFI_PASS = "your_password"
MQTT_SERVER = "192.168.1.1" 
TOPIC_SUB = b"solar heater"
TOPIC_PUB = b"solar-heater-tempreture"

# Australia Time (VIC/NSW/TAS/ACT)
STD_OFFSET = 10 
DST_OFFSET = 11 

# Global States
manual_override = None
last_pub_time = 0
client = None
ds_rom = None # Stores the sensor ID

def connect_all():
    global client, ds_rom
    wdt.feed()
    # 1. WiFi
    wlan = network.WLAN(network.STA_IF)
    wlan.active(True)
    if not wlan.isconnected():
        wlan.connect(WIFI_SSID, WIFI_PASS)
        for _ in range(10): 
            if wlan.isconnected(): break
            wdt.feed()
            time.sleep(1)
            
    if wlan.isconnected():
        print("WiFi connected")  # Debug print
        try:
            ntptime.settime()
            if client is None:
                client = MQTTClient("esp8266_solar", MQTT_SERVER, keepalive=60)
                client.set_callback(mqtt_callback)
            client.connect(clean_session=True)
            client.subscribe(TOPIC_SUB)
            print("MQTT connected")  # Debug print
        except:
            client = None
            print("MQTT connection failed")  # Debug print
            
    # 2. Find DS18B20 Sensor
    try:
        roms = ds_sensor.scan()
        if roms:
            ds_rom = roms[0]
            print("Found DS18B20:", ds_rom)
        else:
            print("No DS18B20 found")  # Debug print
    except:
        ds_rom = None
        print("DS18B20 scan failed")  # Debug print

def is_australian_dst(t):
    y, m, md, h, _, _, wd, _ = t
    if m > 10 or m < 4: return True
    if m > 4 and m < 10: return False
    first_sun = 7 - (wd - md + 7 + 1) % 7 + 1
    if m == 4: return md < first_sun or (md == first_sun and h < 3)
    if m == 10: return md > first_sun or (md == first_sun and h >= 2)

def get_local_time():
    try:
        utc = time.time()
        offset = DST_OFFSET if is_australian_dst(time.localtime(utc + 36000)) else STD_OFFSET
        return time.localtime(utc + offset * 3600)
    except:
        return (0,0,0,0,0,0,0,0)

def read_ds_temp():
    if not ds_rom: return None
    try:
        ds_sensor.convert_temp()
        time.sleep_ms(750) # DS18B20 needs time to measure
        temp = ds_sensor.read_temp(ds_rom)
        # Basic sanity check (sensor range is -55 to 125)
        if temp < -50 or temp > 120: return None
        return temp
    except:
        return None

def mqtt_callback(topic, msg):
    global manual_override
    try:
        data = json.loads(msg.decode()) # Parse JSON string
        command = data.get("heating")   # Look for the "heating" key
        
        print("JSON Received:", data)
        
        if command == "on":
            manual_override = True
            print("Manual Override: ON")
        elif command == "off":
            manual_override = False
            print("Manual Override: OFF")
        elif command == "auto":
            manual_override = None
            print("Back to Auto Mode")
    except Exception as e:
        print("Invalid JSON or Format:", e)

# --- Initial Connection ---
connect_all()

while True:
    wdt.feed()
    
    # Check Connectivity
    if not network.WLAN(network.STA_IF).isconnected() or client is None or ds_rom is None:
        print("Reconnecting...")  # Debug print
        connect_all()

    temp = read_ds_temp()
    t = get_local_time()
    curr_hour, curr_min = t[3], t[4]
    
    print("Temp: {:.1f}C, Time: {:02d}:{:02d}".format(temp if temp else 0, curr_hour, curr_min))  # Debug print
    
    # SAFETY LOGIC (PRIORITY)
    if temp is None:
        relay.off()
        mode_str = "ERR: NO SENSOR"
    elif temp >= 50.0:
        relay.off() # Forced OFF over 50C
        mode_str = "SAFE: OVERHEAT"
    elif manual_override is not None:
        if manual_override: relay.on()
        else: relay.off()
        mode_str = "MANUAL"
    else:
        # AUTO MODE (11:00 to 14:00)
        if 11 <= curr_hour < 14:
            # Added a small hysteresis: turn on only if under 49 to prevent clicking
            if temp < 49.5:
                relay.on()
                mode_str = "AUTO ON"
            elif temp >= 50.0:
                relay.off()
                mode_str = "AUTO OFF"
            else:
                # Keep previous state if between 49.5 and 50
                mode_str = "AUTO (HYST)"
        else:
            relay.off()
            mode_str = "AUTO OFF (TIME)"

    print("Mode:", mode_str, "Relay:", "ON" if relay.value() else "OFF")  # Debug print

    # MQTT Publishing (Every 60s)
    if time.time() - last_pub_time >= 60:
        if client:
            try:
                time_str = "{:02d}:{:02d}".format(curr_hour, curr_min)
                temp_str = "{:.1f}".format(temp) if temp else "ERR"
                payload = "Temp: {}C, Time: {}, Mode: {}".format(temp_str, time_str, mode_str)
                client.publish(TOPIC_PUB, payload)
                print("Published:", payload)  # Debug print
                last_pub_time = time.time()
            except:
                client = None 

    # Process MQTT Commands
    if client:
        try:
            client.check_msg()
        except:
            client = None

    time.sleep(1) # Fast loop for quick safety response
