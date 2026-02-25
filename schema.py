from pydantic import BaseModel, Field, model_validator
from typing import Optional
#---------------
#pydantic models
#---------------
class ChatRequest(BaseModel):
    message: str 
    thread_id: str


class ChatResponse(BaseModel):
    response: str


class StructuredDatabaseRequest(BaseModel):
    
    id: str = Field(..., description="Unique database identifier", example="mydb")
    db_type: str = Field(..., description="Database type: postgres, mysql, sqlite, sqlserver", 
                         example="postgres")
    
    # Common fields
    host: str = Field("localhost", description="Database host")
    port: Optional[int] = Field(None, description="Port (auto-set based on db_type if not provided)")
    database: Optional[str] = Field(None, description="Database name")
    username: Optional[str] = Field(None, description="Username")
    password: Optional[str] = Field(None, description="Password")
    
    # SQLite specific
    file_path: Optional[str] = Field(None, description="File path (SQLite only)")
    
    # PostgreSQL specific
    sslmode: str = Field("disable", description="SSL mode for PostgreSQL")
    
    # General
    readonly: bool = Field(False, description="Read-only access")
    

class DatabaseRequest(BaseModel):
    id: str = Field ("databse_id", description="Id of the database")
    dsn: Optional[str] = Field(None, description="db_protocol://username:password@dblocation:port/db_name")
    readonly : bool = Field(False, description="Read-only access")

class DatabaseResponse(BaseModel):
    success: bool
    message: str
    database_id: str = None
    dsn: str = None