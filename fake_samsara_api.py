"""
Fake Samsara API — TAM Lab
Simula endpoints reales de Samsara Connected Operations Cloud
"""

from flask import Flask, jsonify, request
from datetime import datetime, timedelta
import random

app = Flask(__name__)

# ─── DATA ────────────────────────────────────────────────────────────────────

VEHICLES = [
    {"id": "vh-001", "name": "Unidad 01 - Kenworth T680", "vin": "1XKWDB0X1DJ123456", "license_plate": "MX-TRK-001", "status": "active"},
    {"id": "vh-002", "name": "Unidad 02 - Freightliner Cascadia", "vin": "3AKJGLD55DSAJ7890", "license_plate": "MX-TRK-002", "status": "active"},
    {"id": "vh-003", "name": "Unidad 03 - Peterbilt 579", "vin": "2NP2HM7X4JM456789", "license_plate": "MX-TRK-003", "status": "inactive"},
    {"id": "vh-004", "name": "Unidad 04 - Volvo VNL", "vin": "4V4NC9EH3JN654321", "license_plate": "MX-TRK-004", "status": "active"},
    {"id": "vh-005", "name": "Unidad 05 - Mack Anthem", "vin": "1M1AN4GY5KM789012", "license_plate": "MX-TRK-005", "status": "active"},
]

DRIVERS = [
    {"id": "dr-001", "name": "Carlos Mendoza", "license": "CDL-MX-001", "status": "on_duty", "vehicle_id": "vh-001"},
    {"id": "dr-002", "name": "Jorge Ramirez",  "license": "CDL-MX-002", "status": "driving",  "vehicle_id": "vh-002"},
    {"id": "dr-003", "name": "Ana Torres",     "license": "CDL-MX-003", "status": "off_duty", "vehicle_id": None},
    {"id": "dr-004", "name": "Luis Herrera",   "license": "CDL-MX-004", "status": "driving",  "vehicle_id": "vh-004"},
    {"id": "dr-005", "name": "Maria Gutierrez","license": "CDL-MX-005", "status": "on_duty",  "vehicle_id": "vh-005"},
]

ALERTS = [
    {"id": "al-001", "vehicle_id": "vh-001", "type": "speeding",         "severity": "warning",  "message": "Velocidad 95 km/h en zona 80", "resolved": False},
    {"id": "al-002", "vehicle_id": "vh-002", "type": "harsh_braking",    "severity": "warning",  "message": "Frenado brusco detectado",      "resolved": False},
    {"id": "al-003", "vehicle_id": "vh-003", "type": "engine_fault",     "severity": "critical", "message": "DTC: P0301 - Falla cilindro 1", "resolved": False},
    {"id": "al-004", "vehicle_id": "vh-004", "type": "fatigue_detected", "severity": "critical", "message": "Fatiga del conductor detectada", "resolved": False},
    {"id": "al-005", "vehicle_id": "vh-001", "type": "geofence_exit",    "severity": "info",     "message": "Salida de geocerca CDMX Norte",  "resolved": True},
]

ACCOUNTS = [
    {"id": "acc-001", "name": "Transportes del Norte SA",    "vehicles": 5,  "drivers": 5, "adoption_score": 87, "open_tickets": 1, "last_contact_days": 3},
    {"id": "acc-002", "name": "Logística Express México",    "vehicles": 12, "drivers": 14,"adoption_score": 45, "open_tickets": 4, "last_contact_days": 21},
    {"id": "acc-003", "name": "Grupo Industrial Monterrey",  "vehicles": 8,  "drivers": 9, "adoption_score": 92, "open_tickets": 0, "last_contact_days": 7},
    {"id": "acc-004", "name": "Distribuidora Bajío",         "vehicles": 3,  "drivers": 3, "adoption_score": 31, "open_tickets": 6, "last_contact_days": 45},
    {"id": "acc-005", "name": "Fletes Pacífico Norte",       "vehicles": 20, "drivers": 22,"adoption_score": 78, "open_tickets": 2, "last_contact_days": 5},
]

