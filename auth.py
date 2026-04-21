import secrets
from datetime import datetime, timedelta, timezone
from typing import Optional

import jwt
from fastapi import Depends, HTTPException
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer, HTTPBasic, HTTPBasicCredentials
from passlib.context import CryptContext

from config import settings
from database import get_db_connection
from models import UserInDB

pwd_context = CryptContext(schemes=["bcrypt"], deprecated="auto")
basic_security = HTTPBasic()
bearer_security = HTTPBearer(auto_error=False)
docs_basic = HTTPBasic()


def hash_password(pw: str) -> str:
    return pwd_context.hash(pw)


def verify_password(plain: str, hashed: str) -> bool:
    return pwd_context.verify(plain, hashed)


def find_user_row(username: str):
    conn = get_db_connection()
    try:
        cur = conn.execute("SELECT id, username, password, role FROM users")
        for row in cur.fetchall():
            uname = row[1]
            if len(uname) == len(username) and secrets.compare_digest(uname, username):
                return row
        return None
    finally:
        conn.close()


def auth_user(credentials: HTTPBasicCredentials = Depends(basic_security)):
    row = find_user_row(credentials.username)
    if row is None or not verify_password(credentials.password, row[2]):
        raise HTTPException(
            status_code=401,
            detail="Incorrect username or password",
            headers={"WWW-Authenticate": "Basic"},
        )
    role = row[3] if row[3] else "guest"
    return UserInDB(username=row[1], hashed_password=row[2], role=role)


def verify_docs_credentials(credentials: HTTPBasicCredentials = Depends(docs_basic)):
    cu = credentials.username.encode("utf-8")
    cp = credentials.password.encode("utf-8")
    eu = settings.docs_user.encode("utf-8")
    ep = settings.docs_password.encode("utf-8")
    if len(cu) != len(eu) or len(cp) != len(ep):
        raise HTTPException(
            status_code=401,
            detail="Unauthorized",
            headers={"WWW-Authenticate": "Basic"},
        )
    if not secrets.compare_digest(cu, eu) or not secrets.compare_digest(cp, ep):
        raise HTTPException(
            status_code=401,
            detail="Unauthorized",
            headers={"WWW-Authenticate": "Basic"},
        )


def create_access_token(subject: str, role: str) -> str:
    expire = datetime.now(timezone.utc) + timedelta(minutes=settings.jwt_expire_minutes)
    return jwt.encode(
        {"sub": subject, "role": role, "exp": expire},
        settings.jwt_secret,
        algorithm=settings.jwt_algorithm,
    )


def decode_token(token: str) -> dict:
    return jwt.decode(token, settings.jwt_secret, algorithms=[settings.jwt_algorithm])


async def get_current_jwt_user(
    creds: Optional[HTTPAuthorizationCredentials] = Depends(bearer_security),
):
    if creds is None or creds.scheme.lower() != "bearer":
        raise HTTPException(status_code=401, detail="Invalid token")
    try:
        payload = decode_token(creds.credentials)
        sub = payload.get("sub")
        role = payload.get("role", "guest")
        if not sub:
            raise ValueError
        return {"username": sub, "role": role}
    except jwt.ExpiredSignatureError:
        raise HTTPException(status_code=401, detail="Token expired")
    except jwt.InvalidTokenError:
        raise HTTPException(status_code=401, detail="Invalid token")
    except ValueError:
        raise HTTPException(status_code=401, detail="Invalid token")
