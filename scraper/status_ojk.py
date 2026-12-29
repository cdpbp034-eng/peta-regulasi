"""OJK pages state no status, so infer it from other OJK records that revoke or amend a regulation."""
import re

from .sources.ojk import ojk_key

REF = re.compile(r"(?:Peraturan Otoritas Jasa Keuangan|POJK|Surat Edaran Otoritas Jasa Keuangan|SEOJK|"
                 r"Peraturan Anggota Dewan Komisioner Otoritas Jasa Keuangan|PADK(?: OJK)?)\s*(?:Nomor|No\.?)?\s*(\d+)\s*"
                 r"(?:/\s*(POJK|SEOJK|PADK)\.?\s*\d*\s*/\s*(\d{4})|\s+Tahun\s+(\d{4}))", re.I)
RANK = {"Dicabut": 3, "Dicabut sebagian": 2, "Diubah": 1}


def refs(text):
    out = []
    for m in REF.finditer(text):
        head = m.group(0).upper()
        t = m.group(2).upper() if m.group(2) else (
            "SEOJK" if "SURAT EDARAN" in head or "SEOJK" in head else
            "PADK" if "DEWAN KOMISIONER" in head or "PADK" in head else "POJK")
        out.append(((t, int(m.group(1)), m.group(3) or m.group(4)), m.start()))
    return out


def apply(records):
    """Set status/status_oleh/sumber_status on every OJK record in place."""
    ojk = [r for r in records if r["lembaga"] == "OJK"]
    key_of = {id(r): ojk_key(r["nomor"], r["jenis"]) for r in ojk}
    bykey = {}
    for r in ojk:
        if key_of[id(r)]:
            bykey.setdefault(key_of[id(r)], r)
    status = {}

    def mark(k, label, by):
        if k not in bykey or bykey[k] is by:
            return
        cur = status.get(k)
        if not cur or RANK[label] > RANK[cur[0]]:
            status[k] = (label, by["nomor"])
        elif cur[0] == label and by["nomor"] not in cur[1]:
            status[k] = (label, cur[1] + ", " + by["nomor"])

    for r in ojk:
        for sent in re.split(r"(?<=[.;])\s+", r.get("teks_cabut") or ""):
            if not re.search(r"dicabut|dinyatakan tidak berlaku", sent, re.I):
                continue
            for k, pos in refs(sent):
                partial = bool(re.search(r"\bPasal\b", sent[max(0, pos - 120):pos])) or bool(re.search(r"tidak berlaku bagi", sent, re.I))
                mark(k, "Dicabut sebagian" if partial else "Dicabut", r)
        t = r["judul"]
        if re.match(r"(Perubahan|Pencabutan)", t, re.I):
            for k, _ in refs(t)[:1]:
                mark(k, "Dicabut" if t.lower().startswith("pencabutan") else "Diubah", r)

    for r in ojk:
        s = status.get(key_of[id(r)])
        r["status"] = s[0] if s else "Tidak ada catatan pencabutan"
        r["status_oleh"] = s[1] if s else ""
        r["sumber_status"] = "Disimpulkan dari regulasi OJK lain" if s else "Disimpulkan (tidak ditemukan)"
