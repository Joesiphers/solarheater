import machine, network, time, ntptime, ujson, gc
from states import state
import ntc
import mqtt_handle as mh
from timer import is_time_to_heat
from set_local_time import get_local_time
from config import WIFI_SSID, WIFI_PASSWORD

# Blink
relay = machine.Pin(5, machine.Pin.OUT, value=0)
for l in range(3):
    relay.value(1)
    time.sleep(0.3)
    relay.value(0)
    time.sleep(0.3)

heating = state["heating"]
stop_temp = state["stop_temperature"]
mqtt_ready = False

# No WDT yet — setup can take as long as needed

def connect_wifi():
    wlan = network.WLAN(network.WLAN.IF_STA)
    wlan.active(True)
    if not wlan.isconnected():
        wlan.connect(WIFI_SSID, WIFI_PASSWORD)
        for attempt in range(60):
            #wdt.feed() 
            if wlan.isconnected():
                print("WiFi connected:", wlan.ifconfig())
                try:
                    ntptime.settime()
                except:
                    pass
                break
            time.sleep(0.5)
        else:
            print("WiFi failed, continuing anyway")
    print("WiFi ifconfig:", wlan.ifconfig())


def setup_mqtt_safe():
    #wdt.feed() 
    try:
        result = mh.setup_mqtt()
        return result
    except Exception as e:
        print("MQTT setup error:", e)
        return False


last_pub = 0
last_mqtt_retry = 0
MQTT_RETRY_INTERVAL = 30

connect_wifi()
print("WiFi done")

mqtt_ready = setup_mqtt_safe()
print("MQTT ready:", mqtt_ready)

get_local_time()

#state["heating_time"] = "10:00-10:57, 13:30-14:00 "
#state["manual_heating"] = "on"
#state["manual_heating_time"] = time.time()

# ✅ WDT starts HERE — only after all setup is complete
WDT_TIMEOUT = 5000
wdt = machine.WDT(timeout=WDT_TIMEOUT)

last_wifi_retry = 0
WIFI_RETRY_INTERVAL = 35  # slightly longer than connect_wifi's internal 30s wait

while True:
    wdt.feed()

    # WiFi reconnect with cooldown
    if not network.WLAN(network.STA_IF).isconnected():
        now_t = time.time()
        if now_t - last_wifi_retry >= WIFI_RETRY_INTERVAL:
            print("WiFi lost, reconnecting...")
            connect_wifi()      # feeds WDT internally
            last_wifi_retry = time.time()
        else:
            wdt.feed()          # still feed while waiting for cooldown

    # MQTT reconnect with cooldown
    if not mqtt_ready:
        now_t = time.time()
        if now_t - last_mqtt_retry >= MQTT_RETRY_INTERVAL:
            print("Attempting MQTT reconnect...")
            mqtt_ready = setup_mqtt_safe()  # feeds WDT internally
            last_mqtt_retry = time.time()

    if mqtt_ready:
        try:
            mh.client.check_msg()
        except Exception as e:
            print("MQTT check_msg error:", e)
            mqtt_ready = False

    wdt.feed()

    current_temp = 45  # for testing

    if current_temp < stop_temp:
        if is_time_to_heat():
            relay.value(1)
            state["heating"] = True
            print("heating timer on")
        elif state["manual_heating"] == "on":
            if time.time() - state["manual_heating_time"] < 10:
                relay.value(1)
                #print("manual heat now")
            else:
                relay.value(0)
                state["manual_heating_time"] = 0
                state["manual_heating"] = False
                print("manual heating timeout, stop")
        else:
            relay.value(0)
            state["heating"] = False

        #print("current_temp:", current_temp)

    wdt.feed()

    if (time.time() - last_pub) >= 60:
        if mqtt_ready:
            now = time.localtime(time.time())
            minutes = "0" + str(now[4]) if now[4] < 10 else str(now[4])
            machine_time = str(now[3]) + ":" + minutes

            try:
                msg = ujson.dumps({
                    "relay": relay.value(),
                    "current_temperature": current_temp,
                    "heating": state["heating"],
                    "manual_heating": state["manual_heating"],
                    "machine_time": machine_time
                })
                mh.client.publish(b"solar_heater_status", msg)
                print("published:", msg)
                last_pub = time.time()
            except Exception as e:
                print("Publish error:", e)
                mqtt_ready = False

    wdt.feed()