"""
Samsara TAM Dashboard — Real-time Web Interface
Flask + SocketIO + MQTT → UI en tiempo real

Requiere:
    pip install flask flask-socketio paho-mqtt requests

Uso:
    python dashboard.py
    Abre: http://IP_SERVIDOR:8080
"""

from flask import Flask, render_template_string
from flask_socketio import SocketIO
import paho.mqtt.client as mqtt
import requests
import threading
import json
import time
from datetime import datetime

# ─── CONFIG ──────────────────────────────────────────────────────────────────

API_BASE     = "http://localhost:5000"
BROKER_HOST  = "localhost"
BROKER_PORT  = 1883

app    = Flask(__name__)
app.config["SECRET_KEY"] = "samsara-tam-lab"
sio    = SocketIO(app, cors_allowed_origins="*", async_mode="threading")

# Estado en memoria
state = {
    "alerts":   [],
    "vehicles": {},
    "accounts": [],
    "events":   [],   # log de eventos recientes
}

MAX_EVENTS = 50

# ─── HTML TEMPLATE ───────────────────────────────────────────────────────────

HTML = """
<!DOCTYPE html>
<html lang="es">
<head>
<meta charset="UTF-8">
<meta name="viewport" content="width=device-width, initial-scale=1.0">
<title>Samsara TAM Dashboard</title>
<script src="https://cdnjs.cloudflare.com/ajax/libs/socket.io/4.7.2/socket.io.min.js"></script>
<style>
  * { margin: 0; padding: 0; box-sizing: border-box; }

  :root {
    --bg:       #0a0e1a;
    --surface:  #111827;
    --border:   #1e2d40;
    --accent:   #00d4ff;
    --green:    #00e676;
    --yellow:   #ffb300;
    --red:      #ff1744;
    --text:     #e2e8f0;
    --muted:    #64748b;
    --font:     'SF Mono', 'Fira Code', 'Consolas', monospace;
  }

  body {
    background: var(--bg);
    color: var(--text);
    font-family: var(--font);
    font-size: 13px;
    min-height: 100vh;
  }

  /* ── HEADER ── */
  header {
    display: flex;
    align-items: center;
    justify-content: space-between;
    padding: 14px 24px;
    border-bottom: 1px solid var(--border);
    background: var(--surface);
  }
  .logo {
    display: flex;
    align-items: center;
    gap: 10px;
    font-size: 15px;
    font-weight: 700;
    letter-spacing: 0.08em;
    color: var(--accent);
  }
  .logo span { color: var(--text); font-weight: 400; }
  .conn-badge {
    display: flex;
    align-items: center;
    gap: 6px;
    font-size: 11px;
    color: var(--muted);
  }
  .dot {
    width: 7px; height: 7px;
    border-radius: 50%;
    background: var(--red);
    transition: background 0.3s;
  }
  .dot.live { background: var(--green); animation: pulse 2s infinite; }
  @keyframes pulse {
    0%,100% { opacity: 1; }
    50%      { opacity: 0.4; }
  }
  #clock { color: var(--muted); font-size: 11px; }

  /* ── LAYOUT ── */
  main {
    display: grid;
    grid-template-columns: 1fr 1fr 1fr;
    grid-template-rows: auto auto 1fr;
    gap: 1px;
    background: var(--border);
    height: calc(100vh - 53px);
  }

  .panel {
    background: var(--bg);
    padding: 16px;
    overflow: hidden;
    display: flex;
    flex-direction: column;
    gap: 12px;
  }
  .panel.span2 { grid-column: span 2; }
  .panel.full  { grid-column: span 3; }

  .panel-title {
    font-size: 10px;
    font-weight: 700;
    letter-spacing: 0.12em;
    text-transform: uppercase;
    color: var(--muted);
    border-bottom: 1px solid var(--border);
    padding-bottom: 8px;
  }

  /* ── STAT CARDS ── */
  .stats-row {
    display: grid;
    grid-template-columns: repeat(4, 1fr);
    gap: 8px;
  }
  .stat {
    background: var(--surface);
    border: 1px solid var(--border);
    border-radius: 6px;
    padding: 12px;
    text-align: center;
  }
  .stat-val {
    font-size: 28px;
    font-weight: 700;
    line-height: 1;
    margin-bottom: 4px;
  }
  .stat-label { font-size: 10px; color: var(--muted); letter-spacing: 0.08em; }
  .green { color: var(--green); }
  .yellow { color: var(--yellow); }
  .red { color: var(--red); }
  .accent { color: var(--accent); }

  /* ── VEHICLE TABLE ── */
  .vehicle-grid { overflow-y: auto; flex: 1; }
  table { width: 100%; border-collapse: collapse; }
  th {
    font-size: 10px;
    color: var(--muted);
    text-align: left;
    padding: 6px 8px;
    border-bottom: 1px solid var(--border);
    position: sticky; top: 0;
    background: var(--bg);
    letter-spacing: 0.06em;
  }
  td { padding: 7px 8px; border-bottom: 1px solid var(--border); }
  tr:hover td { background: var(--surface); }

  .badge {
    display: inline-block;
    padding: 2px 7px;
    border-radius: 3px;
    font-size: 10px;
    font-weight: 700;
    letter-spacing: 0.06em;
  }
  .badge-green  { background: #00e67622; color: var(--green); }
  .badge-yellow { background: #ffb30022; color: var(--yellow); }
  .badge-red    { background: #ff174422; color: var(--red); }
  .badge-gray   { background: #64748b22; color: var(--muted); }

  /* ── FUEL BAR ── */
  .fuel-bar {
    width: 60px; height: 6px;
    background: var(--border);
    border-radius: 3px;
    overflow: hidden;
    display: inline-block;
    vertical-align: middle;
    margin-right: 4px;
  }
  .fuel-fill { height: 100%; border-radius: 3px; transition: width 0.5s; }

  /* ── ACCOUNTS ── */
  .account-list { overflow-y: auto; flex: 1; display: flex; flex-direction: column; gap: 6px; }
  .account-row {
    background: var(--surface);
    border: 1px solid var(--border);
    border-radius: 6px;
    padding: 10px 12px;
    display: flex;
    align-items: center;
    justify-content: space-between;
    gap: 8px;
  }
  .account-name { font-weight: 600; font-size: 12px; flex: 1; }
  .account-meta { font-size: 10px; color: var(--muted); margin-top: 2px; }
  .adoption-bar {
    width: 80px; height: 4px;
    background: var(--border);
    border-radius: 2px;
    overflow: hidden;
  }
  .adoption-fill { height: 100%; border-radius: 2px; }

  /* ── ALERTS LOG ── */
  .alert-log { overflow-y: auto; flex: 1; display: flex; flex-direction: column; gap: 4px; }
  .alert-item {
    display: flex;
    align-items: flex-start;
    gap: 10px;
    padding: 8px 10px;
    background: var(--surface);
    border-left: 3px solid var(--border);
    border-radius: 0 4px 4px 0;
    animation: slideIn 0.3s ease;
  }
  @keyframes slideIn {
    from { opacity: 0; transform: translateX(-8px); }
    to   { opacity: 1; transform: translateX(0); }
  }
  .alert-item.critical { border-left-color: var(--red); }
  .alert-item.warning  { border-left-color: var(--yellow); }
  .alert-item.info     { border-left-color: var(--accent); }
  .alert-item.mqtt     { border-left-color: #7c3aed; }
  .alert-time  { color: var(--muted); font-size: 10px; white-space: nowrap; min-width: 55px; }
  .alert-body  { flex: 1; }
  .alert-type  { font-size: 10px; font-weight: 700; letter-spacing: 0.06em; margin-bottom: 2px; }
  .alert-msg   { font-size: 11px; color: var(--text); }
  .alert-src   { font-size: 10px; color: var(--muted); }

  /* ── EVENT LOG ── */
  .event-log { overflow-y: auto; flex: 1; font-size: 11px; }
  .event-line {
    padding: 3px 0;
    border-bottom: 1px solid #ffffff08;
    display: flex;
    gap: 10px;
  }
  .event-ts  { color: var(--muted); min-width: 55px; }
  .event-topic { color: #7c3aed; min-width: 120px; overflow: hidden; text-overflow: ellipsis; white-space: nowrap; }
  .event-data  { color: var(--text); overflow: hidden; text-overflow: ellipsis; white-space: nowrap; }
</style>
</head>
<body>

<header>
  <div class="logo">⬡ SAMSARA <span>TAM DASHBOARD</span></div>
  <div style="display:flex;gap:20px;align-items:center">
    <div class="conn-badge"><div class="dot" id="dot"></div><span id="conn-status">Conectando...</span></div>
    <div id="clock">--:--:--</div>
  </div>
</header>

<main>

  <!-- ROW 1: Stats -->
  <div class="panel full" style="flex-direction:row;align-items:center;padding:12px 20px;gap:16px;">
    <span class="panel-title" style="border:none;padding:0;white-space:nowrap">FLEET LIVE</span>
    <div class="stats-row" style="flex:1">
      <div class="stat"><div class="stat-val accent" id="s-total">—</div><div class="stat-label">VEHÍCULOS</div></div>
      <div class="stat"><div class="stat-val green"  id="s-active">—</div><div class="stat-label">ACTIVOS</div></div>
      <div class="stat"><div class="stat-val yellow" id="s-alerts">—</div><div class="stat-label">ALERTAS</div></div>
      <div class="stat"><div class="stat-val red"    id="s-critical">—</div><div class="stat-label">CRÍTICAS</div></div>
    </div>
  </div>

  <!-- ROW 2: Vehicles + Accounts -->
  <div class="panel span2">
    <div class="panel-title">TELEMETRÍA EN TIEMPO REAL</div>
    <div class="vehicle-grid">
      <table>
        <thead>
          <tr>
            <th>UNIDAD</th>
            <th>CONDUCTOR</th>
            <th>ESTADO</th>
            <th>VEL</th>
            <th>COMBUSTIBLE</th>
            <th>RPM</th>
            <th>TEMP</th>
          </tr>
        </thead>
        <tbody id="vehicle-tbody">
          <tr><td colspan="7" style="color:var(--muted);text-align:center;padding:20px">Esperando telemetría...</td></tr>
        </tbody>
      </table>
    </div>
  </div>

  <div class="panel">
    <div class="panel-title">SALUD DE CUENTAS</div>
    <div class="account-list" id="account-list">
      <div style="color:var(--muted);text-align:center;padding:20px">Cargando cuentas...</div>
    </div>
  </div>

  <!-- ROW 3: Alerts + MQTT log -->
  <div class="panel span2">
    <div class="panel-title">ALERTAS ACTIVAS <span id="alert-count" style="color:var(--muted)"></span></div>
    <div class="alert-log" id="alert-log"></div>
  </div>

  <div class="panel">
    <div class="panel-title">MQTT EVENT STREAM</div>
    <div class="event-log" id="event-log"></div>
  </div>

</main>

<script>
const socket = io();
let alertCount = 0;

// ── Clock ──
setInterval(() => {
  document.getElementById('clock').textContent =
    new Date().toLocaleTimeString('es-MX', {hour12: false});
}, 1000);

// ── Connection ──
socket.on('connect', () => {
  document.getElementById('dot').classList.add('live');
  document.getElementById('conn-status').textContent = 'EN VIVO';
});
socket.on('disconnect', () => {
  document.getElementById('dot').classList.remove('live');
  document.getElementById('conn-status').textContent = 'Desconectado';
});

// ── Fleet stats ──
socket.on('fleet_stats', d => {
  document.getElementById('s-total').textContent    = d.total;
  document.getElementById('s-active').textContent   = d.active;
  document.getElementById('s-alerts').textContent   = d.alerts;
  document.getElementById('s-critical').textContent = d.critical;
});

// ── Vehicle telemetry ──
socket.on('vehicle_update', vehicles => {
  const tbody = document.getElementById('vehicle-tbody');
  if (!vehicles.length) return;
  tbody.innerHTML = vehicles.map(v => {
    const eng = v.engine || {};
    const gps = v.gps || {};
    const on  = eng.engine_on;
    const fuel = eng.fuel_level_pct || 0;
    const fuelColor = fuel > 30 ? '#00e676' : fuel > 15 ? '#ffb300' : '#ff1744';
    const speed = gps.speed_kmh || 0;
    const speedColor = speed > 100 ? 'red' : speed > 80 ? 'yellow' : '';
    const statusBadge = on
      ? `<span class="badge badge-green">ON</span>`
      : `<span class="badge badge-gray">OFF</span>`;
    return `<tr>
      <td style="font-weight:600">${v.vehicle_name || v.id}</td>
      <td style="color:var(--muted)">${v.driver || '—'}</td>
      <td>${statusBadge}</td>
      <td class="${speedColor}">${speed} <span style="color:var(--muted)">km/h</span></td>
      <td>
        <div class="fuel-bar"><div class="fuel-fill" style="width:${fuel}%;background:${fuelColor}"></div></div>
        ${fuel.toFixed(0)}%
      </td>
      <td style="color:var(--muted)">${eng.rpm || 0}</td>
      <td>${eng.coolant_temp || '—'}°</td>
    </tr>`;
  }).join('');
});

// ── Accounts ──
socket.on('accounts_update', accounts => {
  const list = document.getElementById('account-list');
  list.innerHTML = accounts.map(a => {
    const statusMap = {healthy:'green',at_risk:'yellow',critical:'red'};
    const c = statusMap[a.health_status] || 'muted';
    const icons = {healthy:'✅',at_risk:'⚠️',critical:'🚨'};
    const adoptColor = a.adoption_score >= 70 ? '#00e676' : a.adoption_score >= 50 ? '#ffb300' : '#ff1744';
    return `<div class="account-row">
      <div style="flex:1">
        <div class="account-name">${icons[a.health_status] || ''} ${a.name}</div>
        <div class="account-meta">${a.vehicles} unidades · ${a.open_tickets} tickets · ${a.last_contact_days}d sin contacto</div>
      </div>
      <div style="text-align:right">
        <div class="${c}" style="font-size:12px;font-weight:700;margin-bottom:4px">${a.adoption_score}%</div>
        <div class="adoption-bar"><div class="adoption-fill" style="width:${a.adoption_score}%;background:${adoptColor}"></div></div>
      </div>
    </div>`;
  }).join('');
});

// ── Alerts ──
socket.on('new_alert', a => {
  alertCount++;
  document.getElementById('alert-count').textContent = `(${alertCount})`;
  const log = document.getElementById('alert-log');
  const t = new Date().toLocaleTimeString('es-MX',{hour12:false,hour:'2-digit',minute:'2-digit',second:'2-digit'});
  const colorMap = {critical:'red',warning:'yellow',info:'accent'};
  const c = colorMap[a.severity] || 'muted';
  const div = document.createElement('div');
  div.className = `alert-item ${a.severity || ''}`;
  div.innerHTML = `
    <div class="alert-time">${t}</div>
    <div class="alert-body">
      <div class="alert-type ${c}">${(a.type||'ALERT').toUpperCase()} · <span style="color:var(--muted)">${a.severity?.toUpperCase()}</span></div>
      <div class="alert-msg">${a.message || ''}</div>
      <div class="alert-src">${a.vehicle_name || a.vehicle_id || ''}</div>
    </div>`;
  log.prepend(div);
  if (log.children.length > 30) log.lastElementChild.remove();
});

// ── MQTT stream ──
socket.on('mqtt_event', e => {
  const log = document.getElementById('event-log');
  const parts = e.topic.split('/');
  const shortTopic = parts.slice(-2).join('/');
  const div = document.createElement('div');
  div.className = 'event-line';
  div.innerHTML = `
    <span class="event-ts">${e.time}</span>
    <span class="event-topic">${shortTopic}</span>
    <span class="event-data">${e.preview}</span>`;
  log.prepend(div);
  if (log.children.length > MAX_EVENTS) log.lastElementChild.remove();
});
</script>
</body>
</html>
"""

