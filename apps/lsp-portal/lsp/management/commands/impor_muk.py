"""Impor MUK: `impor_muk "<skema>" --apl01 a.docx --apl02 b.docx [--perlu-diperiksa]`
atau `impor_muk --json lsp/muk_data/x.json`  atau `impor_muk --semua-json [--timpa]` (dipanggil siapkan_lsp)."""
import json
from pathlib import Path

from django.core.management.base import BaseCommand, CommandError

from lsp import muk
from lsp.models import Skema

DATA = Path(__file__).resolve().parents[2] / "muk_data"


def impor_json(path, timpa=False, out=None):
    d = json.loads(Path(path).read_text())
    sk = Skema.objects.filter(nama=d["skema"]).first()
    if not sk:
        raise CommandError(f"Skema '{d['skema']}' tidak ada.")
    if not timpa and sk.muk_diperbarui:          # jangan timpa impor admin / data yang sudah dimuat
        return None
    lap = muk.terapkan(sk, d.get("apl01"), d.get("apl02"), sumber=d.get("sumber", Path(path).name),
                       perlu_diperiksa=d.get("perlu_diperiksa", False))
    if out:
        out.write(f"MUK {sk}: {lap['elemen']} elemen, {lap['kuk']} KUK, {lap['dasar']}+{lap['administratif']} persyaratan"
                  + (f"; unit MUK tak dikenal: {lap['tidak_ada_di_portal']}" if lap["tidak_ada_di_portal"] else "")
                  + (f"; tanpa elemen: {lap['tanpa_elemen']}" if lap["tanpa_elemen"] else ""))
    return lap


class Command(BaseCommand):
    def add_arguments(self, p):
        p.add_argument("skema", nargs="?")
        p.add_argument("--apl01")
        p.add_argument("--apl02")
        p.add_argument("--perlu-diperiksa", action="store_true")
        p.add_argument("--json")
        p.add_argument("--semua-json", action="store_true")
        p.add_argument("--timpa", action="store_true")
        p.add_argument("--ke-json", help="simpan hasil parse .docx ke berkas JSON (tanpa menerapkan)")

    def handle(self, *a, **o):
        if o["semua_json"]:
            for f in sorted(DATA.glob("*.json")):
                impor_json(f, o["timpa"], self.stdout)
            return
        if o["json"]:
            impor_json(o["json"], True, self.stdout)
            return
        d1 = muk.parse_apl01(Path(o["apl01"]).read_bytes()) if o["apl01"] else None
        d2 = muk.parse_apl02(Path(o["apl02"]).read_bytes()) if o["apl02"] else None
        if o["ke_json"]:
            Path(o["ke_json"]).write_text(json.dumps({"skema": o["skema"], "sumber": "", "perlu_diperiksa": o["perlu_diperiksa"],
                                                      "apl01": d1, "apl02": d2}, ensure_ascii=False, indent=1))
            return
        sk = Skema.objects.get(nama=o["skema"])
        self.stdout.write(str(muk.terapkan(sk, d1, d2, sumber="CLI", perlu_diperiksa=o["perlu_diperiksa"])))
