"""AAOIFI: titles of issued standards only. The standards themselves are sold or subscriber-only, so no text is taken."""
import re

from ..common import record, ws

PAGES = {"Accounting Standards": "https://aaoifi.com/accounting-standards-2/?lang=en",
         "Shari'ah Standards": "https://aaoifi.com/issued-standards-4/?lang=en",
         "Governance Standards": "https://aaoifi.com/issued-standards-2/?lang=en",
         "Code of Ethics": "https://aaoifi.com/issued-standards-3/?lang=en",
         "Auditing Standards": "https://aaoifi.com/issued-standards-5/?lang=en"}
ARAB = re.compile(r"[\u0600-\u06FF].*$")


def parse_page(soup, jenis, url):
    out = []
    main = soup.select_one(".entry-content") or soup.find("article") or soup
    for tr in main.select("tr"):
        td = tr.find("td")  # first cell is English, second the Arabic title
        en = ws(ARAB.sub("", ws(td.get_text(" ")))) if td else ""
        if len(en) < 8 or not re.search(r"standard|framework|code|statement", en, re.I):
            continue
        m = re.search(r"(Financial Accounting|Shari.?ah|Governance|Auditing|Ethics)?\s*Standard\s*(?:No\.?)?\s*\(?(\d+)\)?", en, re.I)
        nomor = ""
        if m:
            pre = {"financial accounting": "FAS", "shari'ah": "SS", "shariah": "SS", "shari’ah": "SS", "governance": "GS",
                   "auditing": "ASIFI", "ethics": "Ethics"}.get((m.group(1) or "").lower(), "Std")
            nomor = f"{pre} {m.group(2)}"
        a = tr.find("a", href=True)
        out.append(record(lembaga="AAOIFI", nomor=nomor, judul=en, jenis=jenis, sektor="Standar Internasional Keuangan Syariah",
                          status="Tidak tercantum", sumber_status="Isi standar berbayar, hanya judul yang dicatat",
                          url=(a["href"] if a else url + "#" + (nomor or en[:40]).replace(" ", "-"))))
    return out


def fetch(http, known, mode, log):
    if mode == "quick":
        return []  # standards change a few times a year; the weekly full run is enough
    out, fails = [], 0
    for jenis, url in PAGES.items():
        try:
            rows = parse_page(http.soup(url), jenis, url)
        except Exception as e:
            log(f"AAOIFI {jenis} gagal: {e}")
            fails += 1
            continue
        log(f"AAOIFI {jenis}: {len(rows)} judul")
        out += [r for r in rows if r["url"] not in known]
    if fails == len(PAGES):
        raise RuntimeError("semua halaman AAOIFI gagal diakses")
    return out
