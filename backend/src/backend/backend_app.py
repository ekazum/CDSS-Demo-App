"""``BackendApp`` — the FastAPI application of the demo.

Composes the services and their routes: the journey, the survey, the admin
functions and the upload under ``/api``, the cdss-survey MCP at ``/mcp``, the
health route, the error answers, and the built
frontend, whose
``index.html`` answers every path under ``/d/`` and ``/admin`` so a personal
link and the admin's address open the application on any of its screens.
"""

import logging
from collections.abc import AsyncIterator
from contextlib import asynccontextmanager
from pathlib import Path

from cdss_data import CdssDataStore
from fastapi import FastAPI, Request
from fastapi.responses import FileResponse, JSONResponse
from fastapi.staticfiles import StaticFiles
from starlette.routing import Route

from backend.api.admin_api import AdminApi
from backend.api.session_api import SessionApi
from backend.api.survey_api import SurveyApi
from backend.api.survey_mcp import MCP_PATH, SurveyMcp
from backend.api.upload_api import UploadApi
from backend.auth.link_authenticator import LinkAuthenticator
from backend.auth.mcp_gate import McpGate
from backend.backend_config import BackendConfig
from backend.errors.conflict_error import ConflictError
from backend.errors.invalid_upload_error import InvalidUploadError
from backend.errors.not_found_error import NotFoundError
from backend.errors.too_large_error import TooLargeError
from backend.errors.too_many_tries_error import TooManyTriesError
from backend.errors.unauthorized_error import UnauthorizedError
from backend.models.health_view import HealthView
from backend.services.admin_service import AdminService
from backend.services.data_uploader import DataUploader
from backend.services.doctor_lists import DoctorLists
from backend.services.session_replayer import SessionReplayer
from backend.services.survey_assistant import SurveyAssistant
from backend.services.survey_service import SurveyService
from backend.services.visit_index import VisitIndex
from backend.store.ratings_store import RatingsStore

logger = logging.getLogger(__name__)

# Prefix of every API route.
API_PREFIX = "/api"
# Address of the API description, served when BACKEND_API_DOCS is on.
OPENAPI_URL = "/openapi.json"
# Folder of the built frontend that holds its scripts and styles.
ASSETS_DIR = "assets"
# Page of the built frontend that every doctor path answers with.
INDEX_FILE = "index.html"


