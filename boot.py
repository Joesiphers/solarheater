import network, time, machine
from set_local_time import get_local_time
from config import WIFI_SSID, WIFI_PASSWORD, WIFI_CONFIG

wlan = network.WLAN(network.STA_IF)
wlan.active(True)
wlan.ifconfig(WIFI_CONFIG)  # set static IP, gateway, etc. if desired

if not wlan.isconnected():
    print('connecting to network...')
    for _ in range(10):  # Try for 10 seconds
        wlan.connect(WIFI_SSID, WIFI_PASSWORD)
        time.sleep(1)
        if wlan.isconnected():
            break
    if not wlan.isconnected():  
        print('Failed to connect to WiFi. Check credentials and network.') 
    else:
        for _ in range(5):  # Wait a few seconds for IP assignment
            
            ok=get_local_time()  # Sync time after successful connection
            time.sleep(1)
            if ok:
                print("Time synchronized successfully.")
                break

