import os

import psycopg2
from fastapi import FastAPI, HTTPException
from pydantic import BaseModel


app = FastAPI(title="Task Tracker API")


class TaskCreate(BaseModel):
    title: str
    description: str | None = None


def get_db_connection():
    return psycopg2.connect(
        host=os.getenv("DB_HOST", "localhost"),
        port=os.getenv("DB_PORT", "5432"),
        database=os.getenv("DB_NAME", "appdb"),
        user=os.getenv("DB_USER", "appuser"),
        password=os.getenv("DB_PASSWORD", "apppassword"),
    )


def init_db():
    conn = get_db_connection()
    cur = conn.cursor()

    cur.execute("""
        CREATE TABLE IF NOT EXISTS tasks (
            id SERIAL PRIMARY KEY,
            title TEXT NOT NULL,
            description TEXT,
            completed BOOLEAN DEFAULT FALSE
        );
    """)

    conn.commit()
    cur.close()
    conn.close()


@app.on_event("startup")
def startup():
    init_db()


@app.get("/")
def root():
    return {
        "message": "Task Tracker API is running"
    }


@app.get("/health")
def health():
    return {
        "status": "ok"
    }


@app.get("/db-health")
def db_health():
    try:
        conn = get_db_connection()
        cur = conn.cursor()

        cur.execute("SELECT 1;")
        result = cur.fetchone()

        cur.close()
        conn.close()

        return {
            "database": "ok",
            "result": result[0]
        }

    except Exception as error:
        raise HTTPException(
            status_code=500,
            detail=f"Database connection failed: {error}"
        )


@app.post("/tasks")
def create_task(task: TaskCreate):
    conn = get_db_connection()
    cur = conn.cursor()

    cur.execute(
        """
        INSERT INTO tasks (title, description)
        VALUES (%s, %s)
        RETURNING id, title, description, completed;
        """,
        (task.title, task.description)
    )

    new_task = cur.fetchone()
    conn.commit()

    cur.close()
    conn.close()

    return {
        "id": new_task[0],
        "title": new_task[1],
        "description": new_task[2],
        "completed": new_task[3],
    }


@app.get("/tasks")
def get_tasks():
    conn = get_db_connection()
    cur = conn.cursor()

    cur.execute("""
        SELECT id, title, description, completed
        FROM tasks
        ORDER BY id;
    """)

    rows = cur.fetchall()

    cur.close()
    conn.close()

    return [
        {
            "id": row[0],
            "title": row[1],
            "description": row[2],
            "completed": row[3],
        }
        for row in rows
    ]


@app.delete("/tasks/{task_id}")
def delete_task(task_id: int):
    conn = get_db_connection()
    cur = conn.cursor()

    cur.execute(
        """
        DELETE FROM tasks
        WHERE id = %s
        RETURNING id;
        """,
        (task_id,)
    )

    deleted_task = cur.fetchone()
    conn.commit()

    cur.close()
    conn.close()

    if deleted_task is None:
        raise HTTPException(
            status_code=404,
            detail="Task not found"
        )

    return {
        "message": f"Task {task_id} deleted"
    }
