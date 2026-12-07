import os, sqlite3, hashlib, secrets, uuid, json, zipfile
from datetime import datetime, timezone
from functools import wraps
from flask import Flask, request, jsonify, render_template, session, redirect, url_for, flash, send_file
from io import BytesIO

APP_DIR = os.path.dirname(os.path.abspath(__file__))
DB_PATH = os.environ.get("DATABASE_PATH", os.path.join(APP_DIR, "xp_tracker.db"))
app = Flask(__name__)
app.secret_key = os.environ.get("FLASK_SECRET", "change-this-secret-before-deploying")

def db():
    conn = sqlite3.connect(DB_PATH)
    conn.row_factory = sqlite3.Row
    return conn

def init_db():
    with db() as con:
        con.execute("""CREATE TABLE IF NOT EXISTS api_keys (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            key_hash TEXT UNIQUE NOT NULL,
            label TEXT NOT NULL,
            created_at TEXT NOT NULL,
            active INTEGER NOT NULL DEFAULT 1
        )""")
        con.execute("""CREATE TABLE IF NOT EXISTS xp_events (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            event_id TEXT UNIQUE NOT NULL,
            key_hash TEXT NOT NULL,
            xp INTEGER NOT NULL,
            created_at TEXT NOT NULL
        )""")

def hash_key(key):
    return hashlib.sha256(key.encode("utf-8")).hexdigest()

def find_key(key):
    if not key:
        return None
    with db() as con:
        return con.execute("SELECT * FROM api_keys WHERE key_hash=? AND active=1",
                           (hash_key(key),)).fetchone()

def get_request_key():
    auth = request.headers.get("Authorization", "")
    if auth.lower().startswith("bearer "):
        return auth[7:].strip()
    return request.args.get("key") or request.headers.get("X-API-Key")

def admin_required(fn):
    @wraps(fn)
    def wrapper(*args, **kwargs):
        if not session.get("admin_ok"):
            return redirect(url_for("admin_login"))
        return fn(*args, **kwargs)
    return wrapper

@app.get("/")
def home():
    return render_template("index.html")

@app.post("/api/xp")
def report_xp():
    key = find_key(get_request_key())
    if not key:
        return jsonify(error="Key inválida ou desativada."), 401
    data = request.get_json(silent=True) or {}
    try:
        xp = int(data.get("xp", 0))
    except (TypeError, ValueError):
        return jsonify(error="XP precisa ser um número inteiro."), 400
    if xp <= 0 or xp > 100000:
        return jsonify(error="Valor de XP fora do intervalo permitido."), 400
    event_id = str(data.get("event_id") or uuid.uuid4())
    created = datetime.now(timezone.utc).isoformat()
    try:
        with db() as con:
            con.execute("INSERT INTO xp_events(event_id,key_hash,xp,created_at) VALUES(?,?,?,?)",
                        (event_id, key["key_hash"], xp, created))
    except sqlite3.IntegrityError:
        return jsonify(ok=True, duplicate=True), 200
    return jsonify(ok=True, xp=xp), 201

@app.get("/api/stats")
def stats():
    key = find_key(get_request_key())
    if not key:
        return jsonify(error="Informe uma key válida."), 401
    with db() as con:
        total = con.execute("SELECT COALESCE(SUM(xp),0) n FROM xp_events WHERE key_hash=?",
                            (key["key_hash"],)).fetchone()["n"]
        events = con.execute("""SELECT xp,created_at FROM xp_events
                                WHERE key_hash=? ORDER BY id DESC LIMIT 30""",
                             (key["key_hash"],)).fetchall()
        count = con.execute("SELECT COUNT(*) n FROM xp_events WHERE key_hash=?",
                            (key["key_hash"],)).fetchone()["n"]
    return jsonify(label=key["label"], total_xp=total, event_count=count,
                   events=[dict(e) for e in events])

@app.get("/admin/login")
def admin_login():
    return render_template("admin_login.html")

