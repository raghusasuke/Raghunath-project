from sqlalchemy import (Column, Integer, BigInteger, String, Text, Date, DateTime, Numeric,
                        ForeignKey, ForeignKeyConstraint, UniqueConstraint, func)
from sqlalchemy.dialects.postgresql import JSONB
from sqlalchemy.orm import DeclarativeBase

class Base(DeclarativeBase):
    pass

def pk(): return Column(Integer, primary_key=True)
def fk(target, null=False): return Column(ForeignKey(target), nullable=null, index=True)
def created(): return Column(DateTime(timezone=True), server_default=func.now(), nullable=False)

def table(name, /, **cols):
    args = cols.pop("args", None)
    attrs = {"__tablename__": name, "id": pk(), **cols}
    if args: attrs["__table_args__"] = args
    return type(name.title().replace("_", ""), (Base,), attrs)

def same_case(column, parent):
    """Composite key: a child row can only point to a parent in its own case."""
    return ForeignKeyConstraint([column, "case_id"], [f"{parent}.id", f"{parent}.case_id"])

Role = table("roles", name=Column(String(40), unique=True, nullable=False))
User = table("users", username=Column(String(60), unique=True, nullable=False),
             password_hash=Column(String(100), nullable=False), role_id=fk("roles.id"),
             created_at=created())
Case = table("cases", crime_number=Column(String(60), nullable=False), incident_date=Column(Date),
             police_station=Column(String(120), nullable=False), district=Column(String(80), nullable=False),
             description=Column(Text), evidence_folder=Column(Text), status=Column(String(20), server_default="active"),
             created_by=fk("users.id"), created_at=created(),
             args=(UniqueConstraint("crime_number", "police_station"),))
Evidence = table("evidence_files", case_id=fk("cases.id"), path=Column(Text, nullable=False),
                 size_bytes=Column(BigInteger), sha256=Column(String(64), nullable=False),
                 status=Column(String(20), server_default="scanned"), created_at=created(),
                 args=(UniqueConstraint("id", "case_id"),))
Parsed = table("parsed_records", case_id=fk("cases.id"), evidence_id=Column(Integer, nullable=False),
               source_ref=Column(String(80), nullable=False), record_type=Column(String(10), nullable=False),
               raw=Column(JSONB, nullable=False),
               args=(UniqueConstraint("id", "case_id"), same_case("evidence_id", "evidence_files")))

def record(name, **cols):
    return table(name, case_id=fk("cases.id"), record_id=Column(Integer, unique=True, nullable=False),
                 args=(same_case("record_id", "parsed_records"),), **cols)

def s(n=80): return Column(String(n))
def t(): return Column(DateTime)

CDR = record("cdr_records", calling=s(20), called=s(20), started_at=t(), duration_s=Column(Integer),
       call_type=s(20), imei=s(20), imsi=s(20), cell_id=s(40))
IPDR = record("ipdr_records", src_ip=s(45), dst_ip=s(45), src_port=Column(Integer), dst_port=Column(Integer),
       started_at=t(), ended_at=t(), bytes=Column(BigInteger))
CAF = record("caf_records", subscriber=s(120), address=Column(Text), sim=s(30), operator=s(), activated=Column(Date))
Bank = record("bank_transactions", txn_date=Column(Date), narration=Column(Text), debit=Column(Numeric(16, 2)),
       credit=Column(Numeric(16, 2)), balance=Column(Numeric(16, 2)), reference=s())

Session_ = table("chat_sessions", case_id=fk("cases.id"), user_id=fk("users.id"), title=s(200),
                 created_at=created(), args=(UniqueConstraint("id", "case_id"),))
Message = table("chat_messages", case_id=fk("cases.id"), session_id=Column(Integer, nullable=False),
      role=s(20), content=Column(Text, nullable=False), citations=Column(JSONB), created_at=created(),
      args=(same_case("session_id", "chat_sessions"),))
Report = table("generated_reports", case_id=fk("cases.id"), user_id=fk("users.id"), kind=s(40),
      version=Column(Integer, nullable=False), path=Column(Text, nullable=False), created_at=created(),
      args=(UniqueConstraint("case_id", "kind", "version"),))
AuditLog = table("audit_logs", user_id=fk("users.id", True), case_id=fk("cases.id", True),
      action=Column(String(60), nullable=False), detail=Column(Text), created_at=created())
table("document_templates", name=Column(String(120), unique=True, nullable=False), body=Column(Text, nullable=False))
