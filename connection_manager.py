"""
connection_manager.py — Async WiFi and MQTT connection management for ESP8266.

Uses uasyncio to run WiFi and MQTT connection/reconnection as background
coroutines so they never block the main heating control loop.

WiFi/MQTT only active between 9:00-21:00. Outside that window, WiFi is
disconnected and MQTT is disabled to save power and avoid SSL crashes.

Usage:
    import connection_manager as cm
    loop = asyncio.get_event_loop()
    loop.create_task(cm.wifi_manager())
    loop.create_task(cm.mqtt_manager())
    loop.create_task(cm.mqtt_poller())
    loop.run_forever()
"""

import uasyncio as asyncio
import network, time, machine
import mqtt_handle as mh
from set_local_time import get_local_time
from config import WIFI_SSID, WIFI_PASSWORD, WIFI_CONFIG

# ============================================================
# Globals shared between coroutines (no locks needed on ESP8266
# since uasyncio is cooperative single-threaded)
# ============================================================
wifi_connected = False
mqtt_ready = False
wlan = network.WLAN(network.STA_IF)
wlan.ifconfig(WIFI_CONFIG)  # set static IP, gateway, etc. if desired
time_set_this_boot = False
synced_today = False
last_known_day = -1

# Time window for WiFi/MQTT activity
ACTIVE_START_HOUR = 9   # 9:00 AM
ACTIVE_END_HOUR   = 21  # 9:00 PM (21:00)


def _is_active_hours():
    """Return True if current local time is within the active window."""
    now = time.localtime()
    hour = now[3]
    return ACTIVE_START_HOUR <= hour < ACTIVE_END_HOUR


async def wifi_manager():
    """
    Coroutine: monitor WiFi and reconnect when lost, but only during
    active hours (9:00-21:00). Outside that window, WiFi is disconnected.
    Sets wifi_connected global flag.
    """
    global wifi_connected, time_set_this_boot, synced_today, last_known_day

    wlan.active(True)
    if not wlan.isconnected():
        wlan.disconnect()

    while True:
        try:
            # --- Outside active hours: disconnect WiFi and sleep ---
            if not _is_active_hours() and synced_today:
                if wlan.isconnected():
                    print("WiFi: Outside active hours, disconnecting", time_set_this_boot , synced_today, _is_active_hours())
                    wlan.disconnect()
                    wifi_connected = False
                    # Also reset daily sync so NTP re-syncs tomorrow
                    synced_today = False
                await asyncio.sleep(60)  # Check every minute
                continue

            # --- Inside active hours: ensure WiFi is connected ---
            if wlan.isconnected():
                wifi_connected = True
            else:
                wifi_connected = False
                print("WiFi: Connecting to", WIFI_SSID)
                wlan.connect(WIFI_SSID, WIFI_PASSWORD)

                # Non-blocking wait: check status periodically
                for _ in range(10):  # ~10 seconds max
                    if wlan.isconnected():
                        try:
                            ok = get_local_time()
                            if ok:
                                synced_today = True
                                time_set_this_boot = True
                                break
                        except Exception as e:
                            print("Error getting local time:", e)

                    await asyncio.sleep(1)

                if wlan.isconnected():
                    wifi_connected = True
                    print("WiFi: Connected — IP:", wlan.ifconfig()[0],
                          "RSSI:", wlan.status('rssi'))
                else:
                    wifi_connected = False
                    print("WiFi: Connection failed")

            # --- Daily NTP re-sync check ---
            if time_set_this_boot:
                now = time.localtime()
                current_day = now[2]   # day-of-month
                if last_known_day == -1:
                    last_known_day = current_day
                elif current_day != last_known_day:
                    # New day: reset the daily sync flag so we try again
                    synced_today = False
                    last_known_day = current_day

            if not synced_today:
                print("WiFi: ", wlan.ifconfig())
                synced_today = get_local_time()
                if synced_today:
                    print("get_local_time: successful")
                    time_set_this_boot = True
                else:
                    print("get_local_time: FAILED", synced_today)
                    synced_today = False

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
    global mqtt_ready, wifi_connected

    while True:
        try:
            # --- Outside active hours: ensure MQTT is disconnected ---
            if not _is_active_hours():
                if mqtt_ready:
                    mqtt_ready = False
                    print("MQTT: Outside active hours, disconnecting")
                    try:
                        mh.client.disconnect()
                    except Exception:
                        pass
                await asyncio.sleep(60)  # Check every minute
                continue

            # Wait for WiFi first
            while not wifi_connected:
                await asyncio.sleep(1)

            # Check WiFi is still connected when MQTT is up
            if mqtt_ready:
                if not wifi_connected or not wlan.isconnected():
                    mqtt_ready = False
                    print("MQTT: WiFi lost, resetting MQTT")
                    try:
                        mh.client.disconnect()
                    except Exception:
                        pass
                    await asyncio.sleep(1)

            if not mqtt_ready:
                print("MQTT: Connecting...")

                # setup_mqtt is blocking (SSL handshake), but that's OK
                # because we're in a background coroutine — heating runs
                # independently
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