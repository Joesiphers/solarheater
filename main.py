import uasyncio as asyncio
import machine, time, ujson, network
from config import state, WIFI_SSID, WIFI_PASSWORD
import ntc, gc
import mqtt_handle as mh
import connection_manager as cm
from timer import is_time_to_heat
from set_local_time import get_local_time, show_time
from config import TOPIC_SOLAR_HEATER_STATUS, MANUAL_HEATING_TIME, SHUTDOWN_HEATING_TIME
#from pin_map import RELAY_PIN,  LED_PIN

# === Hardware setup ===
relay = machine.Pin(4, machine.Pin.OUT, value=0)# Pin4=D2 PIN_D0 = 16
"""
# D0  → GPIO16  No PWM, no I2C, no interrupt; can wake from deep-sleep
PIN_D1 = 5    # D1  → GPIO5   I2C SCL; PWM OK; most common "default" pin
PIN_D2 = 4    # D2  → GPIO4   I2C SDA; PWM OK
PIN_D3 = 0    # D3  → GPIO0   Boot mode pin (must be HIGH to boot); has 10k pull-up
PIN_D4 = 2    # D4  → GPIO2   Onboard BLUE LED; must be floating/HIGH at boot; has 10k pull-up
PIN_D5 = 14   # D5  → GPIO14  HSPI CLK; PWM OK
PIN_D6 = 12   # D6  → GPIO12  HSPI MISO; PWM OK; **do not pull LOW at boot**
PIN_D7 = 13   # D7  → GPIO13  HSPI MOSI; PWM OK
PIN_D8 = 15   # D8  → GPIO15  Has 10k pull-down to GND; must be LOW at boot
"""
led = machine.Pin(2, machine.Pin.OUT, value=0)
rssi = 0
async def blink_led(times=1, duration=0.2):
    for _ in range(times):
        led.value(1)
        await asyncio.sleep(duration)
        led.value(0)
        await asyncio.sleep(duration)
stop_temp = state["stop_temperature"]

async def heating_control():
    """
    Core coroutine: reads NTC temperature, controls the relay.
    Runs independently of WiFi/MQTT — never blocked by network operations.
    """
    global rssi

    while True:
        try:
            # Read temperature (safe — returns 0 on failure)
            state["current_temp"] = ntc.get_temp()
            if state["current_temp"]  is None:
                state["current_temp"]  = 100

            # Get RSSI for status publishing
            if cm.wlan.isconnected():
                rssi = cm.wlan.status('rssi')
                await blink_led(1)
            # check shutdown heating time
            if state["shutdown_heating"]:
                time_left = SHUTDOWN_HEATING_TIME - (time.time() - state["shutdown_time"])
                if time_left <= 0:
                    state["shutdown_heating"] = False
                    state["shutdown_time"] = 0
            # === Heating decision ===
            if state["current_temp"]  < stop_temp:
                if is_time_to_heat() and not state["shutdown_heating"]:
                    relay.value(1)
                    #led.value(0)
                    state["heating"] = True
                elif state["manual_heating"] == True:
                    time_left = MANUAL_HEATING_TIME -(time.time() - state["manual_heating_time"])
                    if time_left > 0:
                        relay.value(1)
                       # led.value(0)
                        state["heating"] = True
                    else:
                        relay.value(0)
                       # led.value(1)
                        state["manual_heating_time"] = 0
                        state["manual_heating"] = False
                        state["heating"] = False
                        print("manual heating timeout, stop")
                else:
                    relay.value(0)
                    #led.value(1)
                    state["heating"] = False
            else:
                relay.value(0)
                #led.value(1)
                state["heating"] = False

        except Exception as e:
            print("Heating control error:", e)
            # Ensure relay is off on error
            relay.value(0)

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
            gc.collect()
            if  cm._is_active_hours() and (time.time() - last_pub) >= 120:
                machine_time = show_time()
                
                relay_state = relay.value()
                if cm.mqtt_ready and cm.wlan.isconnected() and \
                   hasattr(mh.client, 'sock') and mh.client.sock is not None:
                    # Publish via MQTT

                    msg = ujson.dumps({
                        "relay": relay_state,
                        "current_temperature": state["current_temp"] ,
                        "heating": state["heating"],
                        "manual_heating": state["manual_heating"],
                        "machine_time": machine_time,
                        "signal": rssi,
                        "stop_temperature": state["stop_temperature"],
                        "shutdown_heating": state["shutdown_heating"]
                    })
                    mh.client.publish(TOPIC_SOLAR_HEATER_STATUS.encode(), msg.encode())
                    print("published:", msg)
                    last_pub = time.time()
                elif last_pub!=0 and (time.time() - last_pub) >= 600:
                    machine.reset()
                else:
                    # WiFi/MQTT down — log to serial instead
                    print("offline:")
                    cm.mqtt_ready = False

        except Exception as e:
            # publish() threw an error (e.g. dead WiFi socket) —
            # log offline status and reset MQTT so we don't keep
            # hammering the dead connection



            print("offline:",  e)
            cm.mqtt_ready = False

        await asyncio.sleep(1)

synced_time = 0
async def sync_time_during_active_hours():
    """
    During active heating hours, sync local time via NTP every hour.
    This ensures the RTC stays accurate for heating schedule decisions.
    """
    global synced_time
    while True:
        try:
            if synced_time >= 12:
                machine.reset()  # Reset after 12 successful syncs (24 hours) to avoid drift
            if cm._is_active_hours():
                print("Active hours — syncing time via NTP...")
                if get_local_time():
                    print("Time sync successful",time.localtime() )
                    synced_time += 1
                    await asyncio.sleep(1200)
                     # Wait 2 hour (1200s) before next sync during active hours
                else:
                    print("Time sync failed", time.localtime()  )
                    await asyncio.sleep(10)
               
                
            else:
                # Not in active hours — check again every 60 seconds
                await asyncio.sleep(60)
        except Exception as e:
            print("Time sync error:", time.localtime(), e)
            await asyncio.sleep(300)


async def main():
    """
    Main entry point: start all coroutines and run forever.
    """
    print("Starting async solar heater controller...")
    led.value(0)
    # Create all independent tasks
    loop = asyncio.get_event_loop()
    loop.create_task(cm.wifi_manager())
    loop.create_task(cm.mqtt_manager())
    loop.create_task(cm.mqtt_poller())
    loop.create_task(heating_control())
    loop.create_task(publish_status())
    loop.create_task(sync_time_during_active_hours())

    # Run forever
    while True:
        await asyncio.sleep(1)


# === Entry point ===
try:
    asyncio.run(main())
except Exception as e:
    print("Fatal error:", e)
    import sys
    sys.print_exception(e)
    print("Emergency fallback mode — basic heating only")
    while True:
        temp = ntc.get_temp() or 90
        if temp < state["stop_temperature"]:
            relay.value(1)
        else:
            relay.value(0)
        time.sleep(1)