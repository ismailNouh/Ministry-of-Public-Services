from datetime import datetime
from typing import Literal

from pydantic import BaseModel, ConfigDict, EmailStr, Field


class ORM(BaseModel):
    model_config = ConfigDict(from_attributes=True)


# ---- auth ----
class TokenOut(BaseModel):
    access_token: str
    token_type: str = "bearer"


class UserOut(ORM):
    id: int
    email: str
    full_name: str
    role: str
    is_active: bool


class UserCreate(BaseModel):
    email: EmailStr
    full_name: str = Field(default="", max_length=120)
    password: str = Field(min_length=10, max_length=72)
    role: Literal["admin", "editor"] = "editor"


class PasswordChange(BaseModel):
    current_password: str
    new_password: str = Field(min_length=10, max_length=72)


# ---- contact ----
class ContactIn(BaseModel):
    name: str = Field(min_length=2, max_length=120)
    email: EmailStr
    phone: str = Field(default="", max_length=40)
    subject: str = Field(min_length=3, max_length=200)
    message: str = Field(min_length=10, max_length=5000)


class ContactOut(ORM):
    id: int
    name: str
    email: str
    phone: str
    subject: str
    message: str
    is_read: bool
    created_at: datetime


# ---- departments ----
class DepartmentIn(BaseModel):
    name: str = Field(min_length=2, max_length=150)
    description: str = Field(default="", max_length=2000)
    icon: str = Field(default="", max_length=16)
    sort_order: int = 0


class DepartmentOut(DepartmentIn, ORM):
    id: int


# ---- news ----
class NewsIn(BaseModel):
    title: str = Field(min_length=3, max_length=250)
    summary: str = Field(default="", max_length=500)
    body: str = Field(default="", max_length=50000)
    cover_url: str = Field(default="", max_length=500)
    published: bool = False


class NewsOut(ORM):
    id: int
    title: str
    slug: str
    summary: str
    body: str
    cover_url: str
    published: bool
    created_at: datetime
    updated_at: datetime


# ---- media ----
class MediaIn(BaseModel):
    kind: Literal["video", "photo"]
    title: str = Field(min_length=2, max_length=200)
    url: str = Field(min_length=1, max_length=500)
    poster_url: str = Field(default="", max_length=500)
    published: bool = True


class MediaOut(MediaIn, ORM):
    id: int
    created_at: datetime


# ---- forms ----
class FormIn(BaseModel):
    title: str = Field(min_length=2, max_length=200)
    description: str = Field(default="", max_length=500)
    file_url: str = Field(min_length=1, max_length=500)
    published: bool = True


class FormOut(FormIn, ORM):
    id: int
    created_at: datetime


# ---- services ----
class ServiceIn(BaseModel):
    name: str = Field(min_length=2, max_length=150)
    description: str = Field(default="", max_length=2000)
    icon: str = Field(default="", max_length=16)
    sort_order: int = 0
    is_active: bool = True


class ServiceOut(ServiceIn, ORM):
    id: int


class ServiceRequestIn(BaseModel):
    service_id: int
    name: str = Field(min_length=2, max_length=120)
    email: EmailStr
    phone: str = Field(default="", max_length=40)
    details: str = Field(min_length=10, max_length=5000)


class ServiceRequestPublicOut(BaseModel):
    reference: str
    message: str = "Request received. Keep your reference number."


class ServiceRequestOut(ORM):
    id: int
    reference: str
    service_id: int
    name: str
    email: str
    phone: str
    details: str
    status: str
    created_at: datetime


class StatusUpdate(BaseModel):
    status: Literal["new", "in_progress", "done", "rejected"]


class UploadOut(BaseModel):
    url: str
    filename: str
    size: int
