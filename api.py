from datetime import date, timedelta
from typing import Literal

from fastapi import Depends, FastAPI, HTTPException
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


class TaskUpdate(TaskCreate):
    """Changes to a task. Every field may be left out; the checks come from TaskCreate.

    The None defaults only mean "not sent". Sending null is allowed for due_date and
    category (it clears them), but not for the fields below, because they are not "| None".
    """

    title: str = None
    priority: str = None
    completed: bool = None


class Task(BaseModel):
    """A saved task, as the API sends it back."""

    id: int
    title: str
    completed: bool  # SQLite stores 0/1; Pydantic turns it into false/true
    due_date: str | None
    priority: str
    category: str | None


class TaskList(BaseModel):
    tasks: list[Task]


def get_connection():
    """Open a database connection for one request and close it afterwards."""
    # FastAPI may open, use, and close the connection in different threads. That is safe
    # here because each request has its own connection and uses it one step at a time.
    connection = database.connect(check_same_thread=False)
    try:
        yield connection
    finally:
        connection.close()


def get_task_or_404(connection, task_id):
    """Return the task, or stop the request with a 404 if it does not exist."""
    task = database.get_task(connection, task_id)
    if task is None:
        raise HTTPException(status_code=404, detail="Task not found.")
    return task


@app.get("/health")
def get_health():
    return {"status": "healthy", "database": None, "ready": True}


@app.get("/tasks", response_model=TaskList)
def get_tasks(
    status: Literal["all", "open", "completed"] = "all",
    category: str | None = None,
    connection=Depends(get_connection),
):
    if category is not None:
        category = tasks.parse_category(category)  # a blank category means no filter
    rows = database.get_filtered_tasks(connection, status=status, category=category)
    return {"tasks": [dict(row) for row in rows]}


@app.get("/tasks/today", response_model=TaskList)
def get_tasks_today(connection=Depends(get_connection)):
    """Unfinished tasks that are overdue or due today."""
    today = date.today().isoformat()
    overdue = database.get_overdue_tasks(connection, today)
    due_today = database.get_tasks_due_between(connection, today, today)
    return {"tasks": [dict(row) for row in overdue + due_today]}


@app.get("/tasks/week", response_model=TaskList)
def get_tasks_week(connection=Depends(get_connection)):
    """All tasks due this calendar week (Monday to Sunday), including completed ones."""
    today = date.today()
    monday = today - timedelta(days=today.weekday())
    sunday = monday + timedelta(days=6)
    rows = database.get_filtered_tasks(
        connection, start_date=monday.isoformat(), end_date=sunday.isoformat()
    )
    return {"tasks": [dict(row) for row in rows]}


@app.post("/tasks", status_code=201, response_model=Task)
def create_task(task: TaskCreate, connection=Depends(get_connection)):
    task_id = database.insert_task(
        connection,
        title=task.title,
        due_date=task.due_date,
        priority=task.priority,
        category=task.category,
    )
    row = database.get_task(connection, task_id)
    return dict(row)


@app.patch("/tasks/{task_id}", response_model=Task)
def update_task(task_id: int, task: TaskUpdate, connection=Depends(get_connection)):
    get_task_or_404(connection, task_id)
    changes = task.model_dump(exclude_unset=True)  # only the fields the client sent
    database.update_task(connection, task_id, changes)
    return dict(database.get_task(connection, task_id))


@app.delete("/tasks/{task_id}", status_code=204)
def delete_task(task_id: int, connection=Depends(get_connection)):
    get_task_or_404(connection, task_id)
    database.remove_task(connection, task_id)
