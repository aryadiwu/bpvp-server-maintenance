"""Ringkasan kegiatan portal dalam JSON untuk Rocky (dibaca lewat SSH; tanpa NIK/alamat/telepon/berkas).

Dipakai: laporan /lsp di Telegram dan pemberitahuan berkala (pendaftar baru, menunggu keputusan, banding/keluhan).
"""
import json
from datetime import timedelta

from django.contrib.auth import get_user_model
from django.core.management.base import BaseCommand
from django.db.models import Q
from django.utils import timezone

from lsp.models import Aduan, Jadwal, Pendaftaran


def _p(p):
    return {"id": p.pk, "nama": p.asesi.nama_lengkap, "skema": p.jadwal.skema.nama,
            "jadwal": p.jadwal.mulai.isoformat(), "jadwal_id": p.jadwal_id,
            "diajukan": timezone.localtime(p.diajukan).isoformat(timespec="minutes") if p.diajukan else ""}


class Command(BaseCommand):
    help = "Cetak ringkasan portal (JSON) untuk Rocky."

    def handle(self, *args, **opts):
        now = timezone.now()
        hari_ini = timezone.localdate()
        P = Pendaftaran.objects.select_related("asesi", "jadwal__skema")
        out = {
            "waktu": timezone.localtime(now).isoformat(timespec="minutes"),
            "menunggu_verifikasi": [_p(p) for p in P.filter(status="diajukan").order_by("diajukan")],
            "perbaikan": P.filter(status="perbaikan").count(),
            "menunggu_rekomendasi_asesor": [_p(p) for p in P.filter(status="diterima", rekomendasi_apl02="")],
            "menunggu_keputusan": [_p(p) for p in P.filter(status="asesmen").exclude(rekomendasi_akhir="")
                                   .filter(keputusan__isnull=True)],
            "aduan_terbuka": [{"id": a.pk, "jenis": a.get_jenis_display(), "status": a.get_status_display(),
                               "dibuat": timezone.localtime(a.dibuat).isoformat(timespec="minutes")}
                              for a in Aduan.objects.exclude(status="selesai")],
            "jadwal": [{"id": j.pk, "skema": j.skema.nama, "mulai": j.mulai.isoformat(), "kuota": j.kuota,
                        "terisi": j.terisi, "status": j.get_status_display(), "publik": j.publik,
                        "draf": j.pendaftaran.filter(status="draft").count(),
                        "asesor": j.asesor.count()}
                       for j in Jadwal.objects.filter(selesai__gte=hari_ini - timedelta(days=7))
                       .exclude(status="selesai").select_related("skema").order_by("mulai")],
            "akun_baru_7_hari": get_user_model().objects.filter(date_joined__gte=now - timedelta(days=7), groups__name="asesi").count(),
            "kompeten_tahun_ini": P.filter(status="kompeten", jadwal__mulai__year=hari_ini.year).count(),
            "keputusan_tahun_ini": P.filter(Q(status="kompeten") | Q(status="belum_kompeten"),
                                            jadwal__mulai__year=hari_ini.year).count(),
        }
        self.stdout.write(json.dumps(out, ensure_ascii=False))
