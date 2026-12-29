"""IFSB: standards and technical notes, one entry per English PDF, titled by the nearest heading."""
import re

from ..common import record, ws

PAGES = {"Standard": "https://www.ifsb.org/standards-page/", "Technical Note": "https://www.ifsb.org/technical-notes/"}


def parse_page(soup, jenis):
    out, seen = [], set()
    for a in soup.find_all("a", href=True):
        if ws(a.get_text()).upper() != "ENGLISH" or not a["href"].lower().endswith(".pdf") or a["href"] in seen:
            continue
        seen.add(a["href"])
        c, title = a, ""
        for _ in range(8):
            c = c.parent
            if c is None:
                break
            h = c.find(["h2", "h3", "h4"])
            if h and len(ws(h.get_text())) > 15:
                title = ws(h.get_text())
                break
        fname = a["href"].rsplit("/", 1)[-1]
        m = re.search(r"\b(IFSB|TN|GN)-?(\d+)", fname, re.I)
        code = f"{m.group(1).upper()}-{m.group(2)}" if m else ""
        if not title:
            title = ws(re.sub(r"[-_]+", " ", re.sub(r"\.pdf$", "", fname, flags=re.I)))
        # shortcut: upload year stands in for the issue year, except the October 2023 site-wide re-upload
        yr = re.search(r"\b((?:19|20)\d{2})\b", fname) or re.search(r"/uploads/(20(?!23/10)\d{2})/(?!.*\b20\d{2}\b)", a["href"])
        out.append(record(lembaga="IFSB", nomor=code, judul=title, jenis=jenis, sektor="Standar Prudensial Keuangan Syariah",
                          tahun=yr.group(1) if yr else "", status="Tidak tercantum",
                          sumber_status="Situs IFSB tidak mencantumkan status", url=a["href"], pdf=a["href"]))
    return out


def fetch(http, known, mode, log):
    if mode == "quick":
        return []  # a few new documents a year; the weekly full run is enough
    out, fails = [], 0
    for jenis, url in PAGES.items():
        try:
            rows = parse_page(http.soup(url), jenis)
        except Exception as e:
            log(f"IFSB {jenis} gagal: {e}")
            fails += 1
            continue
        log(f"IFSB {jenis}: {len(rows)}")
        out += [r for r in rows if r["url"] not in known]
    if fails == len(PAGES):
        raise RuntimeError("semua halaman IFSB gagal diakses")
    return out
