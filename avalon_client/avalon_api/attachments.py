from app.api.schemas import AttachmentResponse

from ._base import ApiClientBase


class AttachmentsClient(ApiClientBase):
    async def download(
        self, *, attachment_id: int, timeout: float | None = None
    ) -> bytes:
        return await self._bytes(
            path=f"attachments/{attachment_id}/download", timeout=timeout
        )

    async def upload(
        self,
        *,
        message_id: int,
        file: bytes,
        filename: str,
        content_type: str | None = None,
        timeout: float | None = None,
    ) -> AttachmentResponse:
        return AttachmentResponse.model_validate(
            await self._upload(
                path=f"messages/{message_id}/attachments",
                file=file,
                filename=filename,
                content_type=content_type,
                timeout=timeout,
            )
        )
