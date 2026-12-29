"""``AdminApi`` — the admin routes: doctors and links, the survey, the ratings export, the access tokens."""

import logging

from fastapi import APIRouter, Depends, Response

from backend.auth.access_kind import AccessKind
from backend.auth.link_authenticator import LinkAuthenticator
from backend.models.access_token_view import AccessTokenView
from backend.models.access_view import AccessView
from backend.models.admin_ratings_view import AdminRatingsView
from backend.models.admin_survey_view import AdminSurveyView
from backend.models.doctor_body import DoctorBody
from backend.models.doctor_link_view import DoctorLinkView
from backend.models.doctors_view import DoctorsView
from backend.models.survey_body import SurveyBody
from backend.services.admin_service import AdminService

logger = logging.getLogger(__name__)

# Name the browser saves the ratings export under.
RATINGS_FILENAME = "ratings.csv"
# Media type of the ratings export.
CSV_MEDIA_TYPE = "text/csv"


class AdminApi:
    """Routes the admin's requests to the admin service."""

    def __init__(self, admin: AdminService,
                 authenticator: LinkAuthenticator) -> None:
        """Bind the service the routes call and the authenticator they sit behind."""
        self._admin = admin
        self._authenticator = authenticator

    def router(self) -> APIRouter:
        """The admin routes, each answered only for the admin secret."""
        router = APIRouter(
            prefix="/admin", tags=["admin"],
            dependencies=[Depends(self._authenticator.check_admin)])

        @router.get("/doctors")
        def doctors() -> DoctorsView:
            """Every doctor with the progress and the link state."""
            return self._admin.doctors()

        @router.post("/doctors", status_code=201)
        def add_doctor(body: DoctorBody) -> DoctorLinkView:
            """Add a doctor; the answer carries the new link's token, this once."""
            return self._admin.add_doctor(body.name)

        @router.post("/doctors/{doctor_id}/link")
        def new_link(doctor_id: int) -> DoctorLinkView:
            """Give a doctor a new link, which ends the earlier one."""
            return self._admin.new_link(doctor_id)

        @router.delete("/doctors/{doctor_id}/link", status_code=204)
        def revoke(doctor_id: int) -> None:
            """End a doctor's link."""
            self._admin.revoke(doctor_id)

        @router.put("/doctors/{doctor_id}/name", status_code=204)
        def rename_doctor(doctor_id: int, body: DoctorBody) -> None:
            """Give a doctor another name."""
            self._admin.rename_doctor(doctor_id, body.name)

        @router.delete("/doctors/{doctor_id}", status_code=204)
        def delete_doctor(doctor_id: int) -> None:
            """Remove a doctor who has rated nothing."""
            self._admin.delete_doctor(doctor_id)

        @router.get("/survey")
        def survey(doctor_id: int | None = None) -> AdminSurveyView:
            """The run on the server and every case with its place in the doctor's list."""
            return self._admin.survey(doctor_id)

        @router.put("/survey/{doctor_id}")
        def set_survey(doctor_id: int, body: SurveyBody) -> AdminSurveyView:
            """Make these cases the doctor's list, in this order."""
            return self._admin.set_survey(doctor_id, body.row_ids)

        @router.get("/ratings")
        def ratings() -> AdminRatingsView:
            """Every case with the judge's scores and each doctor's rating."""
            return self._admin.ratings()

        @router.get("/ratings.csv", response_class=Response,
                    responses={200: {"content": {CSV_MEDIA_TYPE: {}}}})
        def ratings_csv() -> Response:
            """The ratings as a CSV file, one row per rating."""
            return Response(
                content=self._admin.ratings_csv(), media_type=CSV_MEDIA_TYPE,
                headers={"Content-Disposition":
                         f'attachment; filename="{RATINGS_FILENAME}"'})

        @router.get("/access")
        def access() -> AccessView:
            """When the valid upload token was made."""
            return self._admin.access()

        @router.post("/access/{kind}")
        def new_access(kind: AccessKind) -> AccessTokenView:
            """Make a new access token, which ends the earlier one; the answer carries it, this once."""
            return self._admin.new_access(kind)

        return router
