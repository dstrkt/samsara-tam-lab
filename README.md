# Samsara TAM Lab

Technical lab simulating Samsara Connected Operations Cloud for TAM practice.

## Modules

| Module | Description |
|--------|-------------|
| `fake_samsara_api.py` | Flask REST API simulating Samsara endpoints |
| `telemetry_simulator.py` | MQTT IoT telemetry simulator (5 vehicles) |
| `health_checker.py` | CLI account health checker with risk scoring |
| `dashboard.py` | Real-time web dashboard (Flask + SocketIO + MQTT) |

## Stack
- Python 3.13 / Flask / Flask-SocketIO
- MQTT (Mosquitto broker)
- REST API simulation
- WebSockets (real-time UI)

## Setup

```bash
python3 -m venv venv && source venv/bin/activate
pip install flask flask-socketio paho-mqtt requests pandas rich tabulate
sudo apt install mosquitto mosquitto-clients
```

## Run

```bash
# Terminal 1
python fake_samsara_api.py

# Terminal 2
python telemetry_simulator.py

# Terminal 3
python dashboard.py
# Open http://localhost:8081
```
