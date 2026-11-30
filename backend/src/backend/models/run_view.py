"""``RunView`` — the run the CDSS-data on the server was built from."""

from pydantic import BaseModel, ConfigDict


class RunView(BaseModel):
    """The identity of the run, and its cases.

    ``visits`` counts the cases of CDSS-data and ``positive`` those whose
    label is 1.
    """

    model_config = ConfigDict(frozen=True)

    run_label: str
    cdss_commit: str
    target_name: str
    explainer_model: str
    judge_model: str
    visits: int
    positive: int
