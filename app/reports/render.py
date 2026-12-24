"""A document is a list of ("h", text), ("p", text) and ("t", headers, rows) blocks."""
import io
from html import escape
from PySide6.QtCore import QBuffer, QByteArray, QIODevice
from PySide6.QtGui import QPageSize, QPdfWriter, QTextDocument
from docx import Document

def txt(blocks):
    lines = []
    for kind, *data in blocks:
        if kind == "t":
            lines += [" | ".join(data[0])] + [" | ".join(map(str, row)) for row in data[1]]
        else:
            lines.append(data[0].upper() if kind == "h" else data[0])
        lines.append("")
    return "\n".join(lines).encode("utf-8-sig")

def docx(blocks):
    doc = Document()
    for kind, *data in blocks:
        if kind == "h":
            doc.add_heading(data[0], level=1)
        elif kind == "p":
            doc.add_paragraph(_clean(data[0]))
        else:
            table = doc.add_table(rows=1, cols=len(data[0]), style="Table Grid")
            for cell, value in zip(table.rows[0].cells, data[0]):
                cell.text = value
            for row in data[1]:
                for cell, value in zip(table.add_row().cells, row):
                    cell.text = _clean(value)
    out = io.BytesIO(); doc.save(out)
    return out.getvalue()

def _clean(value):
    return "".join(c for c in str(value) if c in "\n\t" or ord(c) >= 32)

def pdf(blocks):
    """Qt is used instead of ReportLab because it shapes Tamil text correctly."""
    def e(v): return escape(str(v)).replace("\n", "<br>")
    html = []
    for kind, *data in blocks:
        if kind == "t":
            head = "".join(f"<th>{e(h)}</th>" for h in data[0])
            body = "".join("<tr>" + "".join(f"<td>{e(v)}</td>" for v in row) + "</tr>" for row in data[1])
            html.append(f"<table border='1' cellspacing='0' cellpadding='3' width='100%'><tr>{head}</tr>{body}</table>")
        else:
            tag = "h3" if kind == "h" else "p"
            html.append(f"<{tag}>{e(data[0])}</{tag}>")
    data = QByteArray()
    buffer = QBuffer(data); buffer.open(QIODevice.WriteOnly)
    writer = QPdfWriter(buffer)
    writer.setPageSize(QPageSize(QPageSize.A4))
    doc = QTextDocument(); doc.setHtml("".join(html)); doc.print_(writer)
    buffer.close()
    return bytes(data)

FORMATS = {"PDF": pdf, "DOCX": docx, "TXT": txt}
