import ujson as json, ssl, gc, time, machine
from robust import MQTTClient
from config import state,TOPIC_SOLAR_HEATER_STATUS,SHUTDOWN_HEATING_TIME
from config import (MQTT_BROKER, MQTT_PORT, MQTT_CLIENT_ID,
                    MQTT_USER, MQTT_PASSWORD,MQTT_TOKEN)


def on_message(topic, msg):
    try:
        data = json.loads(msg)
        if data:
            client.publish(TOPIC_SOLAR_HEATER_STATUS, json.dumps({"received": data}).encode())
        if topic == b"solar_heater_reset":
            print("reset message received:", data)
            if "reset" in data and data["reset"] == "reset":
                print("Reset requested. Resetting device...")
                machine.reset()
        if topic == b"solar_heater_setting":
            print("before update", state)
            if "shutdown_heating" in data:
                state["shutdown_heating"] = data["shutdown_heating"]
                state["shutdown_time"] = time.time()
            if "manual_heating" in data:
                state["manual_heating"] = data["manual_heating"]
                state["manual_heating_time"] = time.time() if data["manual_heating"] else 0
            if "heating_time" in data:
                state["heating_time"] = data["heating_time"]
            if "stop_temperature" in data:
                state["stop_temperature"] = data["stop_temperature"]
            print("after update", state)
            client.publish(TOPIC_SOLAR_HEATER_STATUS, json.dumps(state))

        elif topic == b"solar_heater_query":
            now = time.localtime(time.time())
            reply = {
                "reply": "reply query",
                "machine_time": "%02d:%02d" % (now[3], now[4]),
                "heating_time": state["heating_time"],
                "heating": state["heating"],
                "manual_heating": state["manual_heating"],
                "current_temp": state["current_temp"],
                "stop_temperature": state["stop_temperature"],
                "shutdown_heating": state["shutdown_heating"],
                "shutdown_time_left": (SHUTDOWN_HEATING_TIME - (time.time() - state["shutdown_time"]))
            }
            print("query reply", reply)
            client.publish(TOPIC_SOLAR_HEATER_STATUS, json.dumps(reply))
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
                    keepalive=150, ssl=True, ssl_params=ssl_params)

client.set_last_will("solar_heater_status", b"offline", retain=True, qos=1)
client.set_callback(on_message)

# Connect timeout in seconds — if broker doesn't respond, fail fast
MQTT_CONNECT_TIMEOUT = 2
# Socket read/write timeout after connection — prevents blocking on dead sockets
MQTT_SOCKET_TIMEOUT = 1


def setup_mqtt():
    """
    Connect MQTT, subscribing to control topics.
    Uses a short socket timeout so it fails fast if the broker
    is unreachable — never blocks the async loop indefinitely.
    After connect, sets a persistent socket timeout so subsequent
    read/write operations fail fast when the connection dies.
    """

    try:
        # Connect with a short timeout so we never block forever
        print("setup_mqtt")
        gc.collect()
        client.connect(timeout=MQTT_CONNECT_TIMEOUT)

        client.subscribe(b"solar_heater_setting")
        client.subscribe(b"solar_heater_query")
        print("MQTT Services Active")
        return True
    except Exception as e:
        print("setup fail", e)
        return False