from __future__ import annotations

from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Optional, Union

from fastapi import Body, Depends, FastAPI, Query, Request
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse
from sqlalchemy import delete, select, update
from sqlalchemy.exc import SQLAlchemyError
from sqlalchemy.orm import Session

from .database import Base, create_database, session_dependency
from .models import Note


class NotesApiError(Exception):
    """An error whose body matches the original Express controller responses."""

    def __init__(self, status_code: int, message: str):
        self.status_code = status_code
        self.message = message


def timestamp_as_json(value: datetime) -> str:
    """Use the ISO-8601 UTC format emitted by Express JSON responses."""
    if value.tzinfo is None:
        value = value.replace(tzinfo=timezone.utc)
    return value.astimezone(timezone.utc).isoformat().replace("+00:00", "Z")


def serialize_note(note: Note) -> dict[str, Any]:
    return {
        "id": note.id,
        "title": note.title,
        "content": note.content,
        "published": note.published,
        "createdAt": timestamp_as_json(note.createdAt),
        "updatedAt": timestamp_as_json(note.updatedAt),
    }


def create_app(db_path: Optional[Union[str, Path]] = None) -> FastAPI:
    app = FastAPI(title="Evernote", docs_url="/docs", redoc_url=None)
    app.add_middleware(
        CORSMiddleware,
        allow_origins=["http://localhost:8081"],
        allow_credentials=False,
        allow_methods=["*"],
        allow_headers=["*"],
    )

    engine, session_factory = create_database(db_path)
    app.state.engine = engine
    get_session = session_dependency(session_factory)

    @app.exception_handler(NotesApiError)
    def notes_api_error_handler(
        _request: Request, exc: NotesApiError
    ) -> JSONResponse:
        return JSONResponse(status_code=exc.status_code, content={"message": exc.message})

    @app.on_event("startup")
    def create_tables() -> None:
        Base.metadata.create_all(bind=engine)

    @app.on_event("shutdown")
    def dispose_engine() -> None:
        engine.dispose()

    @app.get("/")
    def home() -> dict[str, str]:
        return {"message": "Welcome to Notes API."}

    @app.post("/api/notes")
    def create_note(
        payload: dict[str, Any] = Body(...), session: Session = Depends(get_session)
    ) -> dict[str, Any]:
        if not payload.get("title"):
            raise NotesApiError(400, "Content can not be empty!")

        note = Note(
            title=payload["title"],
            content=payload.get("content"),
            published=payload.get("published") if payload.get("published") else False,
        )
        try:
            session.add(note)
            session.commit()
            session.refresh(note)
        except SQLAlchemyError as exc:
            session.rollback()
            raise NotesApiError(500, "Some error occurred while creating the Note.") from exc
        return serialize_note(note)

    @app.get("/api/notes")
    def list_notes(
        title: Optional[str] = Query(default=None),
        session: Session = Depends(get_session),
    ) -> list[dict[str, Any]]:
        statement = select(Note)
        if title is not None:
            statement = statement.where(Note.title.like(f"%{title}%"))
        try:
            notes = session.scalars(statement).all()
        except SQLAlchemyError as exc:
            raise NotesApiError(500, "Some error occurred while retrieving notes.") from exc
        return [serialize_note(note) for note in notes]

    @app.get("/api/notes/published")
    def list_published_notes(
        session: Session = Depends(get_session),
    ) -> list[dict[str, Any]]:
        try:
            notes = session.scalars(select(Note).where(Note.published.is_(True))).all()
        except SQLAlchemyError as exc:
            raise NotesApiError(500, "Some error occurred while retrieving notes.") from exc
        return [serialize_note(note) for note in notes]

    @app.get("/api/notes/{note_id}")
    def get_note(note_id: str, session: Session = Depends(get_session)) -> dict[str, Any]:
        try:
            note = session.scalar(select(Note).where(Note.id == note_id))
        except SQLAlchemyError as exc:
            raise NotesApiError(500, f"Error retrieving Note with id={note_id}") from exc
        if note is None:
            raise NotesApiError(404, f"Not found Note with id {note_id}")
        return serialize_note(note)

    @app.put("/api/notes/{note_id}")
    def update_note(
        note_id: str,
        payload: dict[str, Any] = Body(...),
        session: Session = Depends(get_session),
    ) -> dict[str, str]:
        if payload is None:
            raise NotesApiError(400, "Data to update can not be empty!")

        values = {
            field: payload[field]
            for field in ("title", "content", "published")
            if field in payload
        }
        if not values:
            raise NotesApiError(
                404, f"Cannot update Note with id={note_id}. Maybe Note was not found!"
            )

        try:
            result = session.execute(update(Note).where(Note.id == note_id).values(**values))
            session.commit()
        except SQLAlchemyError as exc:
            session.rollback()
            raise NotesApiError(500, f"Error updating Note with id={note_id}") from exc
        if result.rowcount != 1:
            raise NotesApiError(
                404, f"Cannot update Note with id={note_id}. Maybe Note was not found!"
            )
        return {"message": "Note was updated successfully."}

    @app.delete("/api/notes/{note_id}")
    def delete_note(
        note_id: str, session: Session = Depends(get_session)
    ) -> dict[str, str]:
        try:
            result = session.execute(delete(Note).where(Note.id == note_id))
            session.commit()
        except SQLAlchemyError as exc:
            session.rollback()
            raise NotesApiError(500, f"Could not delete Note with id={note_id}") from exc
        if result.rowcount != 1:
            raise NotesApiError(
                404, f"Cannot delete Note with id={note_id}. Maybe Note was not found!"
            )
        return {"message": "Note was deleted successfully!"}

    @app.delete("/api/notes")
    def delete_all_notes(session: Session = Depends(get_session)) -> dict[str, str]:
        try:
            result = session.execute(delete(Note))
            session.commit()
        except SQLAlchemyError as exc:
            session.rollback()
            raise NotesApiError(
                500, "Some error occurred while removing all notes."
            ) from exc
        return {"message": f"{result.rowcount} Notes were deleted successfully!"}

    return app


app = create_app()
