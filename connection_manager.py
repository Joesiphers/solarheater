"""
connection_manager.py — Async WiFi and MQTT connection management for ESP8266.

Uses uasyncio to run WiFi and MQTT connection/reconnection as background
coroutines so they never block the main heating control loop.

Usage:
    import connection_manager as cm
    loop = asyncio.get_event_loop()
    loop.create_task(cm.wifi_manager(wdt))
    loop.create_task(cm.mqtt_manager(wdt))
    loop.create_task(cm.mqtt_poller())
    loop.run_forever()
"""

import uasyncio as asyncio
import network, time, machine
import mqtt_handle as mh
from set_local_time import get_local_time
from config import WIFI_SSID, WIFI_PASSWORD

# ============================================================
# Globals shared between coroutines (no locks needed on ESP8266
# since uasyncio is cooperative single-threaded)
# ============================================================
wifi_connected = False
mqtt_ready = False
wlan = network.WLAN(network.STA_IF)


async def wifi_manager(wdt=None, check_interval=3):
    #print ("check 1")
    """
    Coroutine: monitor WiFi and reconnect when lost.
    Feeds WDT every check_interval seconds.
    Sets wifi_connected global flag.
    """
    global wifi_connected

    wlan.active(True)
    if not wlan.isconnected():
        wlan.disconnect()

    while True:
        try:
            if wlan.isconnected():
                wifi_connected = True
                try:
                    get_local_time()
                except Exception as e:
                    print("Error getting local time:", e)
            else:
                wifi_connected = False
                print("WiFi: Connecting to", WIFI_SSID)
                wlan.connect(WIFI_SSID, WIFI_PASSWORD)

                # Non-blocking wait: check status periodically
                for _ in range(10):  # ~10 seconds max
                    if wlan.isconnected():
                        try:
                            get_local_time()
                        except Exception as e:
                                print("Error getting local time:", e)
                        break
                    await asyncio.sleep(1)
                    if wdt:
                        wdt.feed()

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

        # Wait before retry
        for _ in range(check_interval):
            await asyncio.sleep(1)
            if wdt:
                wdt.feed()


async def mqtt_manager(wdt=None, retry_interval=30):
    print ("check 2")
    """
    Coroutine: wait for WiFi then connect MQTT.
    Reconnects automatically when MQTT or WiFi drops.
    Detects WiFi loss immediately — marks mqtt_ready=False on any cycle
    where WiFi is down.
    Sets mqtt_ready global flag.
    """
    global mqtt_ready, wifi_connected

    while True:
        try:
            # Wait for WiFi first
            while not wifi_connected:
                await asyncio.sleep(0.5)
                if wdt:
                    wdt.feed()

            # Check WiFi is still connected every second when MQTT is up
            if mqtt_ready:
                if not wifi_connected or not wlan.isconnected():
                    mqtt_ready = False
                    print("MQTT: WiFi lost, resetting MQTT")
                    try:
                        mh.client.disconnect()
                    except Exception:
                        pass
                    await asyncio.sleep(1)
                    continue

            if not mqtt_ready:
                print("MQTT: Connecting...")
                if wdt:
                    wdt.feed()
                # setup_mqtt is blocking (SSL handshake), but that's OK
                # because we're in a background coroutine — heating runs
                # independently
                result = mh.setup_mqtt(wdt=wdt)
                if wdt:
                    wdt.feed()

                if result:
                    mqtt_ready = True
                    print("MQTT: Connected")
                else:
                    mqtt_ready = False
                    print("MQTT: Connection failed, retry in %ds" % retry_interval)

        except Exception as e:
            print("MQTT error:", e)
            mqtt_ready = False

        # Retry interval (yield control in small chunks for WDT)
        if not mqtt_ready:
            for _ in range(retry_interval):
                await asyncio.sleep(1)
                if wdt:
                    wdt.feed()
                # Check if WiFi came back during retry wait
                if wifi_connected and wlan.isconnected():
                    break
        else:
            await asyncio.sleep(1)
            if wdt:
                wdt.feed()


async def mqtt_poller(wdt=None, interval=0.2):
    #print ("check 3")
    """
    Coroutine: poll MQTT for incoming messages non-blockingly.
    Runs only when mqtt_ready is True.
    """
    global mqtt_ready

    while True:
        try:
            if mqtt_ready:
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
        if wdt:
            wdt.feed()
