from datetime import datetime

from pydantic import BaseModel, ConfigDict, Field, HttpUrl
from sqlalchemy import Column, DateTime, String, func
from sqlmodel import Field as SQLField
from sqlmodel import SQLModel


class Link(SQLModel, table=True):
    __tablename__ = "links"

    id: int | None = SQLField(default=None, primary_key=True)
    original_url: str = SQLField(sa_column=Column(String, nullable=False))
    short_name: str = SQLField(
        sa_column=Column(String(255), unique=True, index=True, nullable=False)
    )
    created_at: datetime | None = SQLField(
        default=None,
        sa_column=Column(
            DateTime(timezone=True),
            server_default=func.now(),
            nullable=False,
        ),
    )


class LinkCreate(BaseModel):
    original_url: HttpUrl
    short_name: str = Field(min_length=1, max_length=255)


class LinkUpdate(BaseModel):
    original_url: HttpUrl
    short_name: str = Field(min_length=1, max_length=255)


class LinkResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    original_url: str
    short_name: str
    short_url: str
