from fastapi import FastAPI
import database

app = FastAPI()


@app.get("/health")
def get_health():
    return {"status": "healthy", "database": None, "ready": True}


@app.get("/tasks")
def get_tasks():
    connection = database.connect()
    try:
        tasks = [dict(row) for row in database.get_tasks(connection)]
        return {"tasks": tasks}
    finally:
        connection.close()
        