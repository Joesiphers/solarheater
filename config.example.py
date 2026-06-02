# ============================================================
# config.example.py - SAFE-TO-COMMIT TEMPLATE
# ============================================================
# Copy this file to config.py and fill in your real values.
# config.py is in .gitignore and will not be tracked.
# ============================================================

# --- Wi-Fi ---
WIFI_SSID = "your_wifi_ssid"
WIFI_PASSWORD = "your_wifi_password"

# --- MQTT Broker (EMQX) ---
MQTT_BROKER = "your-broker.emqxsl.com"
MQTT_PORT = 8883
MQTT_CLIENT_ID = "esp8266_solar_heater"
MQTT_USER = "your_mqtt_username"
MQTT_PASSWORD = "your_mqtt_password"

# --- Optional: API / Device token (reserved for future use) ---
MQTT_TOKEN = ""
