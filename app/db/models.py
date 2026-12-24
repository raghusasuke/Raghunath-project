"""MongoDB collection names and converters for desktop view objects."""
from datetime import date, datetime, timezone
from decimal import Decimal
from types import SimpleNamespace
from bson.decimal128 import Decimal128

Role, User, Case, Evidence, Parsed = "roles", "users", "cases", "evidence_files", "parsed_records"
CDR, IPDR, CAF, Bank = "cdr_records", "ipdr_records", "caf_records", "bank_transactions"
Session_, Message, Report, AuditLog = "chat_sessions", "chat_messages", "generated_reports", "audit_logs"
Templates = "document_templates"
COLLECTIONS = (Role, User, Case, Evidence, Parsed, CDR, IPDR, CAF, Bank, Session_,
               Message, Report, AuditLog, Templates)

def encode(value):
    if isinstance(value, Decimal):
        return Decimal128(value)
    if isinstance(value, date) and not isinstance(value, datetime):
        return value.isoformat()
    return value

def row(document):
    if document is None:
        return None
    values = {k: v.to_decimal() if isinstance(v, Decimal128) else v for k, v in document.items()}
    values["id"] = values.pop("_id")
    for key in ("incident_date", "txn_date", "activated"):
        if isinstance(values.get(key), str):
            values[key] = date.fromisoformat(values[key])
    # Source timestamps are wall-clock values; audit timestamps are UTC.
    for key in ("started_at", "ended_at"):
        if isinstance(values.get(key), datetime):
            values[key] = values[key].replace(tzinfo=None)
    if isinstance(values.get("created_at"), datetime) and values["created_at"].tzinfo is None:
        values["created_at"] = values["created_at"].replace(tzinfo=timezone.utc)
    return SimpleNamespace(**values)
