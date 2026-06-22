"""
IoT Telemetry Simulator — TAM Lab
Simula sensores de vehículos Samsara publicando datos vía MQTT
Topics: samsara/vehicles/<id>/gps
        samsara/vehicles/<id>/engine
        samsara/vehicles/<id>/alerts
        samsara/fleet/summary
"""

import paho.mqtt.client as mqtt
import json
import time
import random
from datetime import datetime

# ─── CONFIG ──────────────────────────────────────────────────────────────────

BROKER_HOST = "localhost"
BROKER_PORT = 1883
INTERVAL    = 3  # segundos entre publicaciones

VEHICLES = [
    {"id": "vh-001", "name": "Kenworth T680",       "driver": "Carlos Mendoza"},
    {"id": "vh-002", "name": "Freightliner Cascadia","driver": "Jorge Ramirez"},
    {"id": "vh-003", "name": "Peterbilt 579",        "driver": None},
    {"id": "vh-004", "name": "Volvo VNL",            "driver": "Luis Herrera"},
    {"id": "vh-005", "name": "Mack Anthem",          "driver": "Maria Gutierrez"},
]

# Base coords CDMX
BASE_LAT = 19.4326
BASE_LON = -99.1332

# Estado persistente por vehículo
state = {
    v["id"]: {
        "lat":          BASE_LAT + random.uniform(-0.3, 0.3),
        "lon":          BASE_LON + random.uniform(-0.3, 0.3),
        "speed":        random.randint(40, 90),
        "fuel":         random.randint(30, 100),
        "engine_hours": round(random.uniform(1000, 20000), 1),
        "odometer":     random.randint(50000, 400000),
        "engine_on":    v["driver"] is not None,
    }
    for v in VEHICLES
}

# ─── HELPERS ─────────────────────────────────────────────────────────────────

def update_state(vid):
    s = state[vid]
    if not s["engine_on"]:
        return s
    # Mover vehículo ligeramente
    s["lat"]          += random.uniform(-0.002, 0.002)
    s["lon"]          += random.uniform(-0.002, 0.002)
    s["speed"]         = max(0, min(120, s["speed"] + random.randint(-10, 10)))
    s["fuel"]          = max(5, s["fuel"] - random.uniform(0, 0.2))
    s["engine_hours"] += round(INTERVAL / 3600, 4)
    s["odometer"]     += round(s["speed"] * INTERVAL / 3600, 2)
    return s

def gps_payload(v, s):
    return {
        "vehicle_id":   v["id"],
        "vehicle_name": v["name"],
        "driver":       v["driver"],
        "latitude":     round(s["lat"], 6),
        "longitude":    round(s["lon"], 6),
        "speed_kmh":    s["speed"],
        "heading":      random.randint(0, 359),
        "timestamp":    datetime.utcnow().isoformat() + "Z"
    }

def engine_payload(v, s):
    return {
        "vehicle_id":   v["id"],
        "engine_on":    s["engine_on"],
        "rpm":          random.randint(800, 2200) if s["engine_on"] else 0,
        "fuel_pct":     round(s["fuel"], 1),
        "engine_hours": s["engine_hours"],
        "odometer_km":  s["odometer"],
        "coolant_temp": random.randint(75, 105) if s["engine_on"] else 25,
        "timestamp":    datetime.utcnow().isoformat() + "Z"
    }

def maybe_alert(v, s):
    """Genera alertas aleatorias con baja probabilidad"""
    alerts = []
    if s["speed"] > 100:
        alerts.append({"type": "speeding", "severity": "warning",
                       "message": f"Velocidad {s['speed']} km/h"})
    if s["fuel"] < 15:
        alerts.append({"type": "low_fuel", "severity": "warning",
                       "message": f"Combustible bajo: {round(s['fuel'], 1)}%"})
    if random.random() < 0.02:  # 2% probabilidad
        alerts.append({"type": "harsh_braking", "severity": "warning",
                       "message": "Frenado brusco detectado"})
    if random.random() < 0.01:  # 1% probabilidad
        alerts.append({"type": "fatigue_detected", "severity": "critical",
                       "message": "Fatiga del conductor detectada"})
    return alerts

def fleet_summary():
    active   = sum(1 for v in VEHICLES if state[v["id"]]["engine_on"])
    moving   = sum(1 for v in VEHICLES if state[v["id"]]["speed"] > 5)
    avg_fuel = round(sum(state[v["id"]]["fuel"] for v in VEHICLES) / len(VEHICLES), 1)
    return {
        "total_vehicles": len(VEHICLES),
        "active":         active,
        "moving":         moving,
        "parked":         active - moving,
        "offline":        len(VEHICLES) - active,
        "avg_fuel_pct":   avg_fuel,
        "timestamp":      datetime.utcnow().isoformat() + "Z"
    }

# ─── MQTT CALLBACKS ──────────────────────────────────────────────────────────

def on_connect(client, userdata, flags, rc, properties=None):
    if rc == 0:
        print("✅  Conectado al broker MQTT")
        print(f"📡  Publicando telemetría cada {INTERVAL}s — Ctrl+C para detener\n")
    else:
        print(f"❌  Error de conexión: {rc}")

# ─── MAIN LOOP ───────────────────────────────────────────────────────────────

def main():
    client = mqtt.Client(mqtt.CallbackAPIVersion.VERSION2)
    client.on_connect = on_connect
    client.connect(BROKER_HOST, BROKER_PORT, keepalive=60)
    client.loop_start()

    time.sleep(1)
    cycle = 0

    try:
        while True:
            cycle += 1
            print(f"─── Ciclo {cycle} | {datetime.now().strftime('%H:%M:%S')} ───")

            for v in VEHICLES:
                s = update_state(v["id"])

                # GPS
                gps = gps_payload(v, s)
                client.publish(f"samsara/vehicles/{v['id']}/gps",
                               json.dumps(gps), qos=1)

                # Engine
                eng = engine_payload(v, s)
                client.publish(f"samsara/vehicles/{v['id']}/engine",
                               json.dumps(eng), qos=1)

                # Alerts
                alerts = maybe_alert(v, s)
                for alert in alerts:
                    alert["vehicle_id"]   = v["id"]
                    alert["vehicle_name"] = v["name"]
                    alert["timestamp"]    = datetime.utcnow().isoformat() + "Z"
                    client.publish(f"samsara/vehicles/{v['id']}/alerts",
                                   json.dumps(alert), qos=1)
                    print(f"  🚨 ALERTA {alert['severity'].upper()}: "
                          f"{v['name']} — {alert['message']}")

                # Log en consola
                icon = "🚛" if s["engine_on"] else "🅿️ "
                print(f"  {icon} {v['name']:25s} | "
                      f"Speed: {s['speed']:3d} km/h | "
                      f"Fuel: {round(s['fuel'], 1):5.1f}% | "
                      f"GPS: {round(s['lat'],4)},{round(s['lon'],4)}")

            # Fleet summary cada 5 ciclos
            if cycle % 5 == 0:
                summary = fleet_summary()
                client.publish("samsara/fleet/summary",
                               json.dumps(summary), qos=1)
                print(f"\n  📊 FLEET SUMMARY — Activos: {summary['active']} | "
                      f"Moviéndose: {summary['moving']} | "
                      f"Fuel promedio: {summary['avg_fuel_pct']}%\n")

            print()
            time.sleep(INTERVAL)

    except KeyboardInterrupt:
        print("\n⏹  Simulador detenido.")
        client.loop_stop()
        client.disconnect()

if __name__ == "__main__":
    main()
