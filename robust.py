import time
import simple


class MQTTClient(simple.MQTTClient):
    DELAY = 2
    DEBUG = False
    # Maximum reconnect attempts before giving up
    MAX_RECONNECT_ATTEMPTS = 3
    # Socket connect timeout in seconds for MQTT connections
    CONNECT_TIMEOUT = 5

    def delay(self, i):
        time.sleep(self.DELAY)

    def log(self, in_reconnect, e):
        if self.DEBUG:
            if in_reconnect:
                print("mqtt reconnect: %r" % e)
            else:
                print("mqtt: %r" % e)

    def reconnect(self):
        """
        Reconnect with a socket timeout so we never block forever.
        Returns True on success, False after exhausting retries.
        """
        i = 0
        while i < self.MAX_RECONNECT_ATTEMPTS:
            try:
                # Use a 5-second timeout for TCP connect + TLS handshake
                super().connect(False, timeout=self.CONNECT_TIMEOUT)
                return True
            except OSError as e:
                self.log(True, e)
                i += 1
                if i < self.MAX_RECONNECT_ATTEMPTS:
                    self.delay(i)
        return False

    def publish(self, topic, msg, retain=False, qos=0):
        try:
            return super().publish(topic, msg, retain, qos)
        except OSError as e:
            self.log(False, e)
            if self.reconnect():
                return super().publish(topic, msg, retain, qos)
            raise

    def wait_msg(self):
        try:
            return super().wait_msg()
        except OSError as e:
            self.log(False, e)
            if self.reconnect():
                return super().wait_msg()
            raise

    def check_msg(self, attempts=2):
        while attempts:
            self.sock.setblocking(False)
            try:
                return super().wait_msg()
            except OSError as e:
                self.log(False, e)
                if not self.reconnect():
                    break
            attempts -= 1
