from contextlib import asynccontextmanager
from client import initialize_agent
from fastapi import FastAPI

@asynccontextmanager
async def lifespan(app: FastAPI):
    print("DBHub ChatBot starting...")

     #  TRIGGER_FILE.touch()
     # print(f"Trigger file ready")

    await initialize_agent()

    print("Agent initialized ✅")
    yield
    print("Shutting down...")