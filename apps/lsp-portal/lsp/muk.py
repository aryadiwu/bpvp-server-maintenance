"""Baca FR.APL.01 & FR.APL.02 (MUK, .docx) → data skema: nomor, standar unit, elemen + KUK, persyaratan.

Hanya pustaka standar (zipfile + ElementTree). Format MUK LSP P2 BPVP Belitung:
  APL-02: tabel per unit — "Unit Kompetensi N | Kode Unit : … | Judul Unit : …", lalu baris
          "Elemen: … / Kriteria Unjuk Kerja: / 1.1 … / 1.2 …" dengan kolom K/BK/Bukti.
  APL-01: tabel skema (Judul/Nomor), tabel unit (No/Kode/Judul/Standar), tabel "Bukti Persyaratan Dasar"
          dan "Bukti Administratif".
"""
import io
import re
import zipfile
import xml.etree.ElementTree as ET

from django.db import transaction
from django.utils import timezone

W = "{http://schemas.openxmlformats.org/wordprocessingml/2006/main}"
ADM = re.compile(r"\b(KTP|KK|pas ?foto|kartu keluarga)\b", re.I)
NOMOR = re.compile(r"^\s*(\d+(\.\d+)*\.?|[a-z]\.|[-•–·])\s*", re.I)


class MUKError(ValueError):
    pass


def _ptext(p):
    return " ".join("".join(t.text or "" for t in p.iter(W + "t")).split())


def _cell(tc):
    return [x for x in (_ptext(p) for p in tc.iter(W + "p")) if x]


def _tables(data):
    try:
        root = ET.fromstring(zipfile.ZipFile(io.BytesIO(data)).read("word/document.xml"))
    except (zipfile.BadZipFile, KeyError, ET.ParseError) as e:
        raise MUKError("Berkas bukan .docx yang valid.") from e
    out = []
    for tbl in root.iter(W + "tbl"):
        if tbl.find(f".//{W}tbl") is not None:          # tabel pembungkus: isi diambil dari tabel dalam
            continue
        out.append([[_cell(tc) for tc in tr.findall(W + "tc")] for tr in tbl.findall(W + "tr")])
    return out


def _flat(cell):
    return " ".join(cell)


def _bersih(s):
    return NOMOR.sub("", s).strip(" :.;").strip()


def _nilai_setelah(row, label):
    """Baris 'Label | : | nilai' → nilai (sel terakhir yang bukan ':' dan bukan label)."""
    cells = [_flat(c) for c in row]
    for i, c in enumerate(cells):
        if c.lower().startswith(label):
            rest = [x for x in cells[i + 1:] if x and x != ":"]
            return rest[-1].lstrip(": ").strip() if rest else ""
    return None


def _skema_info(tables):
    judul = nomor = ""
    for t in tables:
        for row in t:
            j, n = _nilai_setelah(row, "judul"), _nilai_setelah(row, "nomor")
            if j and not judul and not _flat(row[0]).lower().startswith("unit"):
                judul = j
            if n is not None and not nomor and n not in ("-", "–"):
                nomor = n
        if judul:
            break
    return judul, nomor


KODE_RE = re.compile(r"^[A-Z0-9][A-Z0-9]{0,4}\.[A-Z0-9.\s]{6,}\d$")


def _elemen_dari_sel(first):
    """Sel 'Elemen: … / Kriteria Unjuk Kerja: / 1.1 … ' → {judul, kuk}. Baris setelah judul dianggap KUK walau
    label 'Kriteria Unjuk Kerja' tidak ada."""
    judul_el, kuk = "", []
    for para in first:
        low = para.lower()
        if low.startswith("kriteria unjuk kerja") or low.startswith("kuk"):
            sisa = _bersih(re.sub(r"^(kriteria unjuk kerja|kuk)\s*:?", "", para, flags=re.I))
            if sisa:
                kuk.append(sisa)
        elif not judul_el and "elemen" in low[:16]:
            judul_el = _bersih(re.sub(r"^.*?elemen\s*:?", "", para, flags=re.I))
        elif not judul_el:
            judul_el = _bersih(para)
        else:
            kuk.append(_bersih(para))
    return {"judul": judul_el, "kuk": [x for x in kuk if x]} if judul_el else None


