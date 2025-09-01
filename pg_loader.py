import pandas as pd
from sqlalchemy import text

def load_csv_to_postgres(engine, schema, filepath, if_exists='replace'):
    df = pd.read_csv(filepath)
    df.to_sql(filepath.stem, engine, schema=schema, if_exists=if_exists, index=False)

def validate_row_count(engine, schema, table, expected_count):
    with engine.connect() as conn:
        result = conn.execute(text(f'SELECT COUNT(*) FROM "{schema}"."{table}"'))
        actual_count = result.scalar()
        if actual_count != expected_count:
            raise ValueError(f"Row count mismatch for {schema}.{table}: expected {expected_count}, got {actual_count}")
