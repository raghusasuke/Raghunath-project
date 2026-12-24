"""Field converters and the column specification for each record type."""
import ipaddress, re
from datetime import datetime
from decimal import Decimal, InvalidOperation

FORMATS = [d + t for d in ("%Y-%m-%d", "%d-%m-%Y", "%d/%m/%Y") for t in ("", " %H:%M", " %H:%M:%S")]

def when(v):
    for f in FORMATS:
        try:
            return datetime.strptime(v, f)
        except ValueError:
            pass
    raise ValueError("unrecognised date (use DD-MM-YYYY or YYYY-MM-DD)")

def day(v): return when(v).date()

def text(limit=None):
    def conv(v):
        if limit and len(v) > limit: raise ValueError("value too long")
        return v
    return conv

def number(v):
    v = v.replace(" ", "").replace("-", "")
    if not re.fullmatch(r"\+?\d{3,19}", v): raise ValueError("invalid number (check for scientific notation)")
    return v

def whole(low, high):
    def conv(v):
        if not v.isdigit() or not low <= int(v) <= high: raise ValueError("number out of range")
        return int(v)
    return conv

def money(v):
    try:
        d = Decimal(v.replace(",", ""))
    except InvalidOperation:
        raise ValueError("invalid amount")
    if not d.is_finite() or abs(d) >= Decimal("1e13") or d.as_tuple().exponent < -2:
        raise ValueError("invalid amount")
    return d

def ip(v): return str(ipaddress.ip_address(v))

def col(conv, *aliases, required=False): return conv, aliases, required

SPECS = {
 "CDR": {"calling": col(number, "calling_number", "a_party", required=True),
         "called": col(number, "called_number", "b_party", required=True),
         "started_at": col(when, "date_time", "call_time", required=True),
         "duration_s": col(whole(0, 10**6), "duration"), "call_type": col(text(20)),
         "imei": col(number), "imsi": col(number), "cell_id": col(text(40))},
 "IPDR": {"src_ip": col(ip, "source_ip", required=True), "dst_ip": col(ip, "destination_ip", required=True),
          "src_port": col(whole(0, 65535), "source_port"), "dst_port": col(whole(0, 65535), "destination_port"),
          "started_at": col(when, "session_start", required=True), "ended_at": col(when, "session_end"),
          "bytes": col(whole(0, 10**15), "data_volume")},
 "CAF": {"subscriber": col(text(120), "subscriber_name", "name", required=True), "address": col(text()),
         "sim": col(number, "sim_number", "mobile_number", required=True), "operator": col(text(80)),
         "activated": col(day, "activation_date")},
 "BANK": {"txn_date": col(day, "date", "transaction_date", required=True), "narration": col(text()),
          "debit": col(money, "withdrawal"), "credit": col(money, "deposit"), "balance": col(money),
          "reference": col(text(80), "transaction_reference", "ref_no")},
}
