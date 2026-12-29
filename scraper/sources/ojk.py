"""OJK: ojk.go.id/id/regulasi (ASP.NET list with postback paging) + detail pages for abstract and dates."""
import datetime
import re

from bs4 import BeautifulSoup

from ..common import excerpt, form_fields, next_postback, record, ws

LIST = "https://ojk.go.id/id/regulasi/default.aspx"
P = "ctl00$PlaceHolderMain$ctl01$"
JENIS_PREFIX = {"Peraturan OJK": "POJK", "Peraturan ADK": "PADK", "Surat Edaran OJK": "SEOJK"}


def parse_list(soup):
    out = []
    for tr in soup.select("table tr"):
        td = tr.find_all("td")
        a = tr.find("a", href=True)
        if len(td) < 2 or not a:
            continue
        lines = [ws(x) for x in td[1].get_text("\n").split("\n") if ws(x)]
        meta = [ws(x) for x in (lines[-1] if lines else "").split("•")]
        url = a["href"] if a["href"].startswith("http") else "https://ojk.go.id" + a["href"]
        out.append(dict(no=ws(td[0].get_text()), judul=" ".join(lines[:-1]) or ws(a.get_text()),
                        jenis=meta[0] if meta else "", sektor=meta[1] if len(meta) > 1 else "",
                        tag=meta[2] if len(meta) > 2 else "", url=url))
    return out


def ojk_key(no, jenis):
    no = ws(no)
    m = re.search(r"(\d+)\s*/\s*(POJK|SEOJK|PADK)\.?\s*\d*\s*/\s*(\d{4})", no, re.I)
    if m:
        return (m.group(2).upper(), int(m.group(1)), m.group(3))
    m = re.fullmatch(r"(PADK|POJK|SEOJK)\s+(\d+)/(\d{4})", no, re.I)  # our own display form
    if m:
        return (m.group(1).upper(), int(m.group(2)), m.group(3))
    m = re.search(r"(PADK|POJK|SEOJK)?\s*(?:Nomor\s*)?(\d+)\s+Tahun\s+(\d{4})", no, re.I)
    if m:
        t = (m.group(1) or JENIS_PREFIX.get(jenis, "")).upper()
        return (t, int(m.group(2)), m.group(3)) if t else None
    return None


def parse_detail(html):
    soup = BeautifulSoup(html, "lxml")
    m = soup.find("main") or soup.body or soup
    for x in m(["script", "style"]):
        x.decompose()
    t = m.get_text("\n")
    i = t.find("Sektor :")
    t = t[i:] if i >= 0 else t
    t = re.sub(r"[ \t]+", " ", t)

    def g(lab):
        mm = re.search(lab + r"\s*:\s*\n?\s*([^\n]+)", t)
        return mm.group(1).strip() if mm else ""

    tb = g("Tanggal Berlaku")
    mm = re.match(r"(\d{1,2})/(\d{1,2})/(\d{4})", tb)
    tanggal = f"{mm.group(3)}-{int(mm.group(1)):02d}-{int(mm.group(2)):02d}" if mm else ""
    ab = ""
    hits = list(re.finditer(r"Abstrak\s*:", t))
    if hits:
        ab = re.split(r"Catatan\s*:", t[hits[-1].end():])[0]
    flat = ws(t)
    cabut = " ".join(s for s in re.split(r"(?<=[.;])\s+", flat) if re.search(r"dicabut|dinyatakan tidak berlaku", s, re.I))
    pdf = [a["href"] for a in soup.select('a[href$=".pdf"]')][:1]
    return dict(nomor_regulasi=g("Nomor Regulasi"), subsektor=g("SubSektor"), tanggal=tanggal,
                ringkasan=excerpt(ab) if ws(ab) else "", teks_cabut=cabut[:4000],
                pdf=("https://ojk.go.id" + pdf[0] if pdf and pdf[0].startswith("/") else (pdf[0] if pdf else "")))


def to_record(row, det):
    no = det.get("nomor_regulasi") or row["no"]
    key = ojk_key(no, row["jenis"])
    if key and 1990 <= int(key[2]) <= datetime.date.today().year + 1:
        yr = key[2]
    else:
        m = re.search(r"((?:19|20)\d{2})$", ws(no)) or re.search(r"(\d{4})", row.get("tag") or "")
        yr = m.group(1) if m else ""
    nomor = f"{key[0]} {key[1]}/{key[2]}" if key and "/" not in no else ws(no)
    return record(lembaga="OJK", nomor=nomor, judul=ws(row["judul"]), jenis=row["jenis"], sektor=row["sektor"],
                  subsektor=det.get("subsektor", ""), tahun=yr, tanggal=det.get("tanggal", ""), url=row["url"],
                  ringkasan=det.get("ringkasan", ""), teks_cabut=det.get("teks_cabut", ""), pdf=det.get("pdf", ""))


def _search(http, year):
    soup = http.soup(LIST)
    data = form_fields(soup)
    btn = soup.find(id="ButtonSearch")
    data.update({P + "DropDownListSektor": "0", P + "DropDownListSubSektor": "0", P + "DropDownListJenisRegulasi": "0",
                 P + "DropDownListTahun": str(year), "__EVENTTARGET": "", "__EVENTARGUMENT": ""})
    if btn is not None:
        data[btn["name"]] = btn.get("value", "")
    return BeautifulSoup(http.post(LIST, data=data).text, "lxml")


def _pages(http, year, max_pages):
    soup = _search(http, year)
    last = 0
    for _ in range(max_pages):
        yield parse_list(soup)
        cur, target = next_postback(soup, "DataPager")
        if not target or (cur or 0) <= last:
            return
        last = cur
        data = form_fields(soup)
        data.update({"__EVENTTARGET": target, "__EVENTARGUMENT": ""})
        soup = BeautifulSoup(http.post(LIST, data=data).text, "lxml")


def fetch(http, known, mode, log):
    """New OJK records not in `known` (a set of URLs). quick: newest pages; full: every year since 2013."""
    rows, seen = [], set()
    years = [0] if mode == "quick" else list(range(datetime.date.today().year, 2012, -1))
    for y in years:
        n = 0
        for page in _pages(http, y, 3 if mode == "quick" else 400):
            fresh = [r for r in page if r["url"] not in seen]
            seen.update(r["url"] for r in fresh)
            rows += [r for r in fresh if r["url"] not in known]
            n += len(fresh)
            if mode == "quick" and fresh and all(r["url"] in known for r in fresh):
                break
        log(f"OJK tahun {y or 'semua'}: {n} baris dibaca")
    out = []
    for r in rows:
        try:
            det = parse_detail(http.get(r["url"]).text)
        except Exception as e:  # keep the listing even when one detail page fails
            log(f"OJK detail gagal {r['url']}: {e}")
            det = {}
        out.append(to_record(r, det))
    return out
