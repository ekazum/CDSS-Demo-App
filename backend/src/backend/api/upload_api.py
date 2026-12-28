"""``UploadApi`` — the upload route: a new ``cdss-data.db`` sent from the lab."""

import logging

from fastapi import APIRouter, Depends, Request

from backend.auth.link_authenticator import LinkAuthenticator
from backend.models.upload_view import UploadView
from backend.services.data_uploader import DataUploader

logger = logging.getLogger(__name__)

# The request body of an upload, as the API description shows it: the file's bytes.
UPLOAD_BODY = {
    "requestBody": {
        "required": True,
        "content": {"application/octet-stream": {"schema": {"type": "string",
                                                            "format": "binary"}}},
    },
}


class UploadApi:
    """Routes an upload to the uploader, behind the upload token or the admin secret."""

    def __init__(self, uploader: DataUploader,
                 authenticator: LinkAuthenticator) -> None:
        """Bind the uploader and the authenticator the route sits behind."""
        self._uploader = uploader
        self._authenticator = authenticator

    def router(self) -> APIRouter:
        """The upload route, answered only for the upload token or the admin secret."""
        router = APIRouter(tags=["upload"],
                           dependencies=[Depends(self._authenticator.check_upload)])

        @router.put("/upload", openapi_extra=UPLOAD_BODY)
        async def upload(request: Request) -> UploadView:
            """Receive a ``cdss-data.db`` as the request body; keep its run, and make it active when that is safe."""
            return await self._uploader.receive(request.stream())

        return router
