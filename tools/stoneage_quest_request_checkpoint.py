"""Confirm a single-writer quest fixture before acknowledging a state change."""


def save_verified(store, slot, payload):
    """Leave write exceptions to the caller. A failed read cannot establish a rollback."""
    store.save(slot, payload)
    try:
        saved = store.load(slot)
    except OSError as error:
        raise ValueError("unconfirmed quest checkpoint") from error
    if saved != payload:
        raise ValueError("unconfirmed quest checkpoint")
