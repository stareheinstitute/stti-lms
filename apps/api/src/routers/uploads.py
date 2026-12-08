from fastapi import APIRouter, Depends
from pydantic import BaseModel, Field

from src.security.auth import get_current_user
from src.services.utils.direct_upload import create_upload_ticket

router = APIRouter()


class UploadTicketRequest(BaseModel):
    filename: str = Field(min_length=1, max_length=255)
    size: int
    mime: str = Field(min_length=1, max_length=127)


@router.post(
    "/tickets",
    summary="Get a one-time URL for uploading a large file straight to storage",
)
async def request_upload_ticket(body: UploadTicketRequest, user=Depends(get_current_user)):
    return create_upload_ticket(user.id, body.filename, body.size, body.mime)
