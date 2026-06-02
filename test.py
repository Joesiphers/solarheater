import json, gc, time
from states import state


# Helper for formatted time


def on_message(topic, msg):
    try:
        data = json.loads(msg)
        # ___ SOLAR HEATER ___
        if topic == b"solar_heater_setting":
            print ("before update",state)
            if "heating" in data: state["heating"] = data["heating"]
            if "heating_time" in data: 
                state["heating_time"] = data["heating_time"]
            if "manual_heating" in data:
                state["manual_heating"] = data["manual_heating"]
                state["manual_heating_time"]=time.time()
            if "stop_temperature" in data: 
                state["stop_temperature"] = data["stop_temperature"]
            print ("after update",state)
            #client.publish(b"solar_heater_setting_status", json.dumps(state))

        elif topic == b"solar_heater_setting_query":
            print ("query")
            now = time.localtime(time.time())
            minutes =""
            if (now[4])<10 :
                   minutes= "0"+ str(now[4])
            else : minutes = str(now[4])
            print ((minutes))
            reply = {
                "machine_time": str(now[3]) + ":" + minutes,
                "heating_time": state["heating_time"],
                "stop_tempreture": state["stop_temperature"],
                "heating": state["heating"]
            }
            print ("query reply", reply)
            #client.publish(b"solar_heater_setting_status", json.dumps(reply))
    except Exception as e:
        print("MQTT Error:", e)

#on_message(b"solar_heater_setting", b'{"heating_time":"12:00-15:00","manual_heating":"on","stop_temperature":65}')
#on_message(b"solar_heater_setting_query", b'{"heating_time":"12:00-15:00"}')
