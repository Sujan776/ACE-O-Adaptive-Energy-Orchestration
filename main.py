# ============================================================
# ACE-O
# ADAPTIVE CARBON-AWARE ENERGY ORCHESTRATION
# Raspberry Pi Pico W | MicroPython | Wokwi
#
# Educational/research prototype: simulated microgrid telemetry.
# ============================================================

from machine import Pin, ADC, I2C
import network
import time
import json
import machine
import ubinascii
import socket

from simple import MQTTClient
import ssd1306

# ------------------------------------------------------------
# 1. WIFI CONFIGURATION
# ------------------------------------------------------------

WIFI_SSID = "Wokwi-GUEST"
WIFI_PASSWORD = ""

# ------------------------------------------------------------
# 2. MQTT CONFIGURATION
# ------------------------------------------------------------
# Public EMQX broker. Public brokers are shared and are not
# suitable for confidential or production telemetry.
MQTT_BROKER = "broker.emqx.io"
MQTT_PORT = 1883

DEVICE_ID = ubinascii.hexlify(machine.unique_id()).decode()
MQTT_CLIENT_ID = "ACE-O-" + DEVICE_ID

TELEMETRY_TOPIC = "aceo/sujan/microgrid/telemetry"
STATUS_TOPIC = "aceo/sujan/microgrid/status"

mqtt = None
wlan = network.WLAN(network.STA_IF)

# ------------------------------------------------------------
# 3. GPIO CONFIGURATION
# ------------------------------------------------------------

pv_adc = ADC(26)       # GP26 / ADC0: simulated PV input
voltage_adc = ADC(27)  # GP27 / ADC1: simulated grid voltage
current_adc = ADC(28)  # GP28 / ADC2: simulated load current

load_button = Pin(14, Pin.IN, Pin.PULL_UP)
emergency_button = Pin(15, Pin.IN, Pin.PULL_UP)

buzzer = Pin(13, Pin.OUT)
buzzer.value(0)

i2c = I2C(
    0,
    scl=Pin(5),
    sda=Pin(4),
    freq=400000
)

oled = ssd1306.SSD1306_I2C(128, 64, i2c)

# ------------------------------------------------------------
# 4. MICROGRID PARAMETERS
# ------------------------------------------------------------

SOLAR_RATED_POWER = 3000.0

BATTERY_CAPACITY_WH = 10000.0
BATTERY_MAX_POWER = 2000.0

BATTERY_MIN_SOC = 10.0
BATTERY_MAX_SOC = 95.0

CHARGE_EFFICIENCY = 0.95
DISCHARGE_EFFICIENCY = 0.95

GRID_CARBON_INTENSITY = 0.70

battery_soc = 65.0

# ------------------------------------------------------------
# 5. SYSTEM VARIABLES
# ------------------------------------------------------------

sequence = 0

flexible_load_enabled = True
emergency_mode = False

last_load_press = 0
last_emergency_press = 0

last_publish = 0
last_oled_update = 0

last_loop_time = time.ticks_ms()
last_buzzer_time = time.ticks_ms()

# ------------------------------------------------------------
# 6. WIFI CONNECTION
# ------------------------------------------------------------

def connect_wifi():

    print("\nConnecting to WiFi...")

    wlan.active(True)

    if wlan.isconnected():
        print("WiFi already connected:", wlan.ifconfig()[0])
        return True

    try:
        wlan.connect(WIFI_SSID, WIFI_PASSWORD)

        timeout = 20
        start = time.time()

        while not wlan.isconnected():
            if time.time() - start > timeout:
                print("WiFi connection timeout")
                return False

            time.sleep(0.5)

        print("WiFi connected!")
        print("IP address:", wlan.ifconfig()[0])
        return True

    except Exception as e:
        print("WiFi error:", repr(e))
        return False


# ------------------------------------------------------------
# 7. MQTT CONNECTION
# ------------------------------------------------------------

