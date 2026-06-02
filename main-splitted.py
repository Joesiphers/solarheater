import machine
import network
import time
import math
import ntptime
import ujson
from umqtt.simple import MQTTClient
from ds18b20 import connect_ds18b20, read_ds_temp
from mqtt_handle import setup_mqtt, on_message
from states import state
# --- Safety & Hardware Config ---
# Ensure Relay is OFF immediately on power-up
RELAY_PIN = 5 # GPIO5 (D1) 
relay = machine.Pin(RELAY_PIN, machine.Pin.OUT, value=0) 

# Enable Hardware Watchdog (Timeout approx 15 seconds)
wdt = machine.WDT() 
wdt.feed()

# --- Configuration ---
WIFI_SSID = "OpenWrt"
WIFI_PASS = "wwssxx88A!"
MQTT_SERVER = "192.168.1.1" 
TOPIC_SUB = b"solar heater"
TOPIC_PUB = b"solar-heater-tempreture"


R_REF = 10000
B_COEFFICIENT = 3950

adc = machine.ADC(0)
manual_override = None
last_pub_time = 0

def connect_wifi():
    wlan = network.WLAN(network.STA_IF)
    wlan.active(True)
    
    # Non-blocking WiFi connection attempt
    if not wlan.isconnected():
        wlan.connect(WIFI_SSID, WIFI_PASS)
        # Wait max 5 seconds to avoid blocking safety logic
        for _ in range(5):
            if wlan.isconnected(): break
            wdt.feed()
            time.sleep(1)
            
STD_OFFSET = 10 
DST_OFFSET = 11 
def is_australian_dst(t):
    year, month, mday, hour, _, _, wday, _ = t
    if month > 10 or month < 4: return True
    if month > 4 and month < 10: return False
    first_sun = 7 - (wday - mday + 7 + 1) % 7 + 1
    if month == 4: return mday < first_sun or (mday == first_sun and hour < 3)
    if month == 10: return mday > first_sun or (mday == first_sun and hour >= 2)

def get_local_time():
    try:
        utc_now = time.time()
        offset = DST_OFFSET if is_australian_dst(time.localtime(utc_now + STD_OFFSET*3600)) else STD_OFFSET
        return time.localtime(utc_now + offset * 3600)
    except:
        return (0,0,0,0,0,0,0,0) # Return dummy if time not set

# --- Global Variables (State) ---

mqtt_client = setup_mqtt()
last_publish = time.time()

# --- Main loop ---
while True:
    wdt.feed() # Tell hardware "I am alive"
    
    # 1. Maintain Connectivity (Quietly)
    if not network.WLAN(network.STA_IF).isconnected() or mqtt_client is None:
        connect_wifi()

    # 2. Safety First Logic
    t = get_local_time()
    curr_hour = t[3]
    curr_min = t[4]
    

    # 3. Publish & Network Tasks
            # 1. Check for incoming messages (Non-blocking)
    mqtt_client.check_msg()
            
            # 2. Publish status every 60 seconds
    current_time = time.time()
    if current_time - last_publish >= 60:
                # Mockup: Update machine time and temp for demo
                state["machine-time"] = get_local_time() # In real use, sync with NTP
                
                status_msg = {
                    "current-tempreture": read_ds_temp(),
                    "machine-time": get_local_time(),
                    "heating": state["heating"]
                }
                
                mqtt_client.publish(b"solar-heater-status", ujson.dumps(status_msg))
                print("Published status.")
                last_publish = current_time
            
    time.sleep(1) # Small delay to save power

