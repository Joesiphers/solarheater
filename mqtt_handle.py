import ujson as json, ssl, gc, time, machine
from robust import MQTTClient
from states import state
from config import (MQTT_BROKER, MQTT_PORT, MQTT_CLIENT_ID,
                    MQTT_USER, MQTT_PASSWORD, MQTT_TOKEN)
# WDT is passed in by main.py during setup_mqtt() calls
def on_message(topic, msg):
    try:
        data = json.loads(msg)
        # ___ SOLAR HEATER ___
        if topic == b"heat_pump_setting":
            print ("before update",state)
            if "heating" in data: state["heating"] = data["heating"]
            if "manual_heating" in data:
                state["manual_heating"] = data["manual_heating"]
                state["manual_heating_time"]=time.time()
            if "heating_time" in data: 
                state["heating_time"] = data["heating_time"]
            if "stop_temperature" in data: 
                state["stop_temperature"] = data["stop_temperature"]
            print ("after update",state)
            #client.publish(b"heat_pump_setting_status", json.dumps(state))

        elif topic == b"heat_pump_setting_query":
            #print ("query")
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
            client.publish(b"heat_pump_setting_status", json.dumps(reply))
    except Exception as e:
        print("MQTT Error:", e)




# SSL parameters for MQTT over TLS
# NOTE: ESP8266 Micropython has a minimal SSL implementation that does NOT
# support CA certificate verification (no load_verify_locations). We use
# server_hostname for SNI but skip CA validation. The connection is still
# encrypted (TLS), just without certificate chain validation, which is the
# standard approach for ESP8266.
ssl_params = {
    "server_hostname": MQTT_BROKER,
}

client = MQTTClient(MQTT_CLIENT_ID, MQTT_BROKER, port=MQTT_PORT,
                    user=MQTT_USER, password=MQTT_PASSWORD,
                    keepalive=60, ssl=True, ssl_params=ssl_params)

client.set_last_will("heat_pump_status", b"offline", retain=True, qos=1)
client.set_callback(on_message)

# Connect timeout in seconds — if broker doesn't respond, fail fast
MQTT_CONNECT_TIMEOUT = 2
# Socket read/write timeout after connection — prevents blocking on dead sockets
MQTT_SOCKET_TIMEOUT = 1


def setup_mqtt(wdt=None):
    """
    Connect MQTT, subscribing to control topics.
    Uses a short socket timeout so it fails fast if the broker
    is unreachable — never blocks the async loop indefinitely.
    After connect, sets a persistent socket timeout so subsequent
    read/write operations fail fast when the connection dies.
    If wdt is provided, it's fed periodically during the connection.
    """
    if wdt:
        wdt.feed()
    try:
        # Connect with a short timeout so we never block forever
        print ("check 0")
        client.connect(timeout=MQTT_CONNECT_TIMEOUT)
        if wdt:
            wdt.feed()

        # Set a persistent socket timeout for all subsequent read/write ops.
        # Without this, sock.write() on a dead TCP/SSL connection blocks
        # for 30-60 seconds (OS TCP timeout) — hangs the whole system.
        #if hasattr(client, 'sock') and client.sock is not None:
         #   client.sock.settimeout(MQTT_SOCKET_TIMEOUT)

        # Subscribe to all setting and query topics
        client.subscribe(b"heat_pump_setting")
        client.subscribe(b"heat_pump_setting_query")
        print("MQTT Services Active")
        return True
    except Exception as e:
        print("setup fail", e)
        return False
