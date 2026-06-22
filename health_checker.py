"""
Account Health Checker — TAM Lab
Consulta la Fake Samsara API y genera reporte de salud de cuentas
como lo haría un TAM en un EBR o revisión semanal.

Uso:
    python health_checker.py              # reporte completo
    python health_checker.py --account acc-004   # cuenta específica
    python health_checker.py --critical   # solo cuentas en riesgo
"""

import requests
import argparse
import json
from datetime import datetime

# ─── CONFIG ──────────────────────────────────────────────────────────────────

API_BASE = "http://localhost:5000"

# Colores ANSI
RED    = "\033[91m"
YELLOW = "\033[93m"
GREEN  = "\033[92m"
BLUE   = "\033[94m"
BOLD   = "\033[1m"
RESET  = "\033[0m"

# ─── API CALLS ───────────────────────────────────────────────────────────────

def get_accounts():
    r = requests.get(f"{API_BASE}/accounts")
    r.raise_for_status()
    return r.json()["data"]

def get_account_health(account_id):
    r = requests.get(f"{API_BASE}/accounts/{account_id}/health")
    r.raise_for_status()
    return r.json()

def get_alerts():
    r = requests.get(f"{API_BASE}/alerts")
    r.raise_for_status()
    return r.json()["data"]

def get_critical_alerts():
    r = requests.get(f"{API_BASE}/alerts?severity=critical")
    r.raise_for_status()
    return r.json()["data"]

def get_vehicles():
    r = requests.get(f"{API_BASE}/fleet/vehicles/stats")
    r.raise_for_status()
    return r.json()["data"]

def get_drivers():
    r = requests.get(f"{API_BASE}/drivers")
    r.raise_for_status()
    return r.json()["data"]

# ─── DISPLAY HELPERS ─────────────────────────────────────────────────────────

def status_color(status):
    return {
        "healthy":  GREEN,
        "at_risk":  YELLOW,
        "critical": RED,
    }.get(status, RESET)

def status_icon(status):
    return {
        "healthy":  "✅",
        "at_risk":  "⚠️ ",
        "critical": "🚨",
    }.get(status, "❓")

def severity_color(severity):
    return {
        "critical": RED,
        "warning":  YELLOW,
        "info":     BLUE,
    }.get(severity, RESET)

def bar(value, max_val=100, width=20):
    filled = int((value / max_val) * width)
    color = GREEN if value >= 70 else YELLOW if value >= 50 else RED
    return f"{color}{'█' * filled}{'░' * (width - filled)}{RESET} {value}%"

def print_header(title):
    print(f"\n{BOLD}{'═' * 60}{RESET}")
    print(f"{BOLD}  {title}{RESET}")
    print(f"{BOLD}{'═' * 60}{RESET}")

def print_section(title):
    print(f"\n{BLUE}{BOLD}── {title} {'─' * (50 - len(title))}{RESET}")

# ─── REPORT FUNCTIONS ────────────────────────────────────────────────────────

def print_account_card(health):
    color  = status_color(health["health_status"])
    icon   = status_icon(health["health_status"])
    status = health["health_status"].upper()

    print(f"\n  {icon}  {BOLD}{health['name']}{RESET}  {color}[{status}]{RESET}")
    print(f"     ID: {health['id']} | Vehículos: {health['vehicles']} | Conductores: {health['drivers']}")
    print(f"     Adoption:      {bar(health['adoption_score'])}")
    print(f"     Tickets abiertos: {health['open_tickets']}")
    print(f"     Último contacto:  hace {health['last_contact_days']} días")

    flags = [f for f in health.get("risk_flags", []) if f]
    if flags:
        print(f"     {RED}Riesgos:{RESET}", " | ".join(flags))

    action_color = RED if health["health_status"] == "critical" else YELLOW if health["health_status"] == "at_risk" else GREEN
    print(f"     {action_color}→ {health['recommended_action']}{RESET}")

def print_fleet_summary(vehicles, drivers):
    active  = sum(1 for v in vehicles if v["engine"]["engine_on"])
    moving  = sum(1 for v in vehicles if v["engine"]["engine_on"] and v["gps"]["speed_kmh"] > 5)
    low_fuel = [v for v in vehicles if v["engine"]["fuel_level_pct"] < 20]
    speeding = [v for v in vehicles if v["gps"]["speed_kmh"] > 100]

    driving_drivers = sum(1 for d in drivers if d["status"] == "driving")
    on_duty_drivers = sum(1 for d in drivers if d["status"] == "on_duty")

    print(f"\n  Vehículos activos:  {active}/{len(vehicles)}")
    print(f"  Vehículos en ruta:  {moving}")
    print(f"  Conductores activos: {driving_drivers + on_duty_drivers}/{len(drivers)}")

    if low_fuel:
        print(f"\n  {YELLOW}⛽ Combustible bajo (<20%):{RESET}")
        for v in low_fuel:
            print(f"     • {v['vehicle_name']} — {v['engine']['fuel_level_pct']}%")

    if speeding:
        print(f"\n  {YELLOW}🚨 Exceso de velocidad (>100 km/h):{RESET}")
        for v in speeding:
            print(f"     • {v['vehicle_name']} — {v['gps']['speed_kmh']} km/h")