def connect_mqtt():

    global mqtt

    if not wlan.isconnected():
        if not connect_wifi():
            return False

    try:
        print("\nResolving MQTT broker...")

        address_info = socket.getaddrinfo(
            MQTT_BROKER,
            MQTT_PORT
        )
        broker_ip = address_info[0][-1][0]

        print("MQTT broker IP:", broker_ip)
        print("Connecting to EMQX...")

        mqtt = MQTTClient(
            MQTT_CLIENT_ID,
            MQTT_BROKER,
            port=MQTT_PORT,
            keepalive=60
        )

        mqtt.connect()

        print("MQTT connection established!")

        mqtt.publish(
            STATUS_TOPIC,
            "ACE-O ONLINE"
        )

        print("ACE-O status published!")
        return True

    except Exception as e:
        print("MQTT connection failed:", repr(e))

        if mqtt is not None:
            try:
                mqtt.disconnect()
            except:
                pass

        mqtt = None
        return False


# ------------------------------------------------------------
# 8. SENSOR ACQUISITION
# ------------------------------------------------------------

def read_sensors():

    pv_raw = pv_adc.read_u16()
    voltage_raw = voltage_adc.read_u16()
    current_raw = current_adc.read_u16()

    irradiance = (pv_raw / 65535.0) * 1000.0

    grid_voltage = (
        210.0 +
        (voltage_raw / 65535.0) * 30.0
    )

    load_current = (
        current_raw / 65535.0
    ) * 10.0

    solar_power = (
        SOLAR_RATED_POWER *
        irradiance / 1000.0
    )

    load_power = grid_voltage * load_current

    return {
        "pv_raw": pv_raw,
        "voltage_raw": voltage_raw,
        "current_raw": current_raw,
        "irradiance": irradiance,
        "voltage": grid_voltage,
        "current": load_current,
        "solar_power": solar_power,
        "load_power": load_power
    }


# ------------------------------------------------------------
# 9. BUTTON HANDLING
# ------------------------------------------------------------

def read_buttons():

    global flexible_load_enabled
    global emergency_mode
    global last_load_press
    global last_emergency_press

    now = time.ticks_ms()

    if load_button.value() == 0:
        if time.ticks_diff(now, last_load_press) > 300:
            flexible_load_enabled = not flexible_load_enabled
            last_load_press = now
            print("Flexible load:", flexible_load_enabled)

    if emergency_button.value() == 0:
        if time.ticks_diff(now, last_emergency_press) > 300:
            emergency_mode = not emergency_mode
            last_emergency_press = now
            print("Emergency mode:", emergency_mode)


# ------------------------------------------------------------
# 10. ADAPTIVE ENERGY MANAGEMENT
# ------------------------------------------------------------

