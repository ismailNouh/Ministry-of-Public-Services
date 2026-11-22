"""Generic CRUD router factory so each content type doesn't repeat the same five endpoints."""
from typing import Callable

from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy import select
from sqlalchemy.orm import Session

from .database import get_db
from .deps import get_current_user


def make_admin_crud(*, model, create_schema, update_schema, out_schema, order_by, before_create: Callable | None = None) -> APIRouter:
    r = APIRouter(dependencies=[Depends(get_current_user)])

    def _get(db: Session, item_id: int):
        obj = db.get(model, item_id)
        if not obj:
            raise HTTPException(status.HTTP_404_NOT_FOUND, "Not found")
        return obj

    @r.get("", response_model=list[out_schema])
    def list_items(db: Session = Depends(get_db)):
        return db.scalars(select(model).order_by(*order_by)).all()

    @r.post("", response_model=out_schema, status_code=status.HTTP_201_CREATED)
    def create(data: create_schema, db: Session = Depends(get_db)):
        values = data.model_dump()
        if before_create:
            values = before_create(db, values)
        obj = model(**values)
        db.add(obj)
        db.commit()
        return obj

    @r.get("/{item_id}", response_model=out_schema)
    def read(item_id: int, db: Session = Depends(get_db)):
        return _get(db, item_id)

    @r.put("/{item_id}", response_model=out_schema)
    def update(item_id: int, data: update_schema, db: Session = Depends(get_db)):
        obj = _get(db, item_id)
        for k, v in data.model_dump().items():
            setattr(obj, k, v)
        db.commit()
        return obj

    @r.delete("/{item_id}", status_code=status.HTTP_204_NO_CONTENT)
    def delete(item_id: int, db: Session = Depends(get_db)):
        db.delete(_get(db, item_id))
        db.commit()

    return r
