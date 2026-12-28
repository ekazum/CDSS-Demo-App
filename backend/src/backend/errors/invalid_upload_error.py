"""``InvalidUploadError`` — an uploaded file that cannot serve as CDSS-data."""


class InvalidUploadError(ValueError):
    """A file that fails the checks of an upload; answered as 422 with every problem found."""

    def __init__(self, problems: list[str]) -> None:
        """Bind the problems, each a sentence that names no case."""
        super().__init__("; ".join(problems))
        self._problems = list(problems)

    @property
    def problems(self) -> list[str]:
        """What keeps the file from serving as CDSS-data."""
        return list(self._problems)
