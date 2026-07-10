import uasyncio as asyncio
import network, time
import mqtt_handle as mh
from config import WIFI_SSID, WIFI_PASSWORD, WIFI_CONFIG

# ============================================================
# Globals shared between coroutines
# ============================================================
wifi_connected = False
mqtt_ready = False
wlan = network.WLAN(network.STA_IF)
#wlan.ifconfig(WIFI_CONFIG)

# Time window for WiFi/MQTT activity
ACTIVE_START_HOUR = 9
ACTIVE_END_HOUR   = 21


def _is_active_hours():
    now = time.localtime()
    return ACTIVE_START_HOUR <= now[3] < ACTIVE_END_HOUR


async def wifi_manager():
    """
    Coroutine: monitor WiFi and reconnect when lost, but only during
    active hours (9:00-21:00). Outside that window, WiFi is disconnected.
    NTP time sync is handled by sync_time_during_active_hours() in main.py.
    """
    global wifi_connected

    wlan.active(True)
    if not wlan.isconnected():
        wlan.disconnect()

    while True:
        try:
            if not _is_active_hours():
                if wlan.isconnected():
                    print("WiFi: Outside active hours, disconnecting")
                    wlan.disconnect()
                    wifi_connected = False
                await asyncio.sleep(60)
                continue

            if wlan.isconnected():
                wifi_connected = True
            else:
                wifi_connected = False
                print("WiFi: Connecting to", WIFI_SSID)
                wlan.connect(WIFI_SSID, WIFI_PASSWORD)

                for _ in range(10):
                    if wlan.isconnected():
                        break
                    await asyncio.sleep(1)

                if wlan.isconnected():
                    wifi_connected = True
                    print("WiFi: Connected — IP:", wlan.ifconfig()[0],
                          "RSSI:", wlan.status('rssi'))
                else:
                    wifi_connected = False
                    print("WiFi: Connection failed")

        except Exception as e:
            print("WiFi error:", e)
            wifi_connected = False

        await asyncio.sleep(1)


async def mqtt_manager(retry_interval=30):
    """
    Coroutine: wait for WiFi then connect MQTT, but only during
    active hours (9:00-21:00). Outside that window, MQTT is disabled.
    Reconnects automatically when MQTT or WiFi drops.
    Sets mqtt_ready global flag.
    """
    global mqtt_ready

    while True:
        try:
            if not _is_active_hours():
                if mqtt_ready:
                    print("MQTT: Outside active hours, disconnecting")
                    mqtt_ready = False
                    try:
                        mh.client.disconnect()
                    except Exception:
                        pass
                await asyncio.sleep(60)
                continue

            while not wifi_connected:
                await asyncio.sleep(1)

            if mqtt_ready and (not wifi_connected or not wlan.isconnected()):
                mqtt_ready = False
                print("MQTT: WiFi lost, resetting MQTT")
                try:
                    mh.client.disconnect()
                except Exception:
                    pass
                await asyncio.sleep(1)

            if not mqtt_ready:
                print("MQTT: Connecting...")
                result = mh.setup_mqtt()
                if result:
                    mqtt_ready = True
                    print("MQTT: Connected")
                else:
                    mqtt_ready = False
                    print("MQTT: Connection failed, retry in %ds" % retry_interval)

        except Exception as e:
            print("MQTT error:", e)
            mqtt_ready = False

        await asyncio.sleep(1)


async def mqtt_poller(interval=0.5):
    """
    Coroutine: poll MQTT for incoming messages non-blockingly.
    Runs only when mqtt_ready is True and within active hours.
    """
    global mqtt_ready

    while True:
        try:
            if mqtt_ready and _is_active_hours():
                if hasattr(mh.client, 'sock') and mh.client.sock is not None:
                    mh.client.sock.setblocking(False)
                    mh.client.check_msg()
                else:
                    mqtt_ready = False

        except OSError as e:
            err_str = str(e)
            if "EAGAIN" not in err_str and "EWOULDBLOCK" not in err_str:
                print("MQTT poll error:", e)
                mqtt_ready = False
                try:
                    mh.client.disconnect()
                except Exception:
                    pass
        except Exception as e:
            print("MQTT poll error:", e)
            mqtt_ready = False
            try:
                mh.client.disconnect()
            except Exception:
                pass

        await asyncio.sleep(interval)