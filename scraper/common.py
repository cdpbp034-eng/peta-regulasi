"""Shared helpers for all regulator scrapers."""
import re
import time

import requests
from bs4 import BeautifulSoup

UA = "Mozilla/5.0 (X11; Linux x86_64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/131.0 Safari/537.36 PetaRegulasiBot/1.0"
BULAN = {m: i + 1 for i, m in enumerate("Januari Februari Maret April Mei Juni Juli Agustus September Oktober November Desember".split())}
BULAN_PENDEK = {"jan": 1, "feb": 2, "mar": 3, "apr": 4, "mei": 5, "may": 5, "jun": 6, "jul": 7, "agt": 8, "agu": 8, "aug": 8,
                "sep": 9, "okt": 10, "oct": 10, "nop": 11, "nov": 11, "des": 12, "dec": 12}
ROMAWI = {"I": 1, "II": 2, "III": 3, "IV": 4, "V": 5, "VI": 6, "VII": 7, "VIII": 8, "IX": 9, "X": 10, "XI": 11, "XII": 12}


def ws(s):
    return re.sub(r"\s+", " ", (s or "").replace("\u200b", "")).strip()


def strip_html(s):
    return ws(BeautifulSoup(s or "", "lxml").get_text(" "))


def excerpt(s, n=20000):  # full summaries are kept in ringkasan.json; the dashboard row keeps a shorter cut
    s = ws(s)
    if len(s) <= n:
        return s
    cut = s[:n]
    j = max(cut.rfind(". "), cut.rfind("; "))
    return (cut[:j + 1] if j > n * 0.5 else cut.rsplit(" ", 1)[0]) + " …"


def tanggal_id(s):
    """'3 Desember 2026' -> '2026-12-03'; '' when unparseable."""
    p = ws(s).split()
    if len(p) == 3 and p[1] in BULAN and p[0].isdigit() and p[2].isdigit():
        return f"{p[2]}-{BULAN[p[1]]:02d}-{int(p[0]):02d}"
    return ""


class Http:
    """requests.Session with polite delay and retries; raises after the last attempt."""

    def __init__(self, delay=0.4, tries=4, timeout=60):
        self.s = requests.Session()
        self.s.headers.update({"User-Agent": UA, "Accept-Language": "id,en;q=0.8"})
        self.delay, self.tries, self.timeout = delay, tries, timeout

    def _go(self, method, url, **kw):
        last = None
        for k in range(self.tries):
            try:
                time.sleep(self.delay)
                r = self.s.request(method, url, timeout=self.timeout, **kw)
                if r.status_code >= 500 or r.status_code == 429:
                    raise requests.HTTPError(f"HTTP {r.status_code}")
                r.raise_for_status()
                return r
            except requests.RequestException as e:
                last = e
                time.sleep(3 * (k + 1))
        raise RuntimeError(f"{method} {url} gagal: {last}")

    def get(self, url, **kw):
        return self._go("GET", url, **kw)

    def post(self, url, **kw):
        return self._go("POST", url, **kw)

    def soup(self, url, **kw):
        return BeautifulSoup(self.get(url, **kw).text, "lxml")


def form_fields(soup):
    """All successful fields of the first <form>, as ASP.NET postbacks expect (submit buttons excluded)."""
    f = soup.find("form")
    data = {}
    if not f:
        return data
    for el in f.find_all(["input", "select", "textarea"]):
        name = el.get("name")
        if not name:
            continue
        t = (el.get("type") or "").lower()
        if el.name == "input" and t in ("submit", "button", "image", "reset", "file"):
            continue
        if el.name == "input" and t in ("checkbox", "radio") and not el.has_attr("checked"):
            continue
        if el.name == "select":
            opt = el.find("option", selected=True) or el.find("option")
            data[name] = opt.get("value", opt.get_text()) if opt else ""
        elif el.name == "textarea":
            data[name] = el.get_text()
        else:
            data[name] = el.get("value", "")
    return data


def next_postback(soup, pager_id_part):
    """In an ASP.NET DataPager, the __doPostBack target of the link after the current page, or None."""
    els = [e for e in soup.select(f"[id*={pager_id_part}] a, [id*={pager_id_part}] span") if not e.find(True)]
    cur = next((i for i, e in enumerate(els) if e.name == "span" and ws(e.get_text()).isdigit()), None)
    if cur is None:
        return None, None
    for e in els[cur + 1:]:
        m = re.search(r"__doPostBack\('([^']+)'", e.get("href") or "")
        if e.name == "a" and m:
            return int(ws(els[cur].get_text())), m.group(1)
    return int(ws(els[cur].get_text())), None


def record(**kw):
    base = dict(lembaga="", nomor="", judul="", jenis="", sektor="", subsektor="", tahun="", tanggal="",
                status="", status_oleh="", sumber_status="", ringkasan="", url="", pdf="", teks_cabut="")
    base.update({k: (v if v is not None else "") for k, v in kw.items()})
    return base
