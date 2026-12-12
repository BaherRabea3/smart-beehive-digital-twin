
# Default hive device ID
DEVICE_ID = "hive-01"

# ESP32 -> Backend
TELEMETRY_TOPIC = f"beehive/{DEVICE_ID}/telemetry"
ACTUATORS_STATE_TOPIC = f"beehive/{DEVICE_ID}/actuators/state"

# Sound Analysis -> Backend
SOUND_FEATURES_TOPIC = f"beehive/{DEVICE_ID}/sound/features"

# Backend -> Dashboard
PREDICTIONS_TOPIC = f"beehive/{DEVICE_ID}/twin/predictions"
ALERTS_TOPIC = f"beehive/{DEVICE_ID}/alerts"

# Backend -> ESP32
COMMANDS_TOPIC = f"beehive/{DEVICE_ID}/commands"