# ─── API HELPERS ─────────────────────────────────────────────────────────────

def fetch_accounts():
    try:
        accounts = requests.get(f"{API_BASE}/accounts", timeout=3).json()["data"]
        result = []
        for a in accounts:
            h = requests.get(f"{API_BASE}/accounts/{a['id']}/health", timeout=3).json()
            result.append(h)
        return result
    except Exception:
        return []

def fetch_vehicles():
    try:
        return requests.get(f"{API_BASE}/fleet/vehicles/stats", timeout=3).json()["data"]
    except Exception:
        return []

def fetch_alerts():
    try:
        all_a      = requests.get(f"{API_BASE}/alerts", timeout=3).json()["data"]
        critical_a = requests.get(f"{API_BASE}/alerts?severity=critical", timeout=3).json()["data"]
        return all_a, critical_a
    except Exception:
        return [], []

# ─── BACKGROUND THREAD: polling API ──────────────────────────────────────────

def poll_api():
    while True:
        try:
            vehicles        = fetch_vehicles()
            accounts        = fetch_accounts()
            alerts, critical = fetch_alerts()

            sio.emit("vehicle_update", vehicles)
            sio.emit("accounts_update", accounts)
            sio.emit("fleet_stats", {
                "total":    len(vehicles),
                "active":   sum(1 for v in vehicles if v["engine"]["engine_on"]),
                "alerts":   len(alerts),
                "critical": len(critical),
            })
            for a in critical:
                sio.emit("new_alert", a)

        except Exception as e:
            print(f"[poll_api] error: {e}")

        time.sleep(5)

