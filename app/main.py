import secrets
import string
from datetime import datetime,timezone
from typing import Annotated

from fastapi import (
    BackgroundTasks,
    FastAPI,
    Header,
    HTTPException,
    Path,
    Request,
    status,
)
from fastapi.responses import RedirectResponse,Response 
from pydantic import BaseModel,Field

from app.schemas import ClickEvent,ShortenRequest,ShortenResponse,StatsResponse 

ALPHABET = string.ascii_letters + string.digits
SHORT_CODE_LENGTH=6
RESERVED_ALIASES={"health","stats","docs","redoc"}
MAX_RECENT_CLICKS=10

class LinkRecord(BaseModel):
    original_url: str
    created_at: datetime
    clicks: list[ClickEvent] = Field(default_factory=list)

app = FastAPI(
    title="FastAPI URL Shortener",
    description="In-memory URL shortener API with click analytics.",
    version="0.1.0"
)

url_store: dict[str,LinkRecord]={}

def generate_short_code(length: int = SHORT_CODE_LENGTH) -> str:
    return "".join(secrets.choice(ALPHABET) for _ in range(length))

def record_click(code: str, user_agent: str) -> None:
    record = url_store.get(code)
    if record is None:
        return 
    record.clicks.append(
        ClickEvent(
            timestamp=datetime.now(timezone.utc),
            user_agent=user_agent,
        )
    )

@app.get("/health")
async def health_check() -> dict[str,str]:
    return {"status": "ok"}

@app.post(
    "/shorten",
    response_model=ShortenResponse,
    status_code=status.HTTP_201_CREATED,
)
async def shorten_url(payload: ShortenRequest, request: Request) -> ShortenResponse:
    if payload.custom_alias is not None:
        if payload.custom_alias in RESERVED_ALIASES:
            raise HTTPException(
                status_code=status.HTTP_409_CONFLICT,
                detail=f"Alias '{payload.custom_alias}' is reserved.",
            )
        if payload.custom_alias in url_store:
            raise HTTPException(
                status_code=status.HTTP_409_CONFLICT,
                detail=f"Alias '{payload.custom_alias}' is already in use.",
            )
        code=payload.custom_alias
    else:
        code=generate_short_code()
        while code in url_store or code in RESERVED_ALIASES:
            code = generate_short_code()

    url_store[code] = LinkRecord(
        original_url=str(payload.url),
        created_at=datetime.now(timezone.utc),
    )

    base_url = str(request.base_url).rstrip("/")
    return ShortenResponse(
        short_code=code,
        short_url=f"{base_url}/{code}",
        original_url=payload.url
    )

@app.get(
        "/stats/{code}",
        response_model=StatsResponse,
)
async def get_link_stats(
    code: Annotated[str,Path(description="Short code or custom alias to inspect.")],
) -> StatsResponse:
    record = url_store.get(code)
    if record is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Short code '{code}' not found.",
        )

    return StatsResponse.model_validate(
        {
            "short_code": code,
            "original_url": record.original_url,
            "created_at": record.created_at,
            "total_clicks": len(record.clicks),
            "recent_clicks": list(reversed(record.clicks[-MAX_RECENT_CLICKS:])),
        }
    )



@app.get(
    "/{code}",
    response_class=RedirectResponse,
    status_code=status.HTTP_307_TEMPORARY_REDIRECT,
)
async def redirect_to_url(
    code: Annotated[str,Path(description="Short code or custom alias to resolve.")],
    background_tasks: BackgroundTasks,
    user_agent: Annotated[str | None, Header()] = None,
) -> RedirectResponse: 
    record = url_store.get(code)
    if record is None:
       raise HTTPException(
           status_code=status.HTTP_404_NOT_FOUND,
           detail=f"Short code '{code}' not found.",
       )

    background_tasks.add_task(record_click,code,user_agent or "unknown")
    return RedirectResponse(
        url=record.original_url,
        status_code=status.HTTP_307_TEMPORARY_REDIRECT,
    )

@app.delete(
    "/{code}",
    status_code=status.HTTP_204_NO_CONTENT,
)
async def delete_link(
    code: Annotated[str,Path(description="Short code or custom alias to delete.")],
) -> Response:
    record=url_store.pop(code,None)
    if record is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail= f"Short code '{code}' not found.",
        )
    return Response(status_code=status.HTTP_204_NO_CONTENT)
