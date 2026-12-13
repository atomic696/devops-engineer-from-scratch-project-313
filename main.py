import json
import os
from contextlib import asynccontextmanager
from pathlib import Path

import sentry_sdk
from fastapi import Depends, FastAPI, HTTPException, Query, Response, status
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import PlainTextResponse, RedirectResponse
from fastapi.staticfiles import StaticFiles
from sqlalchemy.exc import IntegrityError
from sqlmodel import Session, func, select

from db import get_session, init_db
from schemas import Link, LinkCreate, LinkResponse, LinkUpdate

sentry_dsn = os.getenv("SENTRY_DSN")
if sentry_dsn:
    sentry_sdk.init(dsn=sentry_dsn)


def get_base_url() -> str:
    return os.getenv("BASE_URL", "http://localhost:8080").rstrip("/")


def to_link_response(link: Link) -> LinkResponse:
    return LinkResponse(
        id=link.id,
        original_url=link.original_url,
        short_name=link.short_name,
        short_url=f"{get_base_url()}/r/{link.short_name}",
    )


def parse_range_param(range_param: str | None) -> tuple[int, int] | None:
    if range_param is None:
        return None
    try:
        parsed = json.loads(range_param)
    except (json.JSONDecodeError, TypeError) as exc:
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
            detail="Invalid range format, expected [start, end]",
        ) from exc

    if (
        not isinstance(parsed, list)
        or len(parsed) != 2
        or not all(
            isinstance(item, int) and not isinstance(item, bool) for item in parsed
        )
    ):
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
            detail="Invalid range format, expected [start, end]",
        )

    start, end = parsed
    if start < 0 or end < start:
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
            detail="Invalid range bounds",
        )
    return start, end


@asynccontextmanager
async def lifespan(app: FastAPI):
    init_db()
    yield


app = FastAPI(lifespan=lifespan)

app.add_middleware(
    CORSMiddleware,
    allow_origins=["http://localhost:5173"],
    allow_credentials=True,
    allow_methods=["GET", "POST", "PUT", "DELETE", "OPTIONS"],
    allow_headers=["Content-Type"],
    expose_headers=["Content-Range"],
)


@app.get("/ping", response_class=PlainTextResponse)
def ping():
    return "pong"


@app.get("/sentry-debug")
def sentry_debug():
    raise ZeroDivisionError("Sentry test error")


@app.get(
    "/api/links",
    response_model=list[LinkResponse],
    status_code=status.HTTP_200_OK,
)
def list_links(
    response: Response,
    range_param: str | None = Query(default=None, alias="range"),
    session: Session = Depends(get_session),
):
    total = session.exec(select(func.count()).select_from(Link)).one()
    parsed_range = parse_range_param(range_param)

    if total == 0:
        response.headers["Content-Range"] = "links 0-0/0"
        return []

    if parsed_range is None:
        links = session.exec(select(Link).order_by(Link.id)).all()
        response.headers["Content-Range"] = f"links 0-{total - 1}/{total}"
        return [to_link_response(item) for item in links]

    start, end = parsed_range
    if start >= total:
        response.headers["Content-Range"] = f"links {start}-{end}/{total}"
        return []

    clamped_end = min(end, total - 1)
    limit = clamped_end - start + 1
    links = session.exec(
        select(Link).order_by(Link.id).offset(start).limit(limit)
    ).all()
    response.headers["Content-Range"] = f"links {start}-{clamped_end}/{total}"
    return [to_link_response(item) for item in links]


@app.post(
    "/api/links",
    response_model=LinkResponse,
    status_code=status.HTTP_201_CREATED,
)
def create_link(payload: LinkCreate, session: Session = Depends(get_session)):
    link = Link(
        original_url=str(payload.original_url),
        short_name=payload.short_name,
    )
    session.add(link)
    try:
        session.commit()
    except IntegrityError:
        session.rollback()
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail=f"Link with short_name '{payload.short_name}' already exists",
        )
    session.refresh(link)
    return to_link_response(link)


@app.get(
    "/api/links/{link_id}",
    response_model=LinkResponse,
    status_code=status.HTTP_200_OK,
)
def get_link(link_id: int, session: Session = Depends(get_session)):
    link = session.get(Link, link_id)
    if not link:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Link not found",
        )
    return to_link_response(link)


@app.put(
    "/api/links/{link_id}",
    response_model=LinkResponse,
    status_code=status.HTTP_200_OK,
)
def update_link(
    link_id: int,
    payload: LinkUpdate,
    session: Session = Depends(get_session),
):
    link = session.get(Link, link_id)
    if not link:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Link not found",
        )

    link.original_url = str(payload.original_url)
    link.short_name = payload.short_name
    session.add(link)
    try:
        session.commit()
    except IntegrityError:
        session.rollback()
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail=f"Link with short_name '{payload.short_name}' already exists",
        )
    session.refresh(link)
    return to_link_response(link)


@app.delete("/api/links/{link_id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_link(link_id: int, session: Session = Depends(get_session)):
    link = session.get(Link, link_id)
    if not link:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Link not found",
        )

    session.delete(link)
    session.commit()
    return Response(status_code=status.HTTP_204_NO_CONTENT)


@app.get("/r/{short_name}")
def redirect_to_original(short_name: str, session: Session = Depends(get_session)):
    link = session.exec(select(Link).where(Link.short_name == short_name)).first()
    if not link:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Short link not found",
        )
    return RedirectResponse(url=link.original_url, status_code=status.HTTP_302_FOUND)


public_dir = Path(__file__).resolve().parent / "public"
if public_dir.is_dir():
    app.mount("/", StaticFiles(directory=public_dir, html=True), name="public")