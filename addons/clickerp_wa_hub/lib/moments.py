from datetime import UTC, datetime

from odoo import fields


def moment_of(value):
    try:
        parsed = datetime.fromisoformat(str(value).replace('Z', '+00:00'))
    except ValueError:
        return fields.Datetime.now()
    return parsed.astimezone(UTC).replace(tzinfo=None, microsecond=0) if parsed.tzinfo else parsed.replace(microsecond=0)
