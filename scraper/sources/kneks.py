"""KNEKS: e-Pustaka JSON (cms.kneks.go.id/files) — categories Regulasi and Roadmap/Masterplan only."""
import datetime

from ..common import excerpt, record, strip_html, ws

CATS = {5: "Regulasi", 1: "Roadmap/Masterplan"}
JUNK = ("a simple pdf file", "probe")


def to_record(d):
    raw = d.get("date") or ""
    try:  # stored as UTC midnight of the previous day; shift to Jakarta time
        tgl = (datetime.datetime.fromisoformat(raw.replace("Z", "+00:00")) + datetime.timedelta(hours=7)).date().isoformat()
    except ValueError:
        tgl = raw[:10]
    files = d.get("file") or []
    body = strip_html(d.get("content") or "")
    return record(lembaga="KNEKS", nomor="", judul=ws(d.get("title")), jenis=CATS[d["report_category_id"]],
                  sektor="Ekonomi dan Keuangan Syariah", tahun=tgl[:4], tanggal=tgl, status="Tidak tercantum",
                  sumber_status="KNEKS tidak mencantumkan status",
                  ringkasan=excerpt(body) if body and body != "-" and body.lower() != ws(d.get("title")).lower() else "",
                  url=files[0] if files else f"https://kneks.go.id/e-pustaka#{d.get('id')}", pdf=files[0] if files else "")


def fetch(http, known, mode, log):
    data = http.get("https://cms.kneks.go.id/files").json()
    out = [to_record(d) for d in data
           if d.get("report_category_id") in CATS and d.get("is_publish") == "on"
           and not any(j in ws(d.get("title")).lower() for j in JUNK)]
    out = [r for r in out if r["url"] not in known]
    log(f"KNEKS: {len(out)} dokumen baru")
    return out