# ─── HELPERS ─────────────────────────────────────────────────────────────────

def fake_gps():
    # Coordenadas aleatorias alrededor de CDMX
    return {
        "latitude":  19.4326 + random.uniform(-0.5, 0.5),
        "longitude": -99.1332 + random.uniform(-0.5, 0.5),
        "speed_kmh": random.randint(0, 110),
        "heading":   random.randint(0, 359),
        "timestamp": datetime.utcnow().isoformat() + "Z"
    }

def fake_engine_stats():
    return {
        "rpm":            random.randint(600, 2200),
        "fuel_level_pct": random.randint(10, 100),
        "engine_hours":   round(random.uniform(1000, 50000), 1),
        "odometer_km":    random.randint(50000, 800000),
        "engine_on":      random.choice([True, True, True, False]),
        "timestamp":      datetime.utcnow().isoformat() + "Z"
    }

# ─── ROUTES ──────────────────────────────────────────────────────────────────

@app.route("/")
def index():
    return jsonify({
        "api": "Fake Samsara API — TAM Lab",
        "version": "1.0",
        "endpoints": [
            "GET /fleet/vehicles",
            "GET /fleet/vehicles/stats",
            "GET /fleet/vehicles/<id>",
            "GET /drivers",
            "GET /alerts",
            "GET /alerts?severity=critical",
            "GET /accounts",
            "GET /accounts/<id>/health",
        ]
    })

@app.route("/fleet/vehicles")
def get_vehicles():
    return jsonify({"data": VEHICLES, "total": len(VEHICLES)})

@app.route("/fleet/vehicles/stats")
def get_vehicle_stats():
    stats = []
    for v in VEHICLES:
        stats.append({
            "vehicle_id":   v["id"],
            "vehicle_name": v["name"],
            "gps":          fake_gps(),
            "engine":       fake_engine_stats(),
        })
    return jsonify({"data": stats, "total": len(stats)})

@app.route("/fleet/vehicles/<vehicle_id>")
def get_vehicle(vehicle_id):
    v = next((v for v in VEHICLES if v["id"] == vehicle_id), None)
    if not v:
        return jsonify({"error": "Vehicle not found"}), 404
    return jsonify({**v, "gps": fake_gps(), "engine": fake_engine_stats()})

@app.route("/drivers")
def get_drivers():
    return jsonify({"data": DRIVERS, "total": len(DRIVERS)})

@app.route("/alerts")
def get_alerts():
    severity = request.args.get("severity")
    resolved = request.args.get("resolved", "false").lower() == "true"
    data = ALERTS
    if severity:
        data = [a for a in data if a["severity"] == severity]
    if not resolved:
        data = [a for a in data if not a["resolved"]]
    return jsonify({"data": data, "total": len(data)})

@app.route("/accounts")
def get_accounts():
    return jsonify({"data": ACCOUNTS, "total": len(ACCOUNTS)})

@app.route("/accounts/<account_id>/health")
def get_account_health(account_id):
    acc = next((a for a in ACCOUNTS if a["id"] == account_id), None)
    if not acc:
        return jsonify({"error": "Account not found"}), 404

    score = acc["adoption_score"]
    if score >= 80:
        status = "healthy"
    elif score >= 50:
        status = "at_risk"
    else:
        status = "critical"

    return jsonify({
        **acc,
        "health_status": status,
        "risk_flags": [
            "High open tickets" if acc["open_tickets"] >= 3 else None,
            "No contact 30+ days" if acc["last_contact_days"] >= 30 else None,
            "Low adoption" if acc["adoption_score"] < 50 else None,
        ],
        "recommended_action": (
            "Schedule EBR immediately" if status == "critical"
            else "Schedule check-in call" if status == "at_risk"
            else "Maintain cadence"
        )
    })

# ─── MAIN ─────────────────────────────────────────────────────────────────────

if __name__ == "__main__":
    print("\n🚛  Fake Samsara API corriendo en http://0.0.0.0:5000\n")
    app.run(host="0.0.0.0", port=5000, debug=True)