def manage_energy(sensors, dt):

    global battery_soc

    solar = sensors["solar_power"]
    demand = sensors["load_power"]

    critical_load = demand * 0.40
    flexible_load = demand * 0.60

    if not flexible_load_enabled or emergency_mode:
        flexible_load = 0.0

    served_load = critical_load + flexible_load
    solar_to_load = min(solar, served_load)

    remaining_demand = max(
        0.0,
        served_load - solar_to_load
    )

    battery_power = 0.0
    grid_power = 0.0
    curtailed_power = 0.0

    # Battery discharging
    if remaining_demand > 0:
        if battery_soc > BATTERY_MIN_SOC:

            available_energy_wh = (
                (battery_soc - BATTERY_MIN_SOC)
                / 100.0
            ) * BATTERY_CAPACITY_WH

            available_power = (
                available_energy_wh *
                3600.0 *
                DISCHARGE_EFFICIENCY /
                max(dt, 0.1)
            )

            battery_power = min(
                remaining_demand,
                BATTERY_MAX_POWER,
                available_power
            )

            battery_soc -= (
                battery_power * dt
                /
                (
                    BATTERY_CAPACITY_WH *
                    3600.0 *
                    DISCHARGE_EFFICIENCY
                )
            ) * 100.0

        grid_power = max(
            0.0,
            remaining_demand - battery_power
        )

    # Battery charging
    else:
        surplus = max(
            0.0,
            solar - served_load
        )

        if battery_soc < BATTERY_MAX_SOC:

            remaining_capacity_wh = (
                (BATTERY_MAX_SOC - battery_soc)
                / 100.0
            ) * BATTERY_CAPACITY_WH

            maximum_charge_power = (
                remaining_capacity_wh *
                3600.0 /
                (max(dt, 0.1) * CHARGE_EFFICIENCY)
            )

            charge_power = min(
                surplus,
                BATTERY_MAX_POWER,
                maximum_charge_power
            )

            battery_power = -charge_power

            battery_soc += (
                charge_power *
                dt *
                CHARGE_EFFICIENCY
                /
                (
                    BATTERY_CAPACITY_WH *
                    3600.0
                )
            ) * 100.0

            surplus -= charge_power

        curtailed_power = max(0.0, surplus)

    battery_soc = max(
        BATTERY_MIN_SOC,
        min(BATTERY_MAX_SOC, battery_soc)
    )

    carbon_emission = (
        grid_power *
        dt /
        3600000.0
    ) * GRID_CARBON_INTENSITY

    if emergency_mode:
        status = "EMERGENCY"
    elif battery_soc <= 20:
        status = "LOW BATTERY"
    elif curtailed_power > 0:
        status = "SURPLUS"
    elif grid_power > 100:
        status = "GRID IMPORT"
    else:
        status = "NORMAL"

    return {
        "critical_load": critical_load,
        "flexible_load": flexible_load,
        "served_load": served_load,
        "solar_to_load": solar_to_load,
        "battery_power": battery_power,
        "battery_soc": battery_soc,
        "grid_power": grid_power,
        "curtailed_power": curtailed_power,
        "carbon_emission_kg": carbon_emission,
        "status": status
    }


# ------------------------------------------------------------
# 11. CRITICAL ALERT DETECTION
# ------------------------------------------------------------

def detect_alerts(sensors, energy):

    battery = energy["battery_soc"]
    voltage = sensors["voltage"]
    load = energy["served_load"]

    if battery < 20:
        battery_alert = "CRITICAL"
    elif battery <= 30:
        battery_alert = "WARNING"
    else:
        battery_alert = "NORMAL"

    if voltage < 200 or voltage > 250:
        grid_alert = "CRITICAL"
    elif voltage < 210 or voltage > 240:
        grid_alert = "WARNING"
    else:
        grid_alert = "NORMAL"

    if load > 3000:
        load_alert = "CRITICAL"
    elif load >= 2400:
        load_alert = "WARNING"
    else:
        load_alert = "NORMAL"

    if emergency_mode:
        system_alert = "CRITICAL"
    elif (
        battery_alert == "CRITICAL" or
        grid_alert == "CRITICAL" or
        load_alert == "CRITICAL"
    ):
        system_alert = "CRITICAL"
    elif (
        battery_alert == "WARNING" or
        grid_alert == "WARNING" or
        load_alert == "WARNING"
    ):
        system_alert = "WARNING"
    else:
        system_alert = "NORMAL"

    return {
        "battery_alert": battery_alert,
        "grid_alert": grid_alert,
        "load_alert": load_alert,
        "system_alert": system_alert
    }


# ------------------------------------------------------------
# 12. OLED DISPLAY
# ------------------------------------------------------------

def update_oled(sensors, energy):

    oled.fill(0)
    oled.text("ACE-O MICROGRID", 0, 0)

    oled.text(
        "PV: {:.0f} W".format(sensors["solar_power"]),
        0, 12
    )

    oled.text(
        "LOAD: {:.0f} W".format(energy["served_load"]),
        0, 22
    )

    oled.text(
        "BAT: {:.1f}%".format(energy["battery_soc"]),
        0, 32
    )

    oled.text(
        "GRID: {:.0f} W".format(energy["grid_power"]),
        0, 42
    )

    oled.text(energy["status"][:16], 0, 54)
    oled.show()


# ------------------------------------------------------------
# 13. ACTIVE BUZZER ALERT
# ------------------------------------------------------------

