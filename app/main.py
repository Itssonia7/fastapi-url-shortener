import secrets
import string
from datetime import datetime,timezone

from fastapi import FastAPI,HTTPException,Request,status
from pydantic import BaseModel,Field

from app.schemas import ClickEvent,ShortenRequest,ShortenResponse

ALPHABET = string.ascii_letters + string.digits
SHORT_CODE_LENGTH=6
RESERVED_ALIASES={"health","stats","docs","redoc"}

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