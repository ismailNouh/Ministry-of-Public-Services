import secrets

from fastapi import APIRouter, Depends, File, HTTPException, UploadFile, status
from sqlalchemy import select
from sqlalchemy.orm import Session

from ..crud import make_admin_crud
from ..database import get_db
from ..deps import get_current_user
from ..models import ContactMessage, Department, DownloadForm, MediaItem, News, Service, ServiceRequest
from ..schemas import (ContactOut, DepartmentIn, DepartmentOut, FormIn, FormOut, MediaIn, MediaOut, NewsIn, NewsOut,
                       ServiceIn, ServiceOut, ServiceRequestOut, StatusUpdate, UploadOut)
from ..uploads import save_upload
from .public import slugify

router = APIRouter(prefix="/api/admin")


def _news_slug(db: Session, values: dict) -> dict:
    base = slugify(values["title"])
    slug = base
    while db.scalar(select(News.id).where(News.slug == slug)):
        slug = f"{base}-{secrets.token_hex(2)}"
    values["slug"] = slug
    return values


router.include_router(
    make_admin_crud(model=Department, create_schema=DepartmentIn, update_schema=DepartmentIn, out_schema=DepartmentOut,
                    order_by=[Department.sort_order, Department.id]),
    prefix="/departments", tags=["admin: departments"])
router.include_router(
    make_admin_crud(model=Service, create_schema=ServiceIn, update_schema=ServiceIn, out_schema=ServiceOut,
                    order_by=[Service.sort_order, Service.id]),
    prefix="/services", tags=["admin: services"])
router.include_router(
    make_admin_crud(model=News, create_schema=NewsIn, update_schema=NewsIn, out_schema=NewsOut,
                    order_by=[News.created_at.desc()], before_create=_news_slug),
    prefix="/news", tags=["admin: news"])
router.include_router(
    make_admin_crud(model=MediaItem, create_schema=MediaIn, update_schema=MediaIn, out_schema=MediaOut,
                    order_by=[MediaItem.created_at.desc()]),
    prefix="/media", tags=["admin: media"])
router.include_router(
    make_admin_crud(model=DownloadForm, create_schema=FormIn, update_schema=FormIn, out_schema=FormOut,
                    order_by=[DownloadForm.title]),
    prefix="/forms", tags=["admin: forms"])


# ---- inbox ----
inbox = APIRouter(prefix="/messages", tags=["admin: messages"], dependencies=[Depends(get_current_user)])


@inbox.get("", response_model=list[ContactOut])
def list_messages(unread_only: bool = False, db: Session = Depends(get_db)):
    q = select(ContactMessage).order_by(ContactMessage.created_at.desc())
    if unread_only:
        q = q.where(ContactMessage.is_read.is_(False))
    return db.scalars(q).all()


@inbox.patch("/{msg_id}/read", response_model=ContactOut)
def mark_read(msg_id: int, read: bool = True, db: Session = Depends(get_db)):
    msg = db.get(ContactMessage, msg_id)
    if not msg:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Not found")
    msg.is_read = read
    db.commit()
    return msg


@inbox.delete("/{msg_id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_message(msg_id: int, db: Session = Depends(get_db)):
    msg = db.get(ContactMessage, msg_id)
    if not msg:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Not found")
    db.delete(msg)
    db.commit()


router.include_router(inbox)

# ---- service requests ----
reqs = APIRouter(prefix="/service-requests", tags=["admin: service requests"], dependencies=[Depends(get_current_user)])


@reqs.get("", response_model=list[ServiceRequestOut])
def list_requests(status_filter: str | None = None, db: Session = Depends(get_db)):
    q = select(ServiceRequest).order_by(ServiceRequest.created_at.desc())
    if status_filter:
        q = q.where(ServiceRequest.status == status_filter)
    return db.scalars(q).all()


@reqs.patch("/{req_id}/status", response_model=ServiceRequestOut)
def set_status(req_id: int, data: StatusUpdate, db: Session = Depends(get_db)):
    req = db.get(ServiceRequest, req_id)
    if not req:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Not found")
    req.status = data.status
    db.commit()
    return req


router.include_router(reqs)


# ---- uploads ----
@router.post("/upload", response_model=UploadOut, tags=["admin: uploads"], dependencies=[Depends(get_current_user)])
async def upload(file: UploadFile = File(...)):
    name, size = await save_upload(file)
    return UploadOut(url=f"/uploads/{name}", filename=name, size=size)
