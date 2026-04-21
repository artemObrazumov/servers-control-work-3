import secrets
from typing import Callable

from dotenv import load_dotenv

load_dotenv()

from config import settings
from database import get_db_connection, init_tables
from fastapi import Depends, FastAPI, HTTPException, Request
from fastapi.openapi.docs import get_swagger_ui_html
from fastapi.responses import JSONResponse
from slowapi import Limiter
from slowapi.errors import RateLimitExceeded
from slowapi.middleware import SlowAPIMiddleware
from slowapi.util import get_remote_address

from auth import (
    auth_user,
    create_access_token,
    find_user_row,
    get_current_jwt_user,
    hash_password,
    verify_docs_credentials,
    verify_password,
)
from models import LoginJSON, TodoCreate, TodoUpdate, TodoOut, User, UserInDB

limiter = Limiter(key_func=get_remote_address)


def require_roles(*roles: str) -> Callable:
    async def dep(user: dict = Depends(get_current_jwt_user)):
        if user.get("role") not in roles:
            raise HTTPException(status_code=403, detail="Forbidden")
        return user

    return dep


def create_app() -> FastAPI:
    app = FastAPI(docs_url=None, redoc_url=None, openapi_url=None)
    app.state.limiter = limiter
    app.add_middleware(SlowAPIMiddleware)

    @app.exception_handler(RateLimitExceeded)
    async def rate_limit_handler(request: Request, exc: RateLimitExceeded):
        return JSONResponse(status_code=429, content={"detail": "Too many requests"})

    if settings.mode == "DEV":

        @app.get("/openapi.json", include_in_schema=False)
        async def openapi_json(_: None = Depends(verify_docs_credentials)):
            return JSONResponse(app.openapi())

        @app.get("/docs", include_in_schema=False)
        async def swagger_ui(_: None = Depends(verify_docs_credentials)):
            return get_swagger_ui_html(
                openapi_url="/openapi.json",
                title=app.title + " API",
                oauth2_redirect_url=None,
            )

        @app.get("/redoc", include_in_schema=False)
        async def redoc_hidden():
            raise HTTPException(status_code=404, detail="Not Found")

    else:

        @app.get("/docs", include_in_schema=False)
        async def docs_prod():
            raise HTTPException(status_code=404, detail="Not Found")

        @app.get("/openapi.json", include_in_schema=False)
        async def openapi_prod():
            raise HTTPException(status_code=404, detail="Not Found")

        @app.get("/redoc", include_in_schema=False)
        async def redoc_prod():
            raise HTTPException(status_code=404, detail="Not Found")

    @app.get("/login", include_in_schema=False)
    async def login_basic(user: UserInDB = Depends(auth_user)):
        return {"message": f"Welcome, {user.username}!"}

    @app.post("/register")
    @limiter.limit("1/minute")
    async def register(request: Request, body: User):
        conn = get_db_connection()
        try:
            cur = conn.execute("SELECT username FROM users")
            for (uname,) in cur.fetchall():
                if len(uname) == len(body.username) and secrets.compare_digest(uname, body.username):
                    raise HTTPException(status_code=409, detail="User already exists")
            hp = hash_password(body.password)
            conn.execute(
                "INSERT INTO users (username, password, role) VALUES (?, ?, ?)",
                (body.username, hp, body.role),
            )
            conn.commit()
        finally:
            conn.close()
        return JSONResponse(status_code=201, content={"message": "New user created"})

    @app.post("/login")
    @limiter.limit("5/minute")
    async def login_json(request: Request, body: LoginJSON):
        row = find_user_row(body.username)
        if row is None:
            raise HTTPException(status_code=404, detail="User not found")
        if not verify_password(body.password, row[2]):
            raise HTTPException(status_code=401, detail="Authorization failed")
        token = create_access_token(body.username, row[3] or "guest")
        return {"access_token": token, "token_type": "bearer"}

    @app.get("/protected_resource")
    async def protected_resource(user: dict = Depends(require_roles("admin", "user"))):
        return {"message": "Access granted"}

    @app.post("/todos", status_code=201)
    async def create_todo(body: TodoCreate):
        conn = get_db_connection()
        try:
            cur = conn.execute(
                "INSERT INTO todos (title, description, completed) VALUES (?, ?, 0)",
                (body.title, body.description),
            )
            conn.commit()
            tid = cur.lastrowid
            row = conn.execute("SELECT id, title, description, completed FROM todos WHERE id = ?", (tid,)).fetchone()
        finally:
            conn.close()
        return TodoOut(
            id=row["id"],
            title=row["title"],
            description=row["description"],
            completed=bool(row["completed"]),
        )

    @app.get("/todos/{todo_id}")
    async def read_todo(todo_id: int):
        conn = get_db_connection()
        try:
            row = conn.execute(
                "SELECT id, title, description, completed FROM todos WHERE id = ?",
                (todo_id,),
            ).fetchone()
        finally:
            conn.close()
        if row is None:
            raise HTTPException(status_code=404, detail="Not found")
        return TodoOut(
            id=row["id"],
            title=row["title"],
            description=row["description"],
            completed=bool(row["completed"]),
        )

    @app.put("/todos/{todo_id}")
    async def update_todo(todo_id: int, body: TodoUpdate):
        conn = get_db_connection()
        try:
            cur = conn.execute(
                "UPDATE todos SET title = ?, description = ?, completed = ? WHERE id = ?",
                (body.title, body.description, int(body.completed), todo_id),
            )
            conn.commit()
            if cur.rowcount == 0:
                raise HTTPException(status_code=404, detail="Not found")
            row = conn.execute(
                "SELECT id, title, description, completed FROM todos WHERE id = ?",
                (todo_id,),
            ).fetchone()
        finally:
            conn.close()
        return TodoOut(
            id=row["id"],
            title=row["title"],
            description=row["description"],
            completed=bool(row["completed"]),
        )

    @app.delete("/todos/{todo_id}")
    async def delete_todo(todo_id: int):
        conn = get_db_connection()
        try:
            cur = conn.execute("DELETE FROM todos WHERE id = ?", (todo_id,))
            conn.commit()
            if cur.rowcount == 0:
                raise HTTPException(status_code=404, detail="Not found")
        finally:
            conn.close()
        return {"message": "deleted"}

    return app


init_tables()
app = create_app()