def update_buzzer(energy):

    global last_buzzer_time

    now = time.ticks_ms()

    alert = (
        emergency_mode or
        energy["battery_soc"] <= 20
    )

    if alert:
        if time.ticks_diff(now, last_buzzer_time) >= 2000:
            buzzer.value(1)
            time.sleep_ms(150)
            buzzer.value(0)
            last_buzzer_time = time.ticks_ms()
    else:
        buzzer.value(0)


# ------------------------------------------------------------
# 14. MQTT TELEMETRY WITH ALERTS
# ------------------------------------------------------------

def publish_telemetry(sensors, energy):

    global mqtt

    if mqtt is None:
        if not connect_mqtt():
            return

    alerts = detect_alerts(sensors, energy)

    payload = {
        "device": "ACE-O",
        "sequence": sequence,

        "irradiance": round(sensors["irradiance"], 2),
        "grid_voltage": round(sensors["voltage"], 2),
        "load_current": round(sensors["current"], 2),

        "solar_power": round(sensors["solar_power"], 2),
        "load_power": round(energy["served_load"], 2),

        "critical_load": round(energy["critical_load"], 2),
        "flexible_load": round(energy["flexible_load"], 2),

        "battery_soc": round(energy["battery_soc"], 2),
        "battery_power": round(energy["battery_power"], 2),

        "grid_power": round(energy["grid_power"], 2),
        "curtailed_power": round(energy["curtailed_power"], 2),

        "carbon_emission_kg": round(
            energy["carbon_emission_kg"], 8
        ),

        "flexible_load_enabled": flexible_load_enabled,
        "emergency_mode": emergency_mode,

        "battery_alert": alerts["battery_alert"],
        "grid_alert": alerts["grid_alert"],
        "load_alert": alerts["load_alert"],
        "system_alert": alerts["system_alert"],

        "status": energy["status"]
    }

    try:
        message = json.dumps(payload).encode()

        mqtt.publish(
            TELEMETRY_TOPIC,
            message
        )

        print("\n========== ACE-O TELEMETRY ==========")
        print(json.dumps(payload))
        print("=====================================")

    except Exception as e:
        print("MQTT publish error:", repr(e))

        try:
            mqtt.disconnect()
        except:
            pass

        mqtt = None


# ------------------------------------------------------------
# 15. MAIN PROGRAM
# ------------------------------------------------------------

def main():

    global sequence
    global last_loop_time
    global last_publish
    global last_oled_update

    print("\n====================================")
    print(" ACE-O MICROGRID ENERGY ORCHESTRATOR")
    print(" RASPBERRY PI PICO W")
    print("====================================")

    oled.fill(0)
    oled.text("ACE-O SYSTEM", 15, 10)
    oled.text("INITIALIZING...", 8, 30)
    oled.show()

    connect_wifi()

    if wlan.isconnected():
        connect_mqtt()

    last_loop_time = time.ticks_ms()

    while True:

        now = time.ticks_ms()

        dt = time.ticks_diff(
            now,
            last_loop_time
        ) / 1000.0

        last_loop_time = now
        dt = max(0.1, min(dt, 5.0))

        read_buttons()
        sensors = read_sensors()

        energy = manage_energy(
            sensors,
            dt
        )

        if time.ticks_diff(now, last_oled_update) >= 500:
            update_oled(sensors, energy)
            last_oled_update = now

        update_buzzer(energy)

        if time.ticks_diff(now, last_publish) >= 2000:
            sequence += 1
            publish_telemetry(sensors, energy)
            last_publish = time.ticks_ms()

        time.sleep_ms(100)


# ------------------------------------------------------------
# 16. START ACE-O
# ------------------------------------------------------------

try:
    main()

except KeyboardInterrupt:
    print("ACE-O stopped")
    buzzer.value(0)

    if mqtt is not None:
        try:
            mqtt.disconnect()
        except:
            pass

except Exception as error:
    print("SYSTEM ERROR:", repr(error))
    buzzer.value(0)

    oled.fill(0)
    oled.text("SYSTEM ERROR", 0, 10)
    oled.text(str(error)[:16], 0, 30)
    oled.show()
