from fastapi import Depends, FastAPI
from pydantic import BaseModel, field_validator
import tasks
import database

app = FastAPI()


class TaskCreate(BaseModel):
    title: str
    due_date: str | None = None  # "str or None", default None
    priority: str = "medium"
    category: str | None = None

    @field_validator("title")
    @classmethod
    def check_title(cls, value):
        return tasks.parse_title(value)

    @field_validator("priority")
    @classmethod
    def check_priority(cls, value):
        return tasks.parse_priority(value)

    @field_validator("due_date")
    @classmethod
    def check_due_date(cls, value):
        if value is None:  # the client sent "due_date": null
            return None
        return tasks.parse_due_date(value)

    @field_validator("category")
    @classmethod
    def check_category(cls, value):
        if value is None:  # the client sent "category": null
            return None
        return tasks.parse_category(value)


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
    task_list = [dict(row) for row in database.get_tasks(connection)]
    return {"tasks": task_list}


@app.post("/tasks", status_code=201)
def create_task(task: TaskCreate, connection=Depends(get_connection)):
    database.insert_task(
        connection,
        title=task.title,
        due_date=task.due_date,
        priority=task.priority,
        category=task.category,
    )
    return {"created": True}  # good enough for now; we'll improve it
