import time
import simple


class MQTTClient(simple.MQTTClient):
    DELAY = 2
    DEBUG = False
    MAX_RECONNECT_ATTEMPTS = 3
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
        Fast-fail reconnect. Never blocks for more than CONNECT_TIMEOUT.
        Returns True on success, False on failure.
        """
        i = 0
        while i < self.MAX_RECONNECT_ATTEMPTS:
            try:
                super().connect(False, timeout=self.CONNECT_TIMEOUT)
                return True
            except OSError as e:
                self.log(True, e)
                i += 1
                if i < self.MAX_RECONNECT_ATTEMPTS:
                    self.delay(i)
        return False

    def publish(self, topic, msg, retain=False, qos=0):
        """
        Publish WITHOUT automatic reconnect loop.
        If it fails, it raises immediately so the caller can handle it.
        No blocking retry loops that could trigger SDK watchdog.
        """
        try:
            return super().publish(topic, msg, retain, qos)
        except OSError as e:
            self.log(False, e)
            raise

    def wait_msg(self):
        try:
            return super().wait_msg()
        except OSError as e:
            self.log(False, e)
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