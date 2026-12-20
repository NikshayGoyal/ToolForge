"""A single bounded retry. Public interface never sees the target or score."""

from .contract import gate


def propose(row, first, backup=None):
    primary = first()
    reason = gate(primary, row)
    attempts = [reason]
    if reason == "accept":
        return primary, attempts
    if backup is not None:
        secondary = backup()
        attempts.append(gate(secondary, row))
        if attempts[-1] == "accept":
            return secondary, attempts
    return None, attempts
