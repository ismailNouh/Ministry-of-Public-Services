import re
import secrets

from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy import select
from sqlalchemy.orm import Session

from ..database import get_db
from ..deps import RateLimit
from ..models import ContactMessage, Department, DownloadForm, MediaItem, News, Service, ServiceRequest
from ..schemas import (ContactIn, DepartmentOut, FormOut, MediaOut, NewsOut, ServiceOut, ServiceRequestIn,
                       ServiceRequestPublicOut)

router = APIRouter(prefix="/api", tags=["public"])
contact_limit = RateLimit(limit=5, window_seconds=600, name="contact")
request_limit = RateLimit(limit=5, window_seconds=600, name="service-request")


@router.get("/health")
def health():
    return {"status": "ok"}


@router.get("/departments", response_model=list[DepartmentOut])
def departments(db: Session = Depends(get_db)):
    return db.scalars(select(Department).order_by(Department.sort_order, Department.id)).all()


@router.get("/services", response_model=list[ServiceOut])
def services(db: Session = Depends(get_db)):
    return db.scalars(select(Service).where(Service.is_active).order_by(Service.sort_order, Service.id)).all()


@router.get("/news", response_model=list[NewsOut])
def news(limit: int = 20, offset: int = 0, db: Session = Depends(get_db)):
    limit = max(1, min(limit, 50))
    q = select(News).where(News.published).order_by(News.created_at.desc()).limit(limit).offset(max(offset, 0))
    return db.scalars(q).all()


@router.get("/news/{slug}", response_model=NewsOut)
def news_item(slug: str, db: Session = Depends(get_db)):
    item = db.scalar(select(News).where(News.slug == slug, News.published))
    if not item:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Not found")
    return item


@router.get("/media", response_model=list[MediaOut])
def media(kind: str | None = None, db: Session = Depends(get_db)):
    q = select(MediaItem).where(MediaItem.published).order_by(MediaItem.created_at.desc())
    if kind in ("video", "photo"):
        q = q.where(MediaItem.kind == kind)
    return db.scalars(q).all()


@router.get("/forms", response_model=list[FormOut])
def forms(db: Session = Depends(get_db)):
    return db.scalars(select(DownloadForm).where(DownloadForm.published).order_by(DownloadForm.title)).all()


@router.post("/contact", status_code=status.HTTP_201_CREATED, dependencies=[Depends(contact_limit)])
def contact(data: ContactIn, db: Session = Depends(get_db)):
    db.add(ContactMessage(**data.model_dump(), is_read=False))
    db.commit()
    return {"message": "Thank you. Your message has been received."}


@router.post("/service-requests", response_model=ServiceRequestPublicOut, status_code=status.HTTP_201_CREATED,
             dependencies=[Depends(request_limit)])
def create_service_request(data: ServiceRequestIn, db: Session = Depends(get_db)):
    svc = db.get(Service, data.service_id)
    if not svc or not svc.is_active:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Service not found")
    ref = "MPS-" + secrets.token_hex(4).upper()
    db.add(ServiceRequest(reference=ref, **data.model_dump()))
    db.commit()
    return ServiceRequestPublicOut(reference=ref)


def slugify(text: str) -> str:
    s = re.sub(r"[^a-z0-9]+", "-", text.lower()).strip("-")
    return s[:200] or "post"
