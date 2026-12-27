"""Confirm a single-writer quest fixture before acknowledging a state change."""


class CheckpointGuard:
    """Bind one live fixture to its last confirmed image and at most one attempted write.

    After an interrupted replace only a fresh read can choose between the
    original bytes and that exact draft. No history is inferred on cold start.
    """

    def __init__(self, initial):
        self._current = initial
        self._attempted = None
        self._publishing = False
        self._reading = False

    def require_idle(self):
        if self._reading or self._publishing:
            raise ValueError("nested quest checkpoint operation")

    def read(self, store, slot):
        """Read without allowing a store callback to start another operation."""
        self.require_idle()
        self._reading = True
        try:
            return store.load(slot)
        finally:
            self._reading = False

    def matches(self, raw):
        return not (self._reading or self._publishing) and self._attempted is None and raw == self._current

    def check(self, raw):
        self.require_idle()
        if self._attempted is not None:
            raise ValueError("reload unconfirmed quest checkpoint")
        if raw != self._current:
            raise ValueError("rewound or unrelated quest checkpoint")

    def publish(self, store, slot, before, after):
        self.check(before)
        if type(after) is not str or after == before:
            raise ValueError("expected a changed quest checkpoint")
        # Leave both candidates outstanding if replace or readback raises.
        self._attempted = after
        self._publishing = True
        try:
            save_verified(store, slot, after)
        finally:
            self._publishing = False
        self.confirm(after)

    def confirm(self, raw):
        if self._publishing:
            raise ValueError("reload during quest checkpoint write")
        self.require_idle()
        if raw != self._current and (self._attempted is None or raw != self._attempted):
            raise ValueError("rewound or unrelated quest checkpoint")
        self._current = raw
        self._attempted = None


def save_verified(store, slot, payload):
    """Leave write exceptions to the caller. A failed read cannot establish a rollback."""
    store.save(slot, payload)
    try:
        saved = store.load(slot)
    except OSError as error:
        raise ValueError("unconfirmed quest checkpoint") from error
    if saved != payload:
        raise ValueError("unconfirmed quest checkpoint")
