from typing import Literal

from pydantic import BaseModel


class UserBase(BaseModel):
    username: str


class User(UserBase):
    password: str
    role: Literal["admin", "user", "guest"] = "guest"


class UserInDB(UserBase):
    hashed_password: str
    role: str = "guest"


class LoginJSON(BaseModel):
    username: str
    password: str


class TodoCreate(BaseModel):
    title: str
    description: str


class TodoUpdate(BaseModel):
    title: str
    description: str
    completed: bool


class TodoOut(BaseModel):
    id: int
    title: str
    description: str
    completed: bool
