import logging
import time

from twin_backend.storage.database import init_db
from twin_backend.mqtt.mqtt_client import MQTTClient

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s | %(levelname)s | %(name)s | %(message)s"
)

def main():
    init_db()

    client = MQTTClient()

    try:
        logging.info("Starting Smart Beehive MQTT Backend...")
        client.connect()

        logging.info("MQTT Backend is running. Press Ctrl+C to stop.")

        while True:
            time.sleep(1)

    except KeyboardInterrupt:
        logging.info("Stopping MQTT Backend...")

    finally:
        client.disconnect()
        logging.info("MQTT Backend stopped.")

if __name__ == "__main__":
    main()
