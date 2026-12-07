import json
from sqlalchemy import create_engine, inspect, text
from app.core.config import settings

def run_preflight():
    engine = create_engine(settings.DATABASE_URL)
    inspector = inspect(engine)
    
    report = {}
    
    with engine.connect() as conn:
        # 1. Current Alembic state
        tables = inspector.get_table_names()
        report["alembic_version_exists"] = "alembic_version" in tables
        if report["alembic_version_exists"]:
            result = conn.execute(text("SELECT version_num FROM alembic_version"))
            report["current_revisions"] = [row[0] for row in result]
        else:
            report["current_revisions"] = []
            
        # 2. Existing tables
        report["tables"] = tables
        expected_tables = ["users", "document_versions", "calculation_sessions", "conversations", "messages", "document_chunks"]
        report["table_presence"] = {t: (t in tables) for t in expected_tables}
        
        # 3. Foreign-key compatibility
        columns_to_check = {
            "users": ["id"],
            "document_versions": ["id"],
            "calculation_sessions": ["id", "conversation_id"],
            "conversations": ["id"],
            "messages": ["id", "conversation_id"],
        }
        
        col_types = {}
        for table, cols in columns_to_check.items():
            if table in tables:
                table_cols = {c["name"]: str(c["type"]) for c in inspector.get_columns(table)}
                col_types[table] = {col: table_cols.get(col, "MISSING") for col in cols}
            else:
                col_types[table] = "TABLE MISSING"
                
        report["column_types"] = col_types
        
        # 4. pgvector
        ext_res = conn.execute(text("SELECT extname, extversion FROM pg_extension WHERE extname = 'vector'"))
        ext_row = ext_res.fetchone()
        report["pgvector_enabled"] = bool(ext_row)
        report["pgvector_version"] = ext_row[1] if ext_row else None
        
        # 7. Backup/recovery 
        # We can only infer from the connection (Neon provides branching and PITR)
        
    print(json.dumps(report, indent=2))

if __name__ == "__main__":
    run_preflight()
