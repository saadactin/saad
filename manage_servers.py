import os, yaml, logging, pyodbc
from flask import Blueprint, render_template, request, jsonify

manage_server_bp = Blueprint("manage_server", __name__, template_folder="templates")

CONFIG_PATH = os.path.join(os.path.dirname(__file__), "config/db_connections.yaml")

# ---------------- Config Helpers ----------------
def load_config():
    if os.path.exists(CONFIG_PATH):
        with open(CONFIG_PATH, "r") as f:
            return yaml.safe_load(f) or {}
    return {}

def save_config(config):
    with open(CONFIG_PATH, "w") as f:
        yaml.safe_dump(config, f, default_flow_style=False)
    logging.info("✅ Config saved successfully.")


# ---------------- Connection Helper ----------------
def test_sql_connection(server, port, username, password):
    """Try connecting to SQL Server to validate credentials."""
    conn_str = (
        "DRIVER={ODBC Driver 18 for SQL Server};"
        f"SERVER={server},{port};UID={username};PWD={password};"
        "TrustServerCertificate=yes;Encrypt=no;"
    )
    try:
        with pyodbc.connect(conn_str, timeout=5) as conn:
            cursor = conn.cursor()
            cursor.execute("SELECT 1")
        return True, None
    except Exception as e:
        logging.error(f"❌ Connection failed to {server}:{port} → {e}")
        return False, str(e)


# ---------------- Routes ----------------
@manage_server_bp.route("/manage-servers")
def manage_servers_page():
    """Render Manage Servers page with registered servers."""
    config = load_config()
    sqlservers = config.get("sqlservers", {})
    return render_template("manage_servers.html", sqlservers=sqlservers)


@manage_server_bp.route("/api/sqlservers/list")
def api_sqlservers_list():
    """Return JSON of all SQL servers."""
    config = load_config()
    return jsonify(config.get("sqlservers", {}))


@manage_server_bp.route("/api/sqlservers/add", methods=["POST"])
def api_sqlservers_add():
    """Add a new SQL server and test connection."""
    data = request.json or {}
    name = data.get("name")
    server = data.get("server")
    port = data.get("port", 1433)
    username = data.get("username")
    password = data.get("password")

    # Validation
    if not all([name, server, username, password]):
        return jsonify({"status": "error", "error": "Missing required fields"}), 400

    # Test connection
    ok, err = test_sql_connection(server, port, username, password)
    if not ok:
        return jsonify({"status": "error", "error": f"Connection failed: {err}"}), 400

    # Save config
    config = load_config()
    if "sqlservers" not in config:
        config["sqlservers"] = {}
    config["sqlservers"][name] = {
        "server": server,
        "port": port,
        "username": username,
        "password": password,
        "sync_mode": "hybrid",
        "check_new_databases": True,
        "skip_databases": []
    }
    save_config(config)

    return jsonify({"status": "ok", "message": f"Server {name} added successfully"})


@manage_server_bp.route("/api/sqlservers/delete/<server_name>", methods=["DELETE"])
def api_sqlservers_delete(server_name):
    """Delete a SQL server from config."""
    config = load_config()
    if "sqlservers" in config and server_name in config["sqlservers"]:
        del config["sqlservers"][server_name]
        save_config(config)
        return jsonify({"status": "ok", "message": f"Server {server_name} deleted"})
    return jsonify({"status": "error", "error": "Server not found"}), 404
