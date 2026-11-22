from contextlib import asynccontextmanager
from pathlib import Path

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from fastapi.staticfiles import StaticFiles
from sqlalchemy import select
from starlette.middleware.base import BaseHTTPMiddleware

from .config import settings
from .database import Base, SessionLocal, engine
from .models import Department, Service, User
from .routers import admin, auth, public
from .security import hash_password
from .uploads import upload_root

DEFAULT_DEPARTMENTS = [
    ("👥", "Human Resources", "Recruitment, training, promotion and performance management of civil servants."),
    ("📊", "Policy & Planning", "Develops national policies, strategic plans and institutional reforms."),
    ("💻", "ICT & E-Government", "Leads digital transformation, automation and delivery of online public services."),
    ("🎓", "Training & Capacity Building", "Enhances skills and professionalism of public sector employees nationwide."),
    ("⚖️", "Legal Affairs", "Provides legal guidance, compliance oversight and regulatory support to the Ministry."),
    ("📈", "Monitoring & Evaluation", "Tracks performance, evaluates programs and ensures accountability across departments."),
]
DEFAULT_SERVICES = [
    ("📝", "Civil Service Enquiry", "Questions about recruitment, grades, promotion or employment records."),
    ("🎓", "Training Registration", "Register for public sector training and capacity-building programs."),
    ("📄", "Document Request", "Request an official letter or confirmation of service."),
]


def seed(db):
    if not db.scalar(select(User.id).limit(1)) and settings.admin_email and settings.admin_password:
        db.add(User(email=settings.admin_email.lower(), full_name="Administrator",
                    password_hash=hash_password(settings.admin_password), role="admin"))
    if not db.scalar(select(Department.id).limit(1)):
        db.add_all(Department(icon=i, name=n, description=d, sort_order=k) for k, (i, n, d) in enumerate(DEFAULT_DEPARTMENTS))
    if not db.scalar(select(Service.id).limit(1)):
        db.add_all(Service(icon=i, name=n, description=d, sort_order=k) for k, (i, n, d) in enumerate(DEFAULT_SERVICES))
    db.commit()


@asynccontextmanager
async def lifespan(app: FastAPI):
    # create_all is fine for a first version; switch to Alembic migrations before changing the schema in production.
    Base.metadata.create_all(engine)
    with SessionLocal() as db:
        seed(db)
    yield


class SecurityHeaders(BaseHTTPMiddleware):
    async def dispatch(self, request, call_next):
        resp = await call_next(request)
        resp.headers.setdefault("X-Content-Type-Options", "nosniff")
        resp.headers.setdefault("X-Frame-Options", "DENY")
        resp.headers.setdefault("Referrer-Policy", "same-origin")
        return resp


app = FastAPI(title="Ministry of Public Services API", lifespan=lifespan)
app.add_middleware(SecurityHeaders)
if settings.cors_list:
    app.add_middleware(CORSMiddleware, allow_origins=settings.cors_list, allow_methods=["*"], allow_headers=["*"])

app.include_router(auth.router)
app.include_router(auth.users)
app.include_router(public.router)
app.include_router(admin.router)
app.mount("/uploads", StaticFiles(directory=upload_root()), name="uploads")

# Serve the website from the same process so no CORS setup is needed.
_frontend = Path(settings.frontend_dir).resolve()
if _frontend.is_dir():
    app.mount("/", StaticFiles(directory=_frontend, html=True), name="site")