# ─── BACKGROUND THREAD: MQTT subscriber ──────────────────────────────────────

def on_mqtt_message(client, userdata, msg):
    topic   = msg.topic
    payload = msg.payload.decode("utf-8", errors="ignore")

    try:
        data = json.loads(payload)
    except Exception:
        data = {}

    # Preview corto para el event stream
    preview_keys = ["speed_kmh", "fuel_pct", "rpm", "type", "message", "moving"]
    preview_parts = [f"{k}:{data[k]}" for k in preview_keys if k in data]
    preview = "  ".join(preview_parts[:3]) or payload[:60]

    t = datetime.now().strftime("%H:%M:%S")
    sio.emit("mqtt_event", {"topic": topic, "time": t, "preview": preview})

    # Si es alerta MQTT, emitir como alerta
    if "/alerts" in topic and data:
        sio.emit("new_alert", data)

def on_mqtt_connect(client, userdata, flags, rc, properties=None):
    if rc == 0:
        client.subscribe("samsara/#")
        print("✅  MQTT suscrito a samsara/#")

def start_mqtt():
    client = mqtt.Client(mqtt.CallbackAPIVersion.VERSION2)
    client.on_connect = on_mqtt_connect
    client.on_message = on_mqtt_message
    try:
        client.connect(BROKER_HOST, BROKER_PORT, keepalive=60)
        client.loop_forever()
    except Exception as e:
        print(f"[MQTT] no se pudo conectar: {e}")

# ─── ROUTES ──────────────────────────────────────────────────────────────────

@app.route("/")
def index():
    return render_template_string(HTML)

# ─── MAIN ─────────────────────────────────────────────────────────────────────

if __name__ == "__main__":
    print("\n🚛  Samsara TAM Dashboard arrancando...")
    print(f"    API:     {API_BASE}")
    print(f"    MQTT:    {BROKER_HOST}:{BROKER_PORT}")
    print(f"    Web UI:  http://0.0.0.0:8080\n")

    threading.Thread(target=poll_api,   daemon=True).start()
    threading.Thread(target=start_mqtt, daemon=True).start()

    sio.run(app, host="0.0.0.0", port=8081, debug=False)
