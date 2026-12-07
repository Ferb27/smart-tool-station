# Kết nối broker Mosquitto, subscribe lab/# và đưa bản tin cho handle_message.
import logging

import paho.mqtt.client as mqtt

from .messages import handle_message

log = logging.getLogger("tram")


class MqttService:
    def __init__(self, db, state, on_update, host, port, user="", password="", rules=None):
        self.db, self.state, self.on_update, self.rules = db, state, on_update, rules
        self.host, self.port = host, port
        self.connected = False
        self.client = mqtt.Client(mqtt.CallbackAPIVersion.VERSION2, client_id="tram-backend")
        if user:
            self.client.username_pw_set(user, password)
        self.client.on_connect = self._on_connect
        self.client.on_disconnect = self._on_disconnect
        self.client.on_message = self._on_message

    def start(self):
        # connect_async + loop_start: không chặn khi broker chưa chạy, tự kết nối lại
        self.client.connect_async(self.host, self.port, keepalive=30)
        self.client.loop_start()

    def stop(self):
        self.client.loop_stop()
        self.client.disconnect()

    def publish(self, topic, payload):
        self.client.publish(topic, payload, qos=1)

    def _on_connect(self, client, userdata, flags, reason_code, properties):
        if reason_code != 0:
            log.error("MQTT tu choi ket noi: %s", reason_code)
            return
        self.connected = True
        client.subscribe("lab/#", qos=1)   # subscribe lại mỗi lần kết nối lại
        log.info("Da ket noi MQTT %s:%s", self.host, self.port)

    def _on_disconnect(self, client, userdata, flags, reason_code, properties):
        self.connected = False
        log.warning("Mat ket noi MQTT: %s", reason_code)

    def _on_message(self, client, userdata, msg):
        try:
            result = handle_message(self.db, self.state, msg.topic, msg.payload, self.rules)
            if result == "ok":
                self.on_update()
        except Exception:
            # một bản tin lỗi không được làm sập luồng MQTT
            log.exception("Loi khi xu ly ban tin %s", msg.topic)
