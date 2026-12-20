# Wokwi Setup Guide

## 1. Create the project

- Create a new Raspberry Pi Pico W project in Wokwi.
- Use MicroPython.
- Add the ADC input controls, two push buttons, active buzzer and SSD1306 OLED.
- Wire the components according to the pin table in the main README.

## 2. Add source files

- Copy the repository's `main.py` into the Wokwi project.
- Add the compatible SSD1306 driver as `ssd1306.py` or install it using Wokwi's supported library mechanism.
- Add the MQTT client module providing `from simple import MQTTClient` as `simple.py` or in the project's `lib` directory, depending on the Wokwi project setup.

The exact library packaging can vary by Wokwi project template. Use the versions already working in your ACE-O simulation.

## 3. Run and verify

The serial monitor should show Wi-Fi connection, broker resolution and MQTT connection messages. Then JSON telemetry should be printed approximately every two seconds.

## 4. Dashboard

Configure MQTT Tiles to connect to:

`wss://broker.emqx.io:8084/mqtt`

Use MQTT 3.1.1, clean session enabled, and a unique dashboard client ID. Subscribe the telemetry widgets to:

`aceo/sujan/microgrid/telemetry`

Use JSON parsing and the field paths listed in `MQTT_TELEMETRY.md`.

## 5. Reproducibility note

Before publishing the repository, export the actual `diagram.json` from your working Wokwi project and add it to the repository root. Do not use a diagram generated from memory: it may not match the exact parts and wiring in your working simulation.
