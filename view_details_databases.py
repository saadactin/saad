import pyodbc

def get_connection(server, username, password, db_name=None):
    conn_str = (
        "DRIVER={ODBC Driver 18 for SQL Server};"
        f"SERVER={server};UID={username};PWD={password};"
        "TrustServerCertificate=yes;Encrypt=no;"
    )
    if db_name:
        conn_str += f"Database={db_name};"
    return pyodbc.connect(conn_str, timeout=5)


def list_all_databases(server, username, password):
    with get_connection(server, username, password) as conn:
        cursor = conn.cursor()
        cursor.execute("""
            SELECT name 
            FROM sys.databases 
            WHERE name NOT IN ('master','tempdb','model','msdb')
            ORDER BY name
        """)
        return [row[0] for row in cursor.fetchall()]


def get_database_details(server, username, password, db_name):
    with get_connection(server, username, password, db_name) as conn:
        cursor = conn.cursor()

        # ✅ Fetch tables with schema
        cursor.execute("""
            SELECT s.name AS schema_name, t.name AS table_name
            FROM sys.tables t
            JOIN sys.schemas s ON t.schema_id = s.schema_id
            ORDER BY s.name, t.name
        """)
        tables = cursor.fetchall()

        table_info = []
        for schema_name, tbl in tables:
            full_name = f"[{schema_name}].[{tbl}]"

            # Row count
            try:
                cursor.execute(f"SELECT COUNT(*) FROM {full_name}")
                row_count = cursor.fetchone()[0]
            except Exception:
                row_count = 0

            # Table size (MB)
            cursor.execute(f"""
                SELECT CAST(SUM(a.total_pages) * 8.0 / 1024 AS DECIMAL(10,2)) AS size_mb
                FROM sys.tables t
                JOIN sys.indexes i ON t.object_id = i.object_id
                JOIN sys.partitions p ON i.object_id = p.object_id AND i.index_id = p.index_id
                JOIN sys.allocation_units a ON p.partition_id = a.container_id
                JOIN sys.schemas s ON t.schema_id = s.schema_id
                WHERE t.name = '{tbl}' AND s.name = '{schema_name}'
            """)
            size_mb = cursor.fetchone()[0] or 0

            table_info.append({
                "table_name": f"{schema_name}.{tbl}",
                "rows": row_count,
                "size_mb": size_mb
            })

        # Total objects
        cursor.execute("SELECT COUNT(*) FROM sys.objects")
        object_count = cursor.fetchone()[0]

        return table_info, object_count
