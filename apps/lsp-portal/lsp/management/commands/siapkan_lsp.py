"""Isi data awal: grup peran, 48 skema unik aktif (52 nomor skema KEP. 4078/BNSP/XI/2026), TUK default, situs & login Google."""
from django.contrib.auth.models import Group
from django.contrib.sites.models import Site
from django.core.management.base import BaseCommand

from lsp.models import PERAN, TUK, Skema, Unit

RENAME_SKEMA = {
    "Teknisi Perawatan AC Residential Level II": "Teknisi Perawatan AC Residential",
    "Penyiapan Produk Roti": "Menyiapkan Produk Roti",
    "Open Water SCUBA Diver": "Pelaksanaan Penyelaman Scuba di Perairan Terbuka",
    "Pengelola Administrasi Perkantoran": "Pengelolaan Administrasi Perkantoran",
}

RENAME_UNIT = {
    ("Digital Marketing", "G.46RIT00.073.01"): "G.46RIT00.073.1",
    ("Digital Marketing", "G.46RIT00.025.01"): "G.46RIT00.025.1",
}


class Command(BaseCommand):
    def add_arguments(self, parser):
        parser.add_argument("--domain", default="portal.lsp.bpvpbelitung.my.id")

    def handle(self, *args, **opt):
        for kode, _l in PERAN:
            Group.objects.get_or_create(name=kode)
        for lama, baru in RENAME_SKEMA.items():
            if Skema.objects.filter(nama=lama).exists() and not Skema.objects.filter(nama=baru).exists():
                Skema.objects.filter(nama=lama).update(nama=baru)
        for (sk_nama, kode_lama), kode_baru in RENAME_UNIT.items():
            sk_obj = Skema.objects.filter(nama=sk_nama).first()
            if sk_obj and Unit.objects.filter(skema=sk_obj, kode=kode_lama).exists() and not Unit.objects.filter(skema=sk_obj, kode=kode_baru).exists():
                Unit.objects.filter(skema=sk_obj, kode=kode_lama).update(kode=kode_baru)
        ns = {}
        exec(open(__file__.replace("management/commands/siapkan_lsp.py", "data_skema.py")).read(), ns)
        aktif_names = set()
        for i, (nama, jenis, units) in enumerate(ns["S"], start=1):
            aktif_names.add(nama)
            sk, _ = Skema.objects.update_or_create(
                nama=nama,
                defaults={"jenis": jenis, "urutan": i, "dasar": "KEP. 4078/BNSP/XI/2026", "aktif": True},
            )
            for k, (kode, judul) in enumerate(units, start=1):
                Unit.objects.update_or_create(skema=sk, kode=kode, defaults={"judul": judul[:1].upper() + judul[1:], "urutan": k})
        Skema.objects.exclude(nama__in=aktif_names).update(aktif=False)
        TUK.objects.get_or_create(nama="TUK Sewaktu BPVP Belitung",
                                  defaults={"alamat": "Desa Keciput, Kec. Sijuk, Kab. Belitung"})
        Site.objects.update_or_create(pk=1, defaults={"domain": opt["domain"], "name": "Portal LSP P2 BPVP Belitung"})
        import json
        from .impor_muk import DATA, impor_json
        for f in sorted(DATA.glob("*.json")):          # data MUK bawaan; lewati skema non-aktif (mis. Commercial Cookery)
            if json.loads(f.read_text(encoding="utf-8")).get("skema") not in aktif_names:
                continue
            impor_json(f, False, self.stdout)
        self.stdout.write(f"OK: {Skema.objects.filter(aktif=True).count()} skema aktif ({Skema.objects.count()} total), {Unit.objects.count()} unit")
