"""Bank Indonesia: bi.go.id/id/publikasi/peraturan (ASP.NET list with postback paging) + detail pages for status and ringkasan."""
import re

from bs4 import BeautifulSoup

from ..common import excerpt, form_fields, next_postback, record, tanggal_id, ws

LIST = "https://www.bi.go.id/id/publikasi/peraturan/default.aspx"
BASE = "https://www.bi.go.id"


def parse_list(soup):
    out = []
    for it in soup.select(".berita-item-ubaed"):
        a = it.select_one("a.link-berita-item-sp-iru")
        if not a:
            continue
        lines = [ws(x) for x in it.get_text("\n").split("\n") if ws(x)]
        meta = [ws(x) for x in (lines[-1] if lines else "").split("•")]
        href = a.get("href", "")
        out.append(dict(judul=ws(a.get_text()), tgl=lines[-2] if len(lines) > 1 else "", jenis=meta[0],
                        kat=meta[1] if len(meta) > 1 else "", url=href if href.startswith("http") else BASE + href))
    return out


def bi_nomor(j):
    j = ws(j)
    u = j.upper()
    pre = "PADG" if "ANGGOTA DEWAN GUBERNUR" in u else "SEBI" if "SURAT EDARAN" in u else "PBI"
    m = re.search(r"(?:Nomor|No\.?)\s*(\d+)\s*/\s*(\d+)\s*/\s*([A-Z]+)(?:\s*/\s*(\d{4}))?", j, re.I)
    if m:
        return f"{pre} {m.group(1)}/{m.group(2)}/{m.group(3).upper()}" + (f"/{m.group(4)}" if m.group(4) else "")
    m = re.search(r"(?:Nomor|No\.?)\s*(\d+)\s+Tahun\s+(\d{4})", j, re.I)
    if m:
        return f"{pre} {m.group(1)}/{m.group(2)}"
    m = re.search(r"(?:Nomor|No\.?)\s*(\d+)\s*$", j, re.I)
    return f"{pre} {m.group(1)}" if m else ""


def parse_detail(html):
    soup = BeautifulSoup(html, "lxml")
    for x in soup(["script", "style"]):
        x.decompose()
    t = re.sub(r"[ \t]+", " ", soup.get_text("\n"))
    t = re.sub(r"\s*\n\s*", "\n", t)
    i = t.find("\nJudul")
    t = t[i:] if i >= 0 else ""
    lines = [x.strip() for x in t.split("\n")]
    st = next((x for x in lines[1:10] if re.fullmatch(r"(Tidak )?Berlaku|Dicabut.*", x)), "")
    k = t.find("Ringkasan")
    body = t[k + 9:] if k >= 0 else ""
    if not body:
        k = t.find("Page Content")
        body = re.sub(r"RINGKASAN[^\n]*", "", t[k + 12:] if k >= 0 else "")
    body = ws(re.sub(r"^\s*:", "", body))
    if re.search(r"Peraturan\s*:|IKHTISAR", body[:300], re.I):
        mb = re.search(r"Berlaku\s*:[^.]*?(?:\d{4}|diundangkan|ditetapkan)\.?\s*", body[:1200], re.I)
        ml = re.search(r"Latar\s+Belakang|\bI\.\s|\b1\.\s", body[:1500], re.I)
        body = body[mb.end():] if mb else body[ml.start():] if ml else ""
    if re.search(r"Lampiran \d+|KontakContact|\.zip|\.pdf", body[:300]) or len(body) < 80:
        body = ""
    pdf = [a["href"] for a in soup.select('a[href$=".pdf"]')][:1]
    return dict(status=st, ringkasan=excerpt(body) if body else "",
                pdf=(BASE + pdf[0] if pdf and pdf[0].startswith("/") else (pdf[0] if pdf else "")))


def to_record(row, det):
    jud = ws(row["judul"])
    head = re.split(r"\s+(?:tentang|perihal|tanggal)\s+", jud, maxsplit=1, flags=re.I)[0]
    nomor = bi_nomor(head)
    tanggal = tanggal_id(row["tgl"])
    yr = tanggal[:4]
    if nomor and re.fullmatch(r"\w+ \d+", nomor):
        nomor += "/" + yr
    tentang = re.split(r"\s+(?:tentang|perihal)\s+", jud, maxsplit=1, flags=re.I)
    st = det.get("status", "")
    return record(lembaga="BI", nomor=nomor or ws(tentang[0])[:60], judul=ws(tentang[1]) if len(tentang) > 1 else jud,
                  jenis=row["jenis"], sektor=row["kat"], tahun=yr, tanggal=tanggal, url=row["url"],
                  status=st or "Tidak diketahui", sumber_status="Situs BI" if st else "Tidak tercantum",
                  ringkasan=det.get("ringkasan", ""), pdf=det.get("pdf", ""))


def fetch(http, known, mode, log, recheck=()):
    """New BI records; in full mode also re-reads detail pages of `recheck` URLs so status changes are caught."""
    soup = http.soup(LIST)
    rows, seen, last = [], set(), 0
    for _ in range(3 if mode == "quick" else 400):
        page = parse_list(soup)
        fresh = [r for r in page if r["url"] not in seen]
        seen.update(r["url"] for r in fresh)
        rows += fresh
        if not fresh or (mode == "quick" and all(r["url"] in known for r in fresh)):
            break
        y = tanggal_id(fresh[-1]["tgl"])[:4]
        if y and int(y) < 2013:
            break
        cur, target = next_postback(soup, "DataPagerPeraturan")
        if not target or (cur or 0) <= last:
            break
        last = cur
        data = form_fields(soup)
        data.update({"__EVENTTARGET": target, "__EVENTARGUMENT": ""})
        soup = BeautifulSoup(http.post(LIST, data=data).text, "lxml")
    log(f"BI: {len(rows)} baris daftar dibaca")
    todo = [r for r in rows if r["url"] not in known and tanggal_id(r["tgl"])[:4] >= "2013"]
    todo += [r for r in rows if r["url"] in set(recheck)]
    out = []
    for r in todo:
        try:
            det = parse_detail(http.get(r["url"]).text)
        except Exception as e:
            log(f"BI detail gagal {r['url']}: {e}")
            det = {}
        out.append(to_record(r, det))
    return out
