import ujson as json, ssl, gc, time
from robust import MQTTClient
from states import state
from config import (MQTT_BROKER, MQTT_PORT, MQTT_CLIENT_ID,
                    MQTT_USER, MQTT_PASSWORD, MQTT_TOKEN)
# Helper for formatted time

def on_message(topic, msg):
    try:
        data = json.loads(msg)
        # ___ SOLAR HEATER ___
        if topic == b"solar_heater_setting":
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



# Config is imported at the top of this file from config.py
# (MQTT_BROKER, MQTT_PORT, MQTT_CLIENT_ID, MQTT_USER, MQTT_PASSWORD, MQTT_TOKEN)

# --- 2. THE CERTIFICATE (Embedded) ---
CA = """\

-----BEGIN CERTIFICATE-----
MIIDjjCCAnagAwIBAgIQAzrx5qcRqaC7KGSxHQn65TANBgkqhkiG9w0BAQsFADBh
MQswCQYDVQQGEwJVUzEVMBMGA1UEChMMRGlnaUNlcnQgSW5jMRkwFwYDVQQLExB3
d3cuZGlnaWNlcnQuY29tMSAwHgYDVQQDExdEaWdpQ2VydCBHbG9iYWwgUm9vdCBH
MjAeFw0xMzA4MDExMjAwMDBaFw0zODAxMTUxMjAwMDBaMGExCzAJBgNVBAYTAlVT
MRUwEwYDVQQKEwxEaWdpQ2VydCBJbmMxGTAXBgNVBAsTEHd3dy5kaWdpY2VydC5j
b20xIDAeBgNVBAMTF0RpZ2lDZXJ0IEdsb2JhbCBSb290IEcyMIIBIjANBgkqhkiG
9w0BAQEFAAOCAQ8AMIIBCgKCAQEAuzfNNNx7a8myaJCtSnX/RrohCgiN9RlUyfuI
2/Ou8jqJkTx65qsGGmvPrC3oXgkkRLpimn7Wo6h+4FR1IAWsULecYxpsMNzaHxmx
1x7e/dfgy5SDN67sH0NO3Xss0r0upS/kqbitOtSZpLYl6ZtrAGCSYP9PIUkY92eQ
q2EGnI/yuum06ZIya7XzV+hdG82MHauVBJVJ8zUtluNJbd134/tJS7SsVQepj5Wz
tCO7TG1F8PapspUwtP1MVYwnSlcUfIKdzXOS0xZKBgyMUNGPHgm+F6HmIcr9g+UQ
vIOlCsRnKPZzFBQ9RnbDhxSJITRNrw9FDKZJobq7nMWxM4MphQIDAQABo0IwQDAP
BgNVHRMBAf8EBTADAQH/MA4GA1UdDwEB/wQEAwIBhjAdBgNVHQ4EFgQUTiJUIBiV
5uNu5g/6+rkS7QYXjzkwDQYJKoZIhvcNAQELBQADggEBAGBnKJRvDkhj6zHd6mcY
1Yl9PMWLSn/pvtsrF9+wX3N3KjITOYFnQoQj8kVnNeyIv/iPsGEMNKSuIEyExtv4
NeF22d+mQrvHRAiGfzZ0JFrabA0UWTW98kndth/Jsw1HKj2ZL7tcu7XUIOGZX1NG
Fdtom/DzMNU+MeKNhJ7jitralj41E6Vf8PlwUHBHQRFXGU7Aj64GxJUTFy8bJZ91
8rGOmaFvE7FBcf6IKshPECBV1/MUReXgRPTqh5Uykw7+U0b6LJ3/iyK5S9kJRaTe
pLiaWN0bfVKfjllDiIGknibVb63dDcY3fe0Dkhvld1927jyNxF1WW6LZZm6zNTfl
MrY=
-----END CERTIFICATE-----
"""

# SSL Setup
ssl_ctx = ssl.SSLContext(ssl.PROTOCOL_TLS_CLIENT)
ssl_params = dict()

# Initialise SSL Context
try:
    #ssl_ctx.verify_mode = ssl.CERT_NONE # Adjust to CERT_REQUIRED if using ca.der
    #with open("ca.crt", "rb") as f:
     #   cadata = f.read()
    #ssl_params["cert_reqs"] = ssl.CERT_REQUIRED
    ssl_params["cadata"] = CA.encode()#cadata
    ssl_params["server_hostname"] = MQTT_BROKER
    
  
  #ssl_params = {
   #     "cadata": CA.encode()    
   # }  

except Exception as e:
    print("SSL Context Error:", e)
sslctx = ssl.SSLContext(ssl_params)    
client = MQTTClient(MQTT_CLIENT_ID, MQTT_BROKER, port=MQTT_PORT,
                    user=MQTT_USER, password=MQTT_PASSWORD,
                    keepalive=60, ssl=sslctx)

client.set_last_will("solar_heater_status", b"offline", retain=True, qos=1)
client.set_callback(on_message)
def setup_mqtt():
    #gc.collect()
    try:
        client.connect()
        # Subscribe to all setting and query topics
        client.subscribe(b"solar_heater_setting")
        client.subscribe(b"solar_heater_setting_query")
        print("MQTT Services Active")
        return True
    except Exception as e:
        print("setup fail",e)
        return False