def print_alerts_summary(alerts, critical_alerts):
    total    = len(alerts)
    critical = len(critical_alerts)
    warnings = total - critical

    print(f"\n  Total alertas activas: {total}")
    print(f"  {RED}Críticas: {critical}{RESET}  |  {YELLOW}Warnings: {warnings}{RESET}")

    if critical_alerts:
        print(f"\n  {RED}{BOLD}Alertas críticas:{RESET}")
        for a in critical_alerts:
            print(f"     🚨 [{a['vehicle_id']}] {a['type'].upper()} — {a['message']}")

def print_portfolio_summary(accounts_health):
    healthy  = sum(1 for a in accounts_health if a["health_status"] == "healthy")
    at_risk  = sum(1 for a in accounts_health if a["health_status"] == "at_risk")
    critical = sum(1 for a in accounts_health if a["health_status"] == "critical")
    total    = len(accounts_health)

    avg_adoption = round(sum(a["adoption_score"] for a in accounts_health) / total, 1)
    total_tickets = sum(a["open_tickets"] for a in accounts_health)

    print(f"\n  Portfolio: {total} cuentas")
    print(f"  {GREEN}✅ Healthy: {healthy}{RESET}  |  {YELLOW}⚠️  At Risk: {at_risk}{RESET}  |  {RED}🚨 Critical: {critical}{RESET}")
    print(f"  Adoption promedio: {bar(avg_adoption)}")
    print(f"  Tickets abiertos totales: {total_tickets}")

    if critical > 0:
        print(f"\n  {RED}{BOLD}⚠️  ACCIÓN REQUERIDA: {critical} cuenta(s) en estado crítico{RESET}")

# ─── MAIN ─────────────────────────────────────────────────────────────────────

def main():
    parser = argparse.ArgumentParser(description="Samsara TAM Account Health Checker")
    parser.add_argument("--account",  help="ID de cuenta específica (ej: acc-004)")
    parser.add_argument("--critical", action="store_true", help="Solo cuentas críticas/at-risk")
    parser.add_argument("--json",     action="store_true", help="Output en JSON")
    args = parser.parse_args()

    now = datetime.now().strftime("%Y-%m-%d %H:%M:%S")

    # ── Cuenta específica ──
    if args.account:
        health = get_account_health(args.account)
        if args.json:
            print(json.dumps(health, indent=2, ensure_ascii=False))
            return
        print_header(f"Account Health — {health['name']}")
        print_account_card(health)
        print()
        return

    # ── Reporte completo ──
    accounts        = get_accounts()
    accounts_health = [get_account_health(a["id"]) for a in accounts]
    alerts          = get_alerts()
    critical_alerts = get_critical_alerts()
    vehicles        = get_vehicles()
    drivers         = get_drivers()

    if args.json:
        print(json.dumps({
            "generated_at":    now,
            "accounts":        accounts_health,
            "alerts":          alerts,
            "critical_alerts": critical_alerts,
        }, indent=2, ensure_ascii=False))
        return

    print_header(f"TAM Weekly Health Report — {now}")

    # Portfolio summary
    print_section("PORTFOLIO OVERVIEW")
    print_portfolio_summary(accounts_health)

    # Fleet summary
    print_section("FLEET STATUS")
    print_fleet_summary(vehicles, drivers)

    # Alerts
    print_section("ALERTAS ACTIVAS")
    print_alerts_summary(alerts, critical_alerts)

    # Accounts detail
    filter_status = ["at_risk", "critical"] if args.critical else ["healthy", "at_risk", "critical"]
    filtered = [a for a in accounts_health if a["health_status"] in filter_status]

    title = "CUENTAS EN RIESGO" if args.critical else "DETALLE DE CUENTAS"
    print_section(title)
    for health in sorted(filtered, key=lambda x: x["adoption_score"]):
        print_account_card(health)

    print(f"\n{BOLD}{'═' * 60}{RESET}\n")

if __name__ == "__main__":
    main()
