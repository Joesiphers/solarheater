import uasyncio as asyncio
import machine, time, ujson
from states import state
import ntc
import mqtt_handle as mh
import connection_manager as cm
from timer import is_time_to_heat
from set_local_time import show_time
from config import TOPIC_HEAT_PUMP_STATUS, MANUAL_HEATING_TIME
from pin_map import RELAY_PIN,  LED_PIN

# === Hardware setup ===
relay = machine.Pin(RELAY_PIN, machine.Pin.OUT, value=0)
led = machine.Pin(LED_PIN, machine.Pin.OUT, value=0)
rssi = 0
led.value(1)

stop_temp = state["stop_temperature"]

# === Watchdog ===
# Generous timeout — WiFi/MQTT reconnect attempts shouldn't trigger reset
#wdt = machine.WDT(timeout=5000)

rssi = 0


async def heating_control():
    """
    Core coroutine: reads NTC temperature, controls the relay.
    Runs independently of WiFi/MQTT — never blocked by network operations.
    """
    global rssi

    while True:
        try:
            # Read temperature (safe — returns 0 on failure)
            current_temp = ntc.get_temp()
            if current_temp is None:
                current_temp = 0

            # Get RSSI for status publishing
            if cm.wlan.isconnected():
                rssi = cm.wlan.status('rssi')

            # === Heating decision ===
            if current_temp < stop_temp:
                if is_time_to_heat():
                    relay.value(1)
                    led.value(0)
                    state["heating"] = True
                elif state["manual_heating"] == True:
                    time_left = MANUAL_HEATING_TIME -(time.time() - state["manual_heating_time"])
                    if time_left > 0:
                        relay.value(1)
                        led.value(0)
                        state["heating"] = True
                    else:
                        relay.value(0)
                        led.value(1)
                        state["manual_heating_time"] = 0
                        state["manual_heating"] = False
                        state["heating"] = False
                        print("manual heating timeout, stop")
                else:
                    relay.value(0)
                    led.value(1)
                    state["heating"] = False
            else:
                relay.value(0)
                led.value(1)
                state["heating"] = False

        except Exception as e:
            print("Heating control error:", e)
            # Ensure relay is off on error
            relay.value(0)

        # Feed WDT every cycle (~1 second)
        #wdt.feed()
        await asyncio.sleep(1)


async def publish_status():
    
    """
    Coroutine: every 3 seconds, logs status to serial (always) and
    publishes via MQTT (if connected). When WiFi/MQTT is down, the
    message still prints to serial so the user can monitor the system.
    """
    last_pub = 0

    while True:
        try:
            if (time.time() - last_pub) >= 60: 
                machine_time = show_time()
                temp = ntc.get_temp() or 0
                relay_state = relay.value()
                last_pub = time.time()

                # Build common status message
                status_msg = "temp=%.1f relay=%d time=%s" % (
                    temp, relay_state, machine_time.strip())

                if cm.mqtt_ready and cm.wlan.isconnected() and \
                   hasattr(mh.client, 'sock') and mh.client.sock is not None:
                    # Publish via MQTT
                    msg = ujson.dumps({
                        "relay": relay_state,
                        "current_temperature": temp,
                        "heating": state["heating"],
                        "manual_heating": state["manual_heating"],
                        "machine_time": machine_time,
                        "signal": rssi,
                        "stop_temperature": state["stop_temperature"]
                    })
                    mh.client.publish(TOPIC_HEAT_PUMP_STATUS.encode(), msg)
                    print("published:", msg)
                else:
                    # WiFi/MQTT down — log to serial instead
                    print("offline:", status_msg)
                    cm.mqtt_ready = False

        except Exception as e:
            # publish() threw an error (e.g. dead WiFi socket) —
            # log offline status and reset MQTT so we don't keep
            # hammering the dead connection
            machine_time = show_time()
            temp = ntc.get_temp() or 0
            relay_state = relay.value()
            status_msg = "temp=%.1f relay=%d time=%s" % (
                temp, relay_state, machine_time.strip())
            print("offline:", status_msg, "(error: %s)" % e)
            cm.mqtt_ready = False

        await asyncio.sleep(0.5)
        #wdt.feed()


async def main():
    """
    Main entry point: start all coroutines and run forever.
    """
    print("Starting async solar heater controller...")

    # Create all independent tasks
    loop = asyncio.get_event_loop()
    loop.create_task(cm.wifi_manager())#wdt))
    loop.create_task(cm.mqtt_manager())#wdt))
    loop.create_task(cm.mqtt_poller())#wdt))
    loop.create_task(heating_control())
    loop.create_task(publish_status())

    # Run forever
    while True:
        await asyncio.sleep(10)
        #wdt.feed()


# === Entry point ===
try:
    asyncio.run(main())
except Exception as e:
    print("Fatal error:", e)
    import sys
    sys.print_exception(e)
    # Emergency fallback: basic blocking loop so WDT doesn't reset
    print("Emergency fallback mode — basic heating only")
    while True:
        temp = ntc.get_temp() or 0
        if temp < state["stop_temperature"]:
            relay.value(1)
        else:
            relay.value(0)
        #wdt.feed()
        time.sleep(1)