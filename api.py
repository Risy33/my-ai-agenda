from fastapi import Depends, FastAPI
import database

app = FastAPI()


def get_connection():
    """Open a database connection for one request and close it afterwards."""
    connection = database.connect()
    try:
        yield connection
    finally:
        connection.close()


@app.get("/health")
def get_health():
    return {"status": "healthy", "database": None, "ready": True}


@app.get("/tasks")
def get_tasks(connection=Depends(get_connection)):
    tasks = [dict(row) for row in database.get_tasks(connection)]
    return {"tasks": tasks}