def _unit_per_baris(first):
    """Format ringkas: 'Unit Kompetensi: <judul> / Elemen: / <elemen 1> / <elemen 2>' (tanpa kode & KUK)."""
    judul, el, di_el = "", [], False
    for para in first:
        low = para.lower().lstrip("•·- ")
        if low.startswith("unit kompetensi"):
            judul = para.split(":", 1)[1].strip() if ":" in para else ""
        elif low.startswith("elemen"):
            di_el = True
            sisa = _bersih(re.sub(r"^.*?elemen\s*:?", "", para, flags=re.I))
            if sisa:
                el.append(sisa)
        elif di_el:
            el.append(_bersih(para))
    return {"kode": "", "judul": judul, "elemen": [{"judul": x, "kuk": []} for x in el if x]} if judul else None


def parse_apl02(data):
    """Tabel diproses berurutan: tabel 'Unit Kompetensi' membuka unit baru; baris setelah 'Dapatkah Saya'
    (di tabel itu atau tabel lanjutan) menjadi elemen unit tersebut."""
    tables = _tables(data)
    judul, nomor = _skema_info(tables)
    units, cur = [], None
    for t in tables:
        if not t or not t[0]:
            continue
        head = _flat(t[0][0]).lower()
        if head.startswith("unit komp"):
            cur = {"kode": "", "judul": "", "elemen": []}
            units.append(cur)
            mulai = False
        elif head.startswith("dapatkah saya"):
            mulai = True
        elif head.startswith("elemen") and cur is not None:
            mulai = True
        else:
            continue
        tanpa_label = []
        for row in t:
            k, j = _nilai_setelah(row, "kode unit"), _nilai_setelah(row, "judul unit")
            if cur is not None:
                if k is not None and not cur["kode"]:
                    cur["kode"] = k.replace(" ", "")
                if j is not None and not cur["judul"]:
                    cur["judul"] = j
            first = row[0] if row else []
            ft = _flat(first).lower()
            if ft.startswith("dapatkah saya"):
                mulai = True
                continue
            if not mulai:
                if cur is not None and k is None and j is None:
                    tanpa_label.append([_flat(c) for c in row if _flat(c)])
                continue
            if ft.startswith("unit kompetensi") and ":" in _flat(first)[:20]:
                u = _unit_per_baris(first)
                if u:
                    units.append(u)
                continue
            if cur is not None and first:
                el = _elemen_dari_sel(first)
                if el:
                    cur["elemen"].append(el)
        if cur is not None and not cur["kode"]:          # 'Unit Kompetensi 1 | C.28LOG20.003.2' / '| judul'
            for cells in tanpa_label:
                for c in cells:
                    if not cur["kode"] and KODE_RE.match(c.upper().replace(" ", "")):
                        cur["kode"] = c.replace(" ", "")
                    elif cur["kode"] and not cur["judul"] and not c.lower().startswith("unit komp"):
                        cur["judul"] = c
    units = [u for u in units if u["kode"] or (u["judul"] and u["elemen"])]
    if not units:
        raise MUKError("Tidak ditemukan tabel 'Unit Kompetensi' — pastikan ini FR.APL.02.")
    return {"judul": judul, "nomor": nomor, "units": units}


def parse_apl01(data):
    tables = _tables(data)
    judul, nomor = _skema_info(tables)
    units, dasar, adm = [], [], []
    for t in tables:
        head = " ".join(_flat(c) for c in (t[0] if t else []))
        hl = head.lower()
        if "kode unit" in hl and "judul unit" in hl:
            std = ""
            for row in t[1:]:
                c = [_flat(x) for x in row]
                if len(c) >= 3 and re.match(r"^[A-Z]", c[1] or ""):
                    std = (c[3] if len(c) > 3 and c[3] else std)
                    units.append({"kode": c[1].replace(" ", ""), "judul": c[2], "standar": std})
        elif "persyaratan dasar" in hl or "bukti administratif" in hl:
            tujuan = dasar if "persyaratan dasar" in hl else adm
            for row in t[1:]:
                c = [_flat(x) for x in row]
                if len(c) >= 2 and re.match(r"^\d+\.?$", c[0] or "") and c[1] and c[1] not in tujuan:
                    tujuan.append(c[1])
    for x in list(dasar):
        if ADM.search(x):
            dasar.remove(x)
            if x not in adm:
                adm.append(x)
    if not (units or dasar):
        raise MUKError("Tidak ditemukan daftar unit/persyaratan — pastikan ini FR.APL.01.")
    return {"judul": judul, "nomor": nomor, "units": units, "dasar": dasar, "administratif": adm}


