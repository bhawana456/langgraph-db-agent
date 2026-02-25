from client import chat
from fastapi import APIRouter,HTTPException, BackgroundTasks
from schema import ChatRequest, ChatResponse, StructuredDatabaseRequest, DatabaseResponse, DatabaseRequest
from database_service import write_to_toml, reinit_workflow, remove_from_toml, reinitialize_agent, build_dsn
from config import CONFIG_FILE
import toml

#logger

chat_router = APIRouter(tags=["chat"])
add_database_direct_router = APIRouter(tags=["add_database_direct"])
add_database_structured_router= APIRouter(tags=['add_database_structured'])
remove_database_router = APIRouter(tags=["remove_database"])
list_databases_router = APIRouter(tags=["list_database"])
reinitialize_agent_router = APIRouter(tags=["reinitialize_agent"])

@chat_router.post('/chat', response_model=ChatResponse)
async def query(req: ChatRequest) -> ChatResponse:

    thread_id = req.thread_id or "1"
    #task session code

    try:
        response = await chat(
            query=req.message,
            thread_id=thread_id,
        )

        if not response:
            response = "I am sorry!! Couldn't process your query..."

        return ChatResponse(response=response)

    except Exception as e:
        raise HTTPException(
            status_code=500,
            detail=f"Error processing query: {str(e)}",
        )

#@app.post("/add/database", response_model=DatabaseResponse)
@add_database_direct_router.post('/add/direct/database', response_model=DatabaseResponse)
async def add_direct_database(req: DatabaseRequest, background_tasks: BackgroundTasks):
    '''
    Add database using DIRECT connection string.
    
    Provide the complete DSN/connection string directly.
    This method offers maximum flexibility for advanced configurations.
    
    Example DSN formats:
    - PostgreSQL: postgres://user:pass@localhost:5432/mydb?sslmode=disable
    - MySQL: mysql://user:pass@localhost:3306/mydb
    - SQLite: sqlite:////path/to/database.db
    - SQL Server: sqlserver://user:pass@localhost:1433?database=mydb
    '''
    try:
        db_id = req.id.strip().lower()
        dsn= req.dsn.strip()

        # Quick check if exists
        if CONFIG_FILE.exists():
                config = toml.load(CONFIG_FILE)
                sources = config.get('sources', [])
                if any(s.get('id') == db_id for s in sources):
                    raise HTTPException(409, f"Database '{db_id}' already exists")
                
        # Add background tasks
        background_tasks.add_task(write_to_toml, db_id, dsn, req.readonly)
        background_tasks.add_task(reinit_workflow)  # Reinitialize after reload!

        return DatabaseResponse(
            success=True,
            message=f"Database '{db_id}' is being added. Agent will automatically detect it in ~2 seconds.",
            database_id=db_id,
            dsn=dsn
        )

    except Exception as e:
        raise HTTPException(
            status_code=500,
            detail=f"Error processing query: {str(e)}",
        )

@add_database_structured_router.post('/add/structured/database', response_model=DatabaseResponse)
async def add_structured_database(req: StructuredDatabaseRequest, background_tasks: BackgroundTasks):
    '''
    Add database using STRUCTURED connection details.
    
    Provide connection details (host, port, username, etc.) and the system
    will automatically build the correct DSN based on the database type.
    
    Supported database types:
    - postgres: PostgreSQL (default port: 5432)
    - mysql: MySQL/MariaDB (default port: 3306)
    - mariadb: MariaDB (default port: 3306, same connection format as MySQL)
    - sqlite: SQLite (requires file_path)
    - sqlserver: Microsoft SQL Server (default port: 1433)
    '''
    try:
        db_id = req.id.strip().lower()
        dsn= build_dsn(req)

        # Quick check if exists
        if CONFIG_FILE.exists():
                config = toml.load(CONFIG_FILE)
                sources = config.get('sources', [])
                if any(s.get('id') == db_id for s in sources):
                    raise HTTPException(409, f"Database '{db_id}' already exists")
                
        # Add background tasks
        background_tasks.add_task(write_to_toml, db_id, dsn, req.readonly)
        background_tasks.add_task(reinit_workflow)  # Reinitialize after reload!

        return DatabaseResponse(
            success=True,
            message=f"Database '{db_id}' is being added. Agent will automatically detect it in ~2 seconds.",
            database_id=db_id,
            dsn=dsn
        )

    except Exception as e:
        raise HTTPException(
            status_code=500,
            detail=f"Error processing query: {str(e)}",
        )
    
#@app.post("/remove/database", response_model=DatabaseResponse)
@remove_database_router.post('/remove/database',response_model=DatabaseResponse)
async def remove_database(req: DatabaseRequest, background_tasks: BackgroundTasks):
    '''
    Add database with automatic agent reinitialization
    '''
    try:
        db_id = req.id.strip().lower()

        # Quick check if exists
        if CONFIG_FILE.exists():
                config = toml.load(CONFIG_FILE)
                sources = config.get('sources', [])
                if not any(s.get('id') == db_id for s in sources):
                    raise HTTPException(409, f"Database '{db_id}' already exists")
                
        # Add background tasks
        background_tasks.add_task(remove_from_toml, db_id)
        background_tasks.add_task(reinit_workflow)  # Reinitialize after reload!

        return DatabaseResponse(
            success=True,
            message=f"Database '{db_id}' is being removed. Agent will automatically detect it in ~2 seconds.",
            database_id=db_id
        )

    except Exception as e:
        raise HTTPException(
            status_code=500,
            detail=f"Error processing query: {str(e)}",
        )

#@app.get("/list/database")
@list_databases_router.post('/list/database')
async def list_databases():
    """List all configured databases"""
    try:
        if not CONFIG_FILE.exists():
            return {"count": 0, "databases": []}
        
        config = toml.load(CONFIG_FILE)
        sources = config.get('sources', [])
        
        databases = []
        for source in sources:
            dsn = source.get('dsn', '')
            dsn_display = dsn.split('@')[1] if '@' in dsn else 'hidden'
            databases.append({
                "id": source.get('id'),
                "dsn": dsn_display
            })
        
        return {"count": len(databases), "databases": databases}
    
    except Exception as e:
        raise HTTPException(500, f"Error: {str(e)}")

#@app.post("/agent/reinitialize")#for admins
@reinitialize_agent_router.post('/agent/reinitialize')
async def manual_reinitialize():
    """Manually reinitialize agent (useful for debugging)"""
    try:
        await reinitialize_agent()
        return {"success": True, "message": "Agent reinitialized successfully"}
    except Exception as e:
        raise HTTPException(500, f"Error: {str(e)}") 
