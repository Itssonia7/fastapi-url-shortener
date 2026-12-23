from datetime import datetime
from pydantic import BaseModel, Field, HttpUrl

class ShortenRequest(BaseModel):
    url : HttpUrl
    custom_alias: str | None = Field(
        default=None,
        min_length=3,
        max_length=20,
        pattern=r"^[a-zA-Z0-9_-]+$",
    )

class ShortenResponse(BaseModel):
    short_code: str
    short_url: str
    original_url: HttpUrl

class ClickEvent(BaseModel):
    timestamp: datetime
    user_agent: str

class StatsResponse(BaseModel):
    short_code: str
    original_url: HttpUrl
    created_at: datetime
    total_clicks: int
    recent_clicks: list[ClickEvent]
