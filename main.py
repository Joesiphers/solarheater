import machine, network, time, ntptime, ujson, gc, asyncio
from states import state
#import ds18b20_handle as ds
import ntc
import mqtt_handle as mh
from timer import is_time_to_heat
from set_local_time import get_local_time
from config import WIFI_SSID, WIFI_PASSWORD

# Hardware
relay = machine.Pin(5, machine.Pin.OUT, value=0)
for l in range (3):
    relay.value(1)
    time.sleep(0.3)
    relay.value(0)
    time.sleep(0.3)
heating=state["heating"]
stop_temp=state["stop_temperature"]
mqtt_ready= False

def connect_wifi():
    wlan = network.WLAN(network.WLAN.IF_STA)
    wlan.active(True)
    print("wifi1", wlan.isconnected())
    if not wlan.isconnected():
        wlan.connect(WIFI_SSID, WIFI_PASSWORD)
        print("wifi", wlan.isconnected())
        
        print(wlan.isconnected(),wlan.ifconfig())
        
        for _ in range(3):
            print ("wifi ok", wlan.isconnected())
            if wlan.isconnected():
                print ("wifi ok")
                try: ntptime.settime()
                except: pass
                break
     
    print (wlan.ifconfig())


last_pub = 0
#wdt = machine.WDT(timeout=5000)
#
connect_wifi()
print ("time :::dONE")
#async def setup_mqtt_coroutine():
#    return await asyncio.run(mh.setup_mqtt())
print ("time :::dONE")
#setup_mqtt_coroutine_task = asyncio.create_task(setup_mqtt_coroutine())
#setup_mqtt_coroutine_task = asyncio.create_task(mh.setup_mqtt())
print ("time :::dONE")
#mqtt_ready= setup_mqtt_coroutine_task.result()
mqtt_ready=mh.setup_mqtt()
get_local_time()


state["heating_time"]= "10:00-10:57, 13:30-14:00 "
print ("S1")
state["manual_heating"]="on"
print ("S2E")
state["manual_heating_time"]=time.time()

while True:
    
    
    #gc.collect()
    
    if not network.WLAN(network.STA_IF).isconnected():
        connect_wifi()
    print ("S1")
    
    if not mqtt_ready:
        #global mqtt_ready
        mqtt_ready = setup_mqtt_coroutine_task
    print ("S1")
        
    if mqtt_ready:
        try:
            mh.client.check_msg()
        except:
            mqtt_ready = False

    # Temperature & Fail-Safe Logic
    #current_temp = ds.get_safe_temp()
    current_temp = 45 # for testing
    #current_temp = ntc.get_temp()
    #state["current_tempreture"] = current_t
    
    if current_temp < stop_temp :
        
        if is_time_to_heat ():
            relay.value(1)
            state["heating"] = True
            print ("heating timer on")
        elif state["manual_heating"]=="on":
            if time.time() -state["manual_heating_time"] <10:
                relay.value(1)
                print ("manual heat now")
                
            else :
                relay.value(0)
                state["manual_heating_time"]=0
                state["manual_heating"]=False
                print ("manual heating timeout, stop")
            print ("manual heating :", state["manual_heating"])
        else:
            relay.value(0)
            state["heating"] = False
            print ("heating:", relay.value())
            
        print ("current_temp : ",current_temp)
        
    
    # Status Report
    if (time.time() - last_pub) >= 60:
        if mqtt_ready:
            now = time.localtime(time.time())
            
            minutes =""
            if (now[4])<10 :
                   minutes= "0"+ str(now[4])
            else : minutes = str(now[4])
            print ("minutes",(minutes), now, now[3])
            
            machine_time = str(now[3]) + ":" + minutes
            try:
                msg = ujson.dumps({
                    "relay":relay.value(),
                    "current_temperature": current_temp,
                    "heating": state["heating"],
                    "manual_heating":state["manual_heating"],
                    "machine_time":machine_time
                    })
                mh.client.publish(b"solar-heater-status", msg)
                print ("publish",msg)
                last_pub = time.time()
                
            except:
                mqtt_ready = False
                
    #time.sleep(0.5)