class BackendApp:
    """Orchestrates the services and the routes into one application."""

    def __init__(
        self,
        config: BackendConfig,
        authenticator: LinkAuthenticator | None = None,
        replayer: SessionReplayer | None = None,
        survey: SurveyService | None = None,
        admin: AdminService | None = None,
        uploader: DataUploader | None = None,
        survey_mcp: SurveyMcp | None = None,
        data: CdssDataStore | None = None,
        ratings: RatingsStore | None = None,
    ) -> None:
        """Bind the configuration, the two stores and the services; tests inject fakes."""
        self._config = config
        self._data = data or self._open_data(config.data_dir)
        self._ratings = ratings or RatingsStore(config.ratings_dir)
        self._authenticator = authenticator or LinkAuthenticator(config, self._ratings)
        self._replayer = replayer or SessionReplayer(self._data)
        self._survey = survey or SurveyService(self._data, self._ratings)
        self._session_api = SessionApi(self._replayer, self._survey,
                                       self._authenticator)
        self._survey_api = SurveyApi(self._survey, self._authenticator)
        # One instance for both writers of the lists, so that its lock holds between them.
        lists = DoctorLists(self._data, self._ratings)
        self._admin = admin or AdminService(self._data, self._ratings, self._replayer, lists)
        self._admin_api = AdminApi(self._admin, self._authenticator)
        self._uploader = uploader or DataUploader(config, self._data, self._ratings)
        self._upload_api = UploadApi(self._uploader, self._authenticator)
        self._survey_mcp = survey_mcp or SurveyMcp(SurveyAssistant(
            self._data, self._ratings, VisitIndex(self._data, self._replayer), lists,
            replayer=self._replayer))

    def create(self) -> FastAPI:
        """The application: API routes, error answers and the frontend."""
        # Without the description address FastAPI serves neither it nor its two pages.
        app = FastAPI(
            title="CDSS-Demo-App",
            openapi_url=OPENAPI_URL if self._config.BACKEND_API_DOCS else None,
            lifespan=self._lifespan,
        )
        app.include_router(self._session_api.router(), prefix=API_PREFIX)
        app.include_router(self._survey_api.router(), prefix=API_PREFIX)
        app.include_router(self._admin_api.router(), prefix=API_PREFIX)
        app.include_router(self._upload_api.router(), prefix=API_PREFIX)
        app.add_api_route(f"{API_PREFIX}/health", self._health,
                          methods=["GET"], tags=["service"])
        # The MCP app is plain ASGI behind its own token check; a Route keeps the path whole for it.
        app.router.routes.append(Route(MCP_PATH, McpGate(self._survey_mcp.app(), self._authenticator)))
        app.add_exception_handler(NotFoundError, self._not_found)
        app.add_exception_handler(ConflictError, self._conflict)
        app.add_exception_handler(UnauthorizedError, self._unauthorized)
        app.add_exception_handler(TooLargeError, self._too_large)
        app.add_exception_handler(InvalidUploadError, self._invalid_upload)
        app.add_exception_handler(TooManyTriesError, self._too_many_tries)
        self._mount_frontend(app)
        return app

    @asynccontextmanager
    async def _lifespan(self, _app: FastAPI) -> AsyncIterator[None]:
        """Keep the cdss-survey MCP's session manager running while the application serves."""
        async with self._survey_mcp.running():
            yield

    @staticmethod
    def _open_data(data_dir: Path) -> CdssDataStore:
        """The CDSS-data store, read where the file was placed.

        Raises ``FileNotFoundError`` when ``data_dir`` holds no
        ``cdss-data.db``, so the application stops instead of serving an
        empty survey.
        """
        path = data_dir / CdssDataStore.FILENAME
        if not path.is_file():
            raise FileNotFoundError(f"no CDSS-data at {path}; place cdss-data.db there")
        data = CdssDataStore(data_dir)
        logger.info("BackendApp: CDSS-data of run %s.", data.meta().get("run_id"))
        return data

    @staticmethod
    def _health() -> HealthView:
        """Whether the application is serving."""
        return HealthView(status="ok")

    @staticmethod
    def _not_found(_request: Request, error: Exception) -> JSONResponse:
        """An unknown case, session or rating, answered as 404."""
        return JSONResponse(status_code=404, content={"detail": str(error)})

    @staticmethod
    def _conflict(_request: Request, error: Exception) -> JSONResponse:
        """A request at the wrong moment of an episode or of the survey, answered as 409."""
        return JSONResponse(status_code=409, content={"detail": str(error)})

    @staticmethod
    def _unauthorized(_request: Request, error: Exception) -> JSONResponse:
        """A request without a valid link token or admin secret, answered as 401."""
        return JSONResponse(status_code=401, content={"detail": str(error)},
                            headers={"WWW-Authenticate": "Bearer"})

    @staticmethod
    def _too_large(_request: Request, error: Exception) -> JSONResponse:
        """An upload over the size limit, answered as 413."""
        return JSONResponse(status_code=413, content={"detail": str(error)})

    @staticmethod
    def _invalid_upload(_request: Request, error: Exception) -> JSONResponse:
        """An uploaded file that cannot serve as CDSS-data, answered as 422 with every problem."""
        problems = error.problems if isinstance(error, InvalidUploadError) else [str(error)]
        return JSONResponse(status_code=422, content={"detail": problems})

    @staticmethod
    def _too_many_tries(_request: Request, error: Exception) -> JSONResponse:
        """A request in the pause after repeated wrong tokens, answered as 429."""
        return JSONResponse(status_code=429, content={"detail": str(error)})

    def _mount_frontend(self, app: FastAPI) -> None:
        """Serve the built frontend; with none built, the API is served alone."""
        static_dir = self._config.static_dir
        index = static_dir / INDEX_FILE
        if not index.is_file():
            logger.warning("BackendApp: no frontend at %s; serving the API alone.",
                           static_dir)
            return
        app.mount(f"/{ASSETS_DIR}", StaticFiles(directory=static_dir / ASSETS_DIR),
                  name=ASSETS_DIR)

        @app.get("/admin", include_in_schema=False)
        @app.get("/admin/{path:path}", include_in_schema=False)
        @app.get("/d/{path:path}", include_in_schema=False)
        def frontend() -> FileResponse:
            """The page of the frontend, for every screen of a personal link and of the admin."""
            return FileResponse(index)
