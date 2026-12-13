from contextlib import asynccontextmanager
import os

from fastapi import Depends, FastAPI, HTTPException, Response, status
from fastapi.responses import PlainTextResponse, RedirectResponse
import sentry_sdk
from sqlalchemy.exc import IntegrityError
from sqlmodel import Session, select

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


@asynccontextmanager
async def lifespan(app: FastAPI):
    init_db()
    yield


app = FastAPI(lifespan=lifespan)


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
def list_links(session: Session = Depends(get_session)):
    links = session.exec(select(Link).order_by(Link.id)).all()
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