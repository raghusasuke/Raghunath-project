"""Indicators for investigator verification. None of them is a finding of wrongdoing."""
import re
from collections import Counter, defaultdict
from datetime import timedelta
from decimal import Decimal
from pathlib import Path
from statistics import mean, pstdev
from app.core.auth import audit
from app.core.cases import _owned
from app.db.database import write
from app.db.models import Parsed, Evidence, CDR, IPDR, CAF, Bank

def phone(v):
    """Compare Indian numbers with or without the 0 / 91 prefix."""
    d = (v or "").lstrip("+")
    if len(d) == 12 and d.startswith("91"): return d[2:]
    if len(d) == 11 and d.startswith("0"): return d[1:]
    return d

def cite(refs):
    refs = sorted(set(refs))
    return "; ".join(refs[:5]) + (f"; +{len(refs) - 5} more" if len(refs) > 5 else "")

def _load(db, case_id, model):
    parsed = {p.id: p for p in db.find(Parsed, {"case_id": case_id})}
    evidence = {e.id: e for e in db.find(Evidence, {"case_id": case_id})}
    out = []
    for r in db.find(model, {"case_id": case_id}, [("_id", 1)]):
        parent = parsed.get(r.record_id)
        source = evidence.get(parent.evidence_id) if parent else None
        if source:
            out.append((r, f"{Path(source.path).name} {parent.source_ref}"))
    return out

def spikes(daily):
    """Days above mean + 2 standard deviations, counting quiet days as zero."""
    if not daily: return []
    first, last = min(daily), max(daily)
    values = [daily.get(first + timedelta(i), 0) for i in range((last - first).days + 1)]
    if len(values) < 7: return []
    limit = mean(values) + 2 * pstdev(values)
    return sorted(d for d, n in daily.items() if n >= 5 and n > limit)

def analyse(uid, case_id):
    """Returns {view: (headers, rows, chart)}; chart is a list of (label, value)."""
    with write() as db:
        _owned(db, uid, case_id)
        cdr, ipdr, caf, bank = [_load(db, case_id, m) for m in (CDR, IPDR, CAF, Bank)]
        audit(db, uid, "analysis_run", case_id)

        pairs, seen = defaultdict(list), defaultdict(list)
        hours, hour_refs = Counter(), defaultdict(list)
        days, day_refs = Counter(), defaultdict(list)
        def note(value, kind, ref):
            if value: seen[value].append((kind, ref))
        for r, ref in cdr:
            a, b = phone(r.calling), phone(r.called)
            pairs[tuple(sorted((a, b)))].append(ref)
            note(a, "CDR", ref); note(b, "CDR", ref)
            hours[r.started_at.hour] += 1; hour_refs[r.started_at.hour].append(ref)
        for kind, rows, field in (("CDR", cdr, "started_at"), ("IPDR", ipdr, "started_at"), ("BANK", bank, "txn_date")):
            for r, ref in rows:
                when = getattr(r, field)
                d = when.date() if hasattr(when, "date") else when
                days[d] += 1; day_refs[d].append(ref)
        for r, ref in caf:
            note(phone(r.sim), "CAF", ref)
        for r, ref in bank:
            text = f"{r.narration or ''} {r.reference or ''}"
            for number in set(re.findall(r"(?<!\d)(?:91|0)?[6-9]\d{9}(?!\d)", text)) | \
                          {k for k in seen if len(k) >= 10 and k in text}:
                note(phone(number), "BANK", ref)
            note(r.reference, "BANK", ref)
        money = defaultdict(lambda: [Decimal(0), Decimal(0), []])
        for r, ref in bank:
            m = money[r.txn_date.strftime("%Y-%m")]
            m[0] += r.debit or 0; m[1] += r.credit or 0; m[2].append(ref)

    contacts = sorted(pairs.items(), key=lambda x: (-len(x[1]), x[0]))
    peak = set(spikes(days))
    matches = [(v, ", ".join(sorted({k for k, _ in hits})), len({ref for _, ref in hits}), cite(ref for _, ref in hits))
               for v, hits in sorted(seen.items())
               if len({k for k, _ in hits}) > 1 or len({ref for _, ref in hits if _ == "BANK"}) > 1]
    return {
        "Contacts": (["Numbers", "Calls/records", "Repeat", "Sources"],
                     [(" ↔ ".join(k), len(v), "yes" if len(v) > 1 else "no", cite(v)) for k, v in contacts],
                     [(f"{k[0][-4:]}-{k[1][-4:]}", len(v)) for k, v in contacts[:10]]),
        "Daily activity": (["Date", "Records", "Spike indicator", "Sources"],
                           [(d.isoformat(), days[d], "yes" if d in peak else "", cite(day_refs[d])) for d in sorted(days)],
                           [(d.strftime("%d-%m"), days[d]) for d in sorted(days)[-31:]]),
        "Time of day (calls)": (["Hour", "Records", "Sources"],
                                [(f"{h:02d}:00", hours[h], cite(hour_refs[h])) for h in sorted(hours)],
                                [(f"{h:02d}", hours[h]) for h in range(24)] if hours else []),
        "Financial (debits by month)": (["Month", "Debit", "Credit", "Sources"],
                                        [(k, v[0], v[1], cite(v[2])) for k, v in sorted(money.items())],
                                        [(k, float(v[0])) for k, v in sorted(money.items())][-24:]),
        "Cross-record matches": (["Value", "Record types", "Rows", "Sources"], matches, []),
    }
