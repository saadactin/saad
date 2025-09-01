import logging
import threading
from flask import Flask, render_template, redirect, url_for, flash, jsonify
from manage_servers import manage_server_bp, load_config
from view_details_databases import list_all_databases, get_database_details

# Use the correct functions from hybrid_sync
from hybrid_sync import process_sql_server_hybrid, get_sql_connection, get_pg_engine, full_sync_database

# ---------------- Flask App Setup ----------------
app = Flask(__name__)
app.register_blueprint(manage_server_bp)
app.secret_key = "supersecretkey"  # required for flash messages

logging.basicConfig(level=logging.INFO)

# ---------------- Sync Status Tracker ----------------
sync_status = {}  # e.g., {'CompanyDB2': 'running', 'table_X': 'completed'}

# ---------------- Background Workers ----------------
def run_full_database_sync(server_name, srv, db_name):
    """Background task to sync full database."""
    try:
        sync_status[db_name] = "running"
        summary = process_sql_server_hybrid(server_name, srv, run_id="WEB_TRIGGER")
        sync_status[db_name] = f"completed: {summary}"
        app.logger.info(f"Full database sync completed: {summary}")
    except Exception as e:
        sync_status[db_name] = f"failed: {str(e)}"
        app.logger.error(f"Full database sync failed: {e}")

def run_table_sync(server_name, srv, db_name, table_name):
    """Background task to sync a single table."""
    key = f"{db_name}.{table_name}"
    try:
        sync_status[key] = "running"
        conn = get_sql_connection(srv, database=db_name)
        pg_engine = get_pg_engine()  # get Postgres engine
        tables_to_sync = [(table_name.split('.')[0], table_name.split('.')[1]) if '.' in table_name else (db_name, table_name)]
        processed, success, failed, rows = full_sync_database(
            conn,
            db_name,
            srv,
            server_clean='web_trigger',
            output_dir='./data/sqlserver_exports',
            pg_engine=pg_engine,
            tables_to_sync=tables_to_sync  # sync only this table
        )
        conn.close()
        sync_status[key] = f"completed: {rows} rows"
        app.logger.info(f"Table sync completed: {table_name}, rows: {rows}")
    except Exception as e:
        sync_status[key] = f"failed: {str(e)}"
        app.logger.error(f"Table sync failed: {table_name}, error: {e}")

# ---------------- Routes ----------------
@app.route("/")
def index():
    config = load_config()
    servers = config.get("sqlservers", {})
    return render_template("all_servers.html", servers=servers)


@app.route("/server/<server_name>/databases")
def databases(server_name):
    config = load_config()
    srv = config["sqlservers"].get(server_name)
    dbs = list_all_databases(srv["server"], srv["username"], srv["password"])
    return render_template("databases.html", server_name=server_name, databases=dbs)


@app.route("/server/<server_name>/database/<db_name>")
def database_details(server_name, db_name):
    config = load_config()
    srv = config["sqlservers"].get(server_name)
    tables, obj_count = get_database_details(
        srv["server"], srv["username"], srv["password"], db_name
    )
    return render_template(
        "tables.html",
        server_name=server_name,
        db_name=db_name,
        tables=tables,
        object_count=obj_count
    )

# ---------------- Sync Routes ----------------
@app.route("/server/<server_name>/database/<db_name>/sync", methods=["POST"])
def sync_database(server_name, db_name):
    """Trigger full database sync using background thread"""
    config = load_config()
    srv = config["sqlservers"].get(server_name)
    threading.Thread(target=run_full_database_sync, args=(server_name, srv, db_name), daemon=True).start()
    flash(f"✅ Full database sync for '{db_name}' started in background.", "success")
    return redirect(url_for('databases', server_name=server_name))


@app.route("/server/<server_name>/database/<db_name>/table/<table_name>/sync", methods=["POST"])
def sync_table(server_name, db_name, table_name):
    """Trigger single table sync using background thread"""
    config = load_config()
    srv = config["sqlservers"].get(server_name)
    threading.Thread(target=run_table_sync, args=(server_name, srv, db_name, table_name), daemon=True).start()
    flash(f"✅ Table sync for '{table_name}' started in background.", "success")
    return redirect(url_for('database_details', server_name=server_name, db_name=db_name))

# ---------------- Status Check Route ----------------
@app.route("/server/<server_name>/database/<db_name>/sync/status")
def get_sync_status(server_name, db_name):
    """Return JSON status for database sync"""
    status = sync_status.get(db_name, "idle")
    return jsonify({"status": status})


@app.route("/server/<server_name>/database/<db_name>/table/<table_name>/sync/status")
def get_table_sync_status(server_name, db_name, table_name):
    key = f"{db_name}.{table_name}"
    status = sync_status.get(key, "idle")
    return jsonify({"status": status})

# ---------------- Run App ----------------
if __name__ == "__main__":
    app.run(debug=True)
