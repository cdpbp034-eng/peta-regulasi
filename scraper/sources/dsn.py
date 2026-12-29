"""DSN-MUI fatwa: dsnmui.or.id/kategori/fatwa/page/N/ — one table.pengurus per page."""
import re

from ..common import ROMAWI, record, ws

LIST = "https://dsnmui.or.id/kategori/fatwa/"


def parse_list(soup):
    out = []
    for tr in soup.select("table.pengurus tbody tr"):
        td = tr.find_all("td")
        if len(td) < 2:
            continue
        no = ws(td[0].get_text())
        a = tr.find("a", href=True)
        m = re.search(r"/([IVX]+)/(\d{4})$", no)
        bulan = ROMAWI.get(m.group(1)) if m else None
        out.append(record(lembaga="DSN-MUI", nomor=no, judul=ws(td[1].get_text()), jenis="Fatwa DSN-MUI",
                          sektor="Fatwa Keuangan Syariah", tahun=m.group(2) if m else "",
                          tanggal=f"{m.group(2)}-{bulan:02d}" if m and bulan else "",
                          status="Tidak tercantum", sumber_status="Situs DSN-MUI tidak mencantumkan status",
                          url=a["href"] if a else LIST + "#" + no, pdf=a["href"] if a else ""))
    return out


def fetch(http, known, mode, log):
    out = []
    for n in range(1, (3 if mode == "quick" else 60) + 1):
        try:
            page = parse_list(http.soup(LIST if n == 1 else f"{LIST}page/{n}/"))
        except RuntimeError:
            if n == 1:
                raise
            break  # past the last page the site answers 404
        if not page:
            break
        out += [r for r in page if r["url"] not in known]
        if mode == "quick" and all(r["url"] in known for r in page):
            break
    log(f"DSN-MUI: {len(out)} fatwa baru")
    return out
