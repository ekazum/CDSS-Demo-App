"""``ConflictError`` — a request arrives at the wrong moment of an episode or of the survey."""


class ConflictError(RuntimeError):
    """A step on an ended episode, an explanation of a running one, a case that opens later,
    a visit another doctor has.

    Answered as 409.
    """
