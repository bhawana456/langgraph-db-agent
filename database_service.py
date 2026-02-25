import toml
from config import CONFIG_FILE
from client import reinitialize_agent
from schema import StructuredDatabaseRequest
from fastapi import HTTPException

def build_dsn(req: StructuredDatabaseRequest) -> str:
    
    db_type = req.db_type.lower().strip()

    if db_type in ["postgres", "postgresql"]:
        port = req.port or 5432
        if not req.username or not req.database:
            raise HTTPException(400, "PostgreSQL requires username and database")

        auth = f"{req.username}:{req.password}" if req.password else req.username
        ssl = f"?sslmode={req.sslmode}" if req.sslmode else ""

        return f"postgres://{auth}@{req.host}:{port}/{req.database}{ssl}"

    elif db_type in ["mysql", "mariadb"]:
        port = req.port or 3306
        if not req.username or not req.password or not req.database:
            raise HTTPException(400, "MySQL/MariaDB requires username, password and database")

        return f"mysql://{req.username}:{req.password}@{req.host}:{port}/{req.database}"

    elif db_type == "sqlite":
        if not req.file_path:
            raise HTTPException(400, "SQLite requires file_path")

        return f"sqlite:///{req.file_path}"

    elif db_type in ["sqlserver", "mssql"]:
        port = req.port or 1433
        if not req.username or not req.password or not req.database:
            raise HTTPException(400, "SQL Server requires username, password and database")

        return f"sqlserver://{req.username}:{req.password}@{req.host}:{port}?database={req.database}"

    else:
        raise HTTPException(
            400,
            "Unsupported database type. Supported: postgresql, mysql, mariadb, sqlite, sqlserver"
        )

def write_to_toml(db_id: str, dsn: str, readonly: bool):
    """Write database to TOML"""
    print(f"Background: Writing {db_id} to TOML...")
    try:
        if CONFIG_FILE.exists():
            config = toml.load(CONFIG_FILE)
        else:
            config = {"sources": [], "tools": []}
        
        sources = config.get('sources', [])
        
        if any(s.get('id') == db_id for s in sources):
            print(f"  Database {db_id} already exists")
            return False
        
        sources.append({"id": db_id, "dsn": dsn})
        config['sources'] = sources
        
        tools = config.get('tools', [])
        tools.append({"name": "execute_sql", "source": db_id, "readonly": readonly})#tool 1
        tools.append({"name":"search_objects", "source":db_id})#tool 2
        config['tools'] = tools
        
        with open(CONFIG_FILE, 'w') as f:
            toml.dump(config, f)
        
        print(f"{db_id} written to TOML")
        return True
        
    except Exception as e:
        print(f"TOML write error: {e}")
        return False

def remove_from_toml(db_id: str):
    """Write database to TOML"""
    print(f"Background: Removing {db_id} from TOML...")
    try:
        if CONFIG_FILE.exists():
            config = toml.load(CONFIG_FILE)
        else:
            config = {"sources": [], "tools": []}
        
        sources = config.get('sources', [])
        
        if not any(s.get('id') == db_id for s in sources):
            return f"Error: Database '{id}' not found"

        # Remove
        config['sources'] = [s for s in sources if s.get('id') != db_id]
        tools = config.get('tools', [])
        config['tools'] = [t for t in tools if t.get('source') != db_id]

        with open(CONFIG_FILE, 'w') as f:
            toml.dump(config, f)
        
        print(f"{db_id} Removed from TOML")
        return True
        
    except Exception as e:
        print(f"TOML remove error: {e}")
        return False    

async def reinit_workflow():
    """
    Background workflow: Wait for DBHub restart, then reinitialize agent
    Reinitialize agent after database operations
    """
    print("Background: Starting reinit workflow...")
    
    # Trigger reload first
    # trigger_reload()
    
    # Wait for DBHub to restart (1 seconds should be enough)
    import asyncio
    await asyncio.sleep(1)
    
    # Reinitialize agent to pick up new tools
    await reinitialize_agent()
    
    print("Background: Reinit workflow complete!")