SAMPAH = re.compile(r"[☐□●■▪\uf000-\uf0ff]")
EKOR = re.compile(r"\s*(Kriteria\s+Unjuk\s+Kerja|FR\.?\s*APL\.?\s*-?\s*0?2|K\s+BK)\s*:?\s*$", re.I)


def _rapikan_teks(t):
    t = SAMPAH.sub(" ", t or "")
    t = re.sub(r"^\s*Elemen\s*:\s*", "", t, flags=re.I)
    t = " ".join(t.split())
    while EKOR.search(t):
        t = EKOR.sub("", t).strip()
    return t.strip(" ;")


def rapikan_elemen(elemen):
    """Bersihkan artefak PDF/Word: kotak centang, label terbawa, potongan baris KUK (diawali huruf kecil)."""
    out = []
    for e in elemen:
        kuk = []
        for k in e.get("kuk", []):
            k = _rapikan_teks(k)
            if not k:
                continue
            if kuk and (k[0].islower() or len(k.split()) <= 2):
                kuk[-1] = f"{kuk[-1]} {k}"
            else:
                kuk.append(k)
        j = _rapikan_teks(e.get("judul", ""))
        if j:
            out.append({"judul": j, "kuk": kuk})
    return out


def _kode(k):
    """Normalisasi kode unit: tanpa spasi/titik; huruf mirip angka disamakan (1.56MlN03 = I.56MIN03)."""
    k = re.sub(r"[\s.]+", "", k or "").upper()
    return k.translate(str.maketrans({"1": "I", "L": "I", "0": "O"}))


def _cocokkan(units, kode, judul):
    obj = units.get(_kode(kode))
    if obj:
        return obj
    import difflib
    jl = (judul or "").lower()
    best = max(units.values(), key=lambda u: difflib.SequenceMatcher(None, u.judul.lower(), jl).ratio(), default=None)
    if best and difflib.SequenceMatcher(None, best.judul.lower(), jl).ratio() >= 0.9:
        return best
    return None


@transaction.atomic
def terapkan(skema, apl01=None, apl02=None, sumber="", perlu_diperiksa=False):
    """Terapkan hasil parse ke skema. Unit resmi (SK BNSP) TIDAK diganti; elemen ditautkan lewat kode unit."""
    from .models import Elemen, Persyaratan
    laporan = {"cocok": [], "tidak_ada_di_portal": [], "tanpa_elemen": [], "elemen": 0, "kuk": 0,
               "dasar": 0, "administratif": 0, "peringatan": []}
    units = {_kode(u.kode): u for u in skema.unit.all()}
    for sumber_data in (apl01, apl02):
        if sumber_data and sumber_data.get("judul") and sumber_data["judul"].lower().strip() != skema.nama.lower():
            laporan["peringatan"].append(f"Judul di MUK '{sumber_data['judul']}' berbeda dengan nama skema portal.")
    if apl01:
        if apl01.get("nomor"):
            skema.nomor = apl01["nomor"][:80]
        for u in apl01.get("units", []):
            obj = _cocokkan(units, u["kode"], u["judul"])
            if obj and u.get("standar"):
                obj.standar = u["standar"][:150]
                obj.save(update_fields=["standar"])
        for jenis in ("dasar", "administratif"):
            items = apl01.get(jenis) or []
            if items:
                skema.persyaratan.filter(jenis=jenis).delete()
                for i, teks in enumerate(items, 1):
                    Persyaratan.objects.create(skema=skema, jenis=jenis, urutan=i, teks=teks[:500])
                laporan[jenis] = len(items)
    if apl02:
        if apl02.get("nomor") and not skema.nomor:
            skema.nomor = apl02["nomor"][:80]
        for u in apl02["units"]:
            obj = _cocokkan(units, u["kode"], u["judul"])
            if not obj:
                laporan["tidak_ada_di_portal"].append(f"{u['kode']} {u['judul']}")
                continue
            laporan["cocok"].append(obj.kode)
            obj.elemen.all().delete()
            for i, el in enumerate(rapikan_elemen(u["elemen"]), 1):
                Elemen.objects.create(unit=obj, urutan=i, judul=el["judul"][:400], kuk="\n".join(el["kuk"]))
                laporan["elemen"] += 1
                laporan["kuk"] += len(el["kuk"])
        laporan["tanpa_elemen"] = [u.kode for u in skema.unit.all() if not u.elemen.exists()]
    if apl01 or apl02:
        skema.muk_sumber = sumber[:250]
        skema.muk_perlu_diperiksa = perlu_diperiksa
        skema.muk_diperbarui = timezone.now()
        skema.save()
    return laporan
