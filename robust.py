import simple


class MQTTClient(simple.MQTTClient):
    """
    Thin wrapper around simple.MQTTClient.
    Reconnect is handled externally by connection_manager.mqtt_manager(),
    which calls setup_mqtt() to re-subscribe after reconnecting.
    """

    def publish(self, topic, msg, retain=False, qos=0):
        try:
            return super().publish(topic, msg, retain, qos)
        except OSError as e:
            raise

    def wait_msg(self):
        try:
            return super().wait_msg()
        except OSError as e:
            raise

    def check_msg(self, attempts=2):
        while attempts:
            self.sock.setblocking(False)
            try:
                return super().wait_msg()
            except OSError as e:
                pass
            attempts -= 1
