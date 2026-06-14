import machine, network, time, ntptime, ujson
from states import state
import ntc
import mqtt_handle as mh
from timer import is_time_to_heat
from set_local_time import get_local_time, show_time
from config import WIFI_SSID, WIFI_PASSWORD, WIFI_CONFIG, TOPIC_HEAT_PUMP_STATUS
from pin_map import RELAY_PIN, MANUAL_HEATING_TIME, LED_PIN

# Blink (RELAY_PIN is defined in pin_map.py; D1 = GPIO5 by default)
relay = machine.Pin(RELAY_PIN, machine.Pin.OUT, value=0)
led = machine.Pin(LED_PIN, machine.Pin.OUT, value=0)
rssi = 0
led.value(1)

heating = state["heating"]
stop_temp = state["stop_temperature"]
mqtt_ready = False

# WiFi state — updated by connect_wifi() and read by is_wifi_connected()
wifi_connected = False


def is_wifi_connected():
    """Returns True only if the global flag is True."""
    return wifi_connected


wlan = network.WLAN(network.STA_IF)
wlan.active(True)
wlan.disconnect()
print("Initial wlan status:", wlan.status())

# SSL/TLS connection to the EMQX broker can take 5-15 seconds
# (TCP connect + TLS handshake). Set WDT timeout to 20 seconds
# to prevent watchdog resets during legitimate network operations.

wdt = machine.WDT()
def connect_wifi():
    """
    Connect to WiFi. Updates the global wifi_connected and rssi flags.
    Returns True if connected, False otherwise.
    """
    global wifi_connected, rssi

    if wlan.isconnected():
        wifi_connected = True
        rssi = wlan.status('rssi')
        return True

    print("WiFi: Connecting to", WIFI_SSID)
    wdt.feed()
    # Issue fresh connect. The ESP8266 may take 3-15 seconds to associate.
    wlan.connect(WIFI_SSID, WIFI_PASSWORD)
    wdt.feed()
    # Wait up to ~15 seconds for connection
    for _ in range(5):
        if wlan.isconnected():
            break
        time.sleep(1)
        wdt.feed()

    if wlan.isconnected():
        wifi_connected = True
        rssi = wlan.status('rssi')
        print("WiFi: Connected — IP:", wlan.ifconfig()[0], "RSSI:", rssi)
        # NTP sync (best-effort)
        try:
            wdt.feed()
            #ntptime.settime()
            get_local_time()
            print("WiFi: NTP sync done")
        except Exception as e:
            print("WiFi: NTP sync failed:", e)
        return True
    else:
        wifi_connected = False
        wdt.feed()
        
        print("WiFi: Connection failed")
        return False


def setup_mqtt_safe():
    """Call MQTT setup with WDT feeding before/after the blocking SSL handshake."""
    try:
        # Pass the global WDT so mqtt_handle can feed it
        wdt.feed()
        result = mh.setup_mqtt(wdt=wdt)
        return result
    except Exception as e:
        print("MQTT setup error:", e)
        return False


# Initial WiFi connect (blocking, no WDT yet)
#connect_wifi()

# Show initial state
print("WiFi done, rssi:", rssi)

# Only attempt MQTT setup if WiFi is connected.
if is_wifi_connected():
    print("MQTT try:")
    mqtt_ready = setup_mqtt_safe()
    print("MQTT ready:", mqtt_ready)
    
else:
    print("WiFi not connected at boot, skipping MQTT setup and NTP sync")
    mqtt_ready = False

# WDT starts here — only after all setup is complete


last_pub = 0
last_mqtt_retry = 0
WIFI_RETRY_INTERVAL = 5
MQTT_RETRY_INTERVAL = 30


while True:
    try:
        wdt.feed()

        # === WiFi reconnect ===
        if not is_wifi_connected():
            connected = connect_wifi()

        wdt.feed()

        # === MQTT reconnect ===
        if not mqtt_ready and is_wifi_connected():
            if (time.time() - last_mqtt_retry) >= MQTT_RETRY_INTERVAL:
                print ("Attempting MQTT reconnect...")
                wdt.feed()
                mqtt_ready = setup_mqtt_safe()
                last_mqtt_retry = time.time()
                wdt.feed()
        elif not is_wifi_connected():
            mqtt_ready = False

        if mqtt_ready:
            try:
                if mh.client.sock is None:
                    mqtt_ready = False
                else:
                    mh.client.sock.setblocking(False)
                    wdt.feed()
                    mh.client.check_msg()
                    wdt.feed()
            except OSError as e:
                err_str = str(e)
                if "EAGAIN" not in err_str and "EWOULDBLOCK" not in err_str:
                    print("MQTT check_msg error:", e)
                    mqtt_ready = False
                    try:
                        mh.client.disconnect()
                    except Exception:
                        pass
            except Exception as e:
                print("MQTT check_msg error:", e)
                mqtt_ready = False
                try:
                    mh.client.disconnect()
                except Exception:
                    pass

        wdt.feed()

        # === Heating control ===
        current_temp = ntc.get_temp()
        if current_temp is None:
            current_temp = 0

        if current_temp < stop_temp:
            if is_time_to_heat():
                relay.value(1)
                state["heating"] = True
            elif state["manual_heating"] == True:
                time_left = MANUAL_HEATING_TIME - (time.time() - state["manual_heating_time"])
                if time_left > 0:
                    relay.value(1)
                    state["heating"] = True
                else:
                    relay.value(0)
                    state["manual_heating_time"] = 0
                    state["manual_heating"] = False
                    state["heating"] = False
                    print("manual heating timeout, stop")
            else:
                relay.value(0)
                state["heating"] = False
        else:
            relay.value(0)
            state["heating"] = False
        wdt.feed()

        # === Periodic publish ===
        if (time.time() - last_pub) >= 3:
            machine_time = show_time()
            last_pub = time.time()

            if mqtt_ready:
                try:
                    if mh.client.sock is None:
                        mqtt_ready = False
                    else:
                        msg = ujson.dumps({
                            "relay": relay.value(),
                            "current_temperature": current_temp,
                            "heating": state["heating"],
                            "manual_heating": state["manual_heating"],
                            "machine_time": machine_time,
                            "signal": rssi,
                        })
                        mh.client.publish(TOPIC_HEAT_PUMP_STATUS.encode(), msg)
                        print("published:", msg)
                except Exception as e:
                    print("Publish error:", e)
                    mqtt_ready = False
        wdt.feed()

    except Exception as e:
        # CRITICAL: If anything in the loop body crashes (None socket,
        # ADC failure, WDT error, etc.), we catch it, log it, reset MQTT,
        # and keep running. NEVER let the loop exit.
        print("Main loop error:", e)
        mqtt_ready = False
        time.sleep(0.5)
        wdt.feed()