@app.post("/admin/login")
def admin_login_post():
    expected = os.environ.get("ADMIN_PASSWORD", "")
    if not expected:
        flash("Configure ADMIN_PASSWORD nas variáveis do servidor antes de entrar.")
        return redirect(url_for("admin_login"))
    if request.form.get("password") == expected:
        session["admin_ok"] = True
        return redirect(url_for("admin"))
    flash("Senha incorreta.")
    return redirect(url_for("admin_login"))

@app.post("/admin/logout")
def admin_logout():
    session.clear()
    return redirect(url_for("home"))

@app.get("/admin")
@admin_required
def admin():
    with db() as con:
        keys = con.execute("""SELECT label,created_at,active,
            (SELECT COUNT(*) FROM xp_events e WHERE e.key_hash=k.key_hash) event_count,
            (SELECT COALESCE(SUM(xp),0) FROM xp_events e WHERE e.key_hash=k.key_hash) total_xp
            FROM api_keys k ORDER BY id DESC""").fetchall()
    return render_template("admin.html", keys=keys)

@app.post("/admin/keys")
@admin_required
def create_key():
    label = (request.form.get("label") or "Usuário").strip()[:50]
    raw_key = "XP-" + secrets.token_urlsafe(24)
    with db() as con:
        con.execute("INSERT INTO api_keys(key_hash,label,created_at,active) VALUES(?,?,?,1)",
                    (hash_key(raw_key), label, datetime.now(timezone.utc).isoformat()))
    return render_template("key_created.html", key=raw_key, label=label)

@app.post("/admin/keys/disable")
@admin_required
def disable_key():
    label = (request.form.get("label") or "").strip()
    with db() as con:
        con.execute("UPDATE api_keys SET active=0 WHERE label=? AND active=1", (label,))
    flash("Keys ativas com esse nome foram desativadas.")
    return redirect(url_for("admin"))

@app.post("/download-agent")
def download_agent():
    data = request.get_json(silent=True) or {}
    raw_key = data.get("key", "")
    key = find_key(raw_key)
    if not key:
        return jsonify(error="Key inválida ou desativada."), 401
    package = BytesIO()
    config = {"api_url": request.url_root.rstrip("/"), "api_key": raw_key,
              "capture": {"left": 720, "top": 300, "width": 220, "height": 90}, "cooldown": 2.0}
    with zipfile.ZipFile(package, "w", zipfile.ZIP_DEFLATED) as zf:
        with open(os.path.join(APP_DIR, "agent.py"), encoding="utf-8") as source:
            zf.writestr("XP-Tracker/agent.py", source.read())
        with open(os.path.join(APP_DIR, "fortnite_auto_v4.py"), encoding="utf-8") as source:
            zf.writestr("XP-Tracker/fortnite_auto_v4.py", source.read())
        zf.writestr("XP-Tracker/config.json", json.dumps(config, indent=2, ensure_ascii=False))
        zf.writestr("XP-Tracker/requirements-agent.txt",
                    "requests>=2.31\nmss>=9.0\npytesseract>=0.3.10\nPillow>=10.0\npyautogui>=0.9.54\nkeyboard>=0.13.5\n")
        zf.writestr("XP-Tracker/iniciar.bat",
                    "@echo off\ncd /d %~dp0\npy -m pip install -r requirements-agent.txt\npy fortnite_auto_v4.py\npause\n")
        zf.writestr("XP-Tracker/LEIA-ME.txt",
                    "Execute iniciar.bat para abrir o Fortnite Auto V4 (Macro + XP Counter). "
                    "Instale o Tesseract OCR no Windows antes de iniciar.\n"
                    "O config.json contém sua key pessoal: não compartilhe este ZIP.\n"
                    "Use automações somente onde forem permitidas.\n")
    package.seek(0)
    return send_file(package, mimetype="application/zip", as_attachment=True,
                     download_name="Fortnite-Auto-V4-XP-Tracker.zip")

@app.get("/health")
def health():
    return jsonify(status="ok")

init_db()

if __name__ == "__main__":
    app.run(host="0.0.0.0", port=int(os.environ.get("PORT", 5000)), debug=False)
