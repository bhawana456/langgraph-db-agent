from fastapi import FastAPI
from config import CONFIG_FILE
from pathlib import Path
from client import chat, initialize_agent, reinitialize_agent
from router import (chat_router,add_database_direct_router,add_database_structured_router,remove_database_router,list_databases_router,reinitialize_agent_router)
from lifespan import lifespan
from dotenv import load_dotenv
import os 

load_dotenv()


app = FastAPI(
    title="DBHUB ChatBot",
    description="AI database chatbot that automatically detects new databases",
    version="1.0.0",
    lifespan=lifespan
)


''' 
def trigger_reload():
    """Trigger immediate DBHub reload"""
    print("Background: Triggering reload...")
    try:
        TRIGGER_FILE.touch()
        print(" Reload triggered")
    except Exception as e:
        print(f" Reload error: {e}")

'''       

app.include_router(chat_router)
app.include_router(add_database_direct_router)
app.include_router(add_database_structured_router)
app.include_router(remove_database_router)
app.include_router(list_databases_router)
app.include_router(reinitialize_agent_router)


@app.get("/")
def home():
    return {
        "message": "DBHub chatbot",
        "version": "1.0.0",
        "features": [
            "Auto-reinitialize after database add",
            "Background tasks"
        ],
        "endpoints": {
            "chat": "POST /chatbot/chat",
            "add_database": "POST /database/add",
            "list_databases": "GET /database/list",
            "health": "GET /health",
            "docs": "GET /docs",
        },
    }

@app.get("/health")
def health_check():
    return {
        "status": "healthy",
        "service": "SparkBrains DBhub bot",
    }

