from lsp.models import AsesmenUnit
import io
import re
import shutil
import tempfile
from datetime import date, timedelta

from django.contrib.auth.models import Group, User
from django.core.files.uploadedfile import SimpleUploadedFile
from django.core.management import call_command
from django.test import TestCase, override_settings
from PIL import Image

from .models import APL02, Aduan, Dokumen, Elemen, Keputusan, Jadwal, LogAkses, Pendaftaran, Persyaratan, ProfilAsesi, ProfilAsesor, Skema, TUK, TokenPendaftaran, Unit

TMP = tempfile.mkdtemp()


def jpg():
    b = io.BytesIO()
    Image.new("RGB", (60, 80), "red").save(b, "JPEG")
    return SimpleUploadedFile("foto.jpg", b.getvalue(), content_type="image/jpeg")


def pdf(name="ktp.pdf"):
    return SimpleUploadedFile(name, b"%PDF-1.4\n1 0 obj<<>>endobj\ntrailer<<>>\n%%EOF", content_type="application/pdf")


@override_settings(PRIVATE_ROOT=TMP)
class AlurPortal(TestCase):
    @classmethod
    def setUpTestData(cls):
        call_command("siapkan_lsp", "--domain", "testserver", verbosity=0)
        cls.skema = Skema.objects.get(nama="Desainer Grafis Muda")

        def akun(email, grup, **kw):
            u = User.objects.create_user(email, email, "Rahasia-12345", **kw)
            u.groups.add(Group.objects.get(name=grup))
            return u
        cls.admin = akun("admin@lsp.id", "admin", is_staff=True)
        cls.manajer = akun("manajer@lsp.id", "manajer")
        cls.pimpinan = akun("pimpinan@lsp.id", "pimpinan")
        cls.asesor_u = akun("asesor@lsp.id", "asesor", first_name="Asesor", last_name="Satu")
        cls.asesor = ProfilAsesor.objects.create(user=cls.asesor_u, no_met="MET.000.0001 2024")
        cls.asesor2 = ProfilAsesor.objects.create(user=akun("asesor2@lsp.id", "asesor"))
        cls.jadwal = Jadwal.objects.create(skema=cls.skema, mulai=date.today() + timedelta(days=14),
                                           selesai=date.today() + timedelta(days=15), kuota=16)
        cls.jadwal.asesor.add(cls.asesor)

    def setUp(self):
        shutil.rmtree(TMP, ignore_errors=True)

    def masuk(self, email):
        self.client.logout()
        self.assertTrue(self.client.login(username=email, password="Rahasia-12345"))

    def daftar_asesi(self, email):
        self.client.logout()
        r = self.client.post("/akun/signup/", {"email": email, "password1": "Kuat-Sekali-123", "password2": "Kuat-Sekali-123"})
        self.assertEqual(r.status_code, 302, r.content[:300])
        u = User.objects.get(email=email)
        self.assertTrue(u.groups.filter(name="asesi").exists())
        r = self.client.post("/asesi/profil/", {
            "nama_lengkap": "Budi Uji", "nik": "1906011201990001", "tempat_lahir": "Tanjung Pandan",
            "tanggal_lahir": "1999-01-12", "jenis_kelamin": "L", "kebangsaan": "Indonesia", "alamat": "Jl. Uji 1", "telepon": "0812 3456 7890",
            "pendidikan": "SMK", "pekerjaan": "", "setuju": "on"})
        self.assertEqual(r.status_code, 302)
        for jenis, f in (("ktp", pdf()), ("foto", jpg()), ("pelatihan", pdf("skl.pdf"))):
            self.assertEqual(self.client.post("/asesi/dokumen/", {"jenis": jenis, "berkas": f}).status_code, 302)
        return u

    def isi_apl02(self, p, nilai="1", bukti=None):
        from .forms import APL02Form
        f = APL02Form(pendaftaran=p)
        if bukti is None:
            bukti = str(p.asesi.dokumen.filter(jenis="pelatihan").first().pk)
        return {n: nilai for n in f.fields if n[:2] in ("e_", "k_")} | {n: bukti for n in f.fields if n[:3] == "eb_" or n[:2] == "b_"}

    def test_alur_lengkap_dan_hak_akses(self):
        self.daftar_asesi("budi@contoh.id")
        prof = ProfilAsesi.objects.get(user__email="budi@contoh.id")
        self.assertIsNotNone(prof.setuju_data)
        self.assertEqual(prof.dokumen.count(), 3)
        # Token pendaftaran: 16 dibuat otomatis; wajib token valid milik jadwal ini
        self.assertEqual(self.jadwal.token_pendaftaran.count(), 16)
        j_lain = Jadwal.objects.create(skema=self.skema, mulai=date.today() + timedelta(days=30),
                                       selesai=date.today() + timedelta(days=31), kuota=16, publik=False)
        self.assertEqual(j_lain.token_pendaftaran.count(), 16)
        tok_lain = j_lain.token_pendaftaran.first().kode
        tok_valid = self.jadwal.token_pendaftaran.first().kode

        # APL-01: persyaratan dari MUK + tautan dokumen; tanpa / salah token ditolak
        syarat = list(self.skema.persyaratan.all())
        self.assertEqual(len(syarat), 4)                                   # 2 dasar + 2 administratif (MUK DGM)
        dok_pel = prof.dokumen.get(jenis="pelatihan")
        apl01_base = {"tujuan": "sertifikasi", "asal_pelatihan": "PBK DGM 2026",
                      f"ada_{syarat[0].id}": "on", f"dok_{syarat[0].id}": dok_pel.pk}
        r = self.client.post(f"/asesi/daftar/{self.jadwal.pk}/", apl01_base)
        self.assertEqual(Pendaftaran.objects.filter(asesi=prof).count(), 0)
        r = self.client.post(f"/asesi/daftar/{self.jadwal.pk}/", apl01_base | {"token": "SALAH999"})
        self.assertContains(r, "tidak valid")
        r = self.client.post(f"/asesi/daftar/{self.jadwal.pk}/", apl01_base | {"token": tok_lain})
        self.assertContains(r, "tidak valid")

        # Daftar memakai token valid (case-insensitive & spasi dibersihkan)
        r = self.client.post(f"/asesi/daftar/{self.jadwal.pk}/", apl01_base | {"token": tok_valid.lower()})
        p = Pendaftaran.objects.get(asesi=prof)
        self.assertRedirects(r, f"/asesi/apl02/{p.pk}/")
        self.assertEqual(p.token_dipakai.kode, tok_valid)
        self.assertEqual(p.persyaratan.count(), 4)
        self.assertEqual(p.persyaratan.get(persyaratan=syarat[0]).dokumen, dok_pel)
        # APL-02 per elemen (13 elemen DGM); tanpa pernyataan tidak bisa diajukan
        r = self.client.get(f"/asesi/apl02/{p.pk}/")
        self.assertContains(r, "Kriteria Unjuk Kerja")
        # K tanpa bukti ditolak; pilihan "baru" tanpa unggahan ditolak
        r = self.client.post(f"/asesi/apl02/{p.pk}/", self.isi_apl02(p, bukti="") | {"simpan": "1"})
        self.assertContains(r, "Pilih berkas bukti untuk penilaian K")
        r = self.client.post(f"/asesi/apl02/{p.pk}/", self.isi_apl02(p, bukti="baru") | {"simpan": "1"})
        self.assertContains(r, "unggah berkasnya di sini")
        self.client.post(f"/asesi/apl02/{p.pk}/", self.isi_apl02(p, bukti="baru") | {"simpan": "1", "sertifikat": pdf("skl-baru.pdf")})
        baru = prof.dokumen.get(nama_asli="skl-baru.pdf")
        self.assertTrue(all(a.dokumen_id == baru.pk for a in p.apl02_elemen.all()))
        self.assertIn("skl-baru.pdf", p.apl02_elemen.first().bukti)
        data = self.isi_apl02(p)
        r = self.client.post(f"/asesi/apl02/{p.pk}/", {"simpan": "1"})                # draf kosong boleh disimpan
        self.assertEqual(r.status_code, 302)
        r = self.client.post(f"/asesi/apl02/{p.pk}/", {"ajukan": "1", "pernyataan": "on"})   # ajukan wajib lengkap
        self.assertContains(r, "Pilih K atau BK")
        self.client.post(f"/asesi/apl02/{p.pk}/", data | {"ajukan": "1"})
        p.refresh_from_db()
        self.assertEqual(p.status, "draft")
        r = self.client.post(f"/asesi/apl02/{p.pk}/", data | {"ajukan": "1", "pernyataan": "on"})
        self.assertRedirects(r, f"/asesi/konfirmasi/{p.pk}/")
        p.refresh_from_db()
        self.assertEqual(p.status, "draft")                                # belum diajukan sebelum konfirmasi HP
        r = self.client.get(f"/asesi/konfirmasi/{p.pk}/")
        self.assertContains(r, "<svg")
        url = re.search(r'href="(http://testserver/k/[^"]+)"', r.content.decode()).group(1).replace("http://testserver", "")
        self.assertEqual(self.client.get(f"/asesi/konfirmasi/{p.pk}/status/").json(), {"selesai": False})
        hp = self.client_class()                                           # HP: tanpa login
        self.assertContains(hp.get(url), "Periksa ulang pendaftaran")
        self.assertContains(hp.post(url, {}), "Centang pernyataan")
        self.assertContains(hp.get("/k/token-palsu/"), "tidak valid")
        self.assertContains(hp.post(url, {"cek": "on"}, HTTP_USER_AGENT="HP Uji"), "Terkonfirmasi")
        p.refresh_from_db()
        self.assertEqual((p.status, p.ttd_perangkat), ("diajukan", "HP Uji"))
        self.assertIsNotNone(p.ttd_asesi)
        self.assertEqual(self.client.get(f"/asesi/konfirmasi/{p.pk}/status/").json(), {"selesai": True})
        self.assertNotContains(hp.post(url, {"cek": "on"}), "Periksa ulang")   # sekali pakai
        units = list(self.skema.unit.all())
        self.assertEqual(p.apl02_elemen.count(), 13)
        self.assertEqual(APL02.objects.filter(pendaftaran=p).count(), len(units))
        # asesi lain tidak bisa memakai token yang sudah terpakai ataupun melihat berkas/pendaftaran Budi
        self.daftar_asesi("sari@contoh.id")
        r_reuse = self.client.post(f"/asesi/daftar/{self.jadwal.pk}/", {"tujuan": "sertifikasi", "token": tok_valid})
        self.assertContains(r_reuse, "sudah digunakan")
        self.assertFalse(Pendaftaran.objects.filter(asesi__user__email="sari@contoh.id").exists())
        dok = Dokumen.objects.filter(asesi=prof).first()
        self.assertEqual(self.client.get(f"/berkas/{dok.pk}/").status_code, 403)
        self.assertEqual(self.client.get(f"/pendaftaran/{p.pk}/").status_code, 403)
        self.assertEqual(self.client.get(f"/cetak/apl01/{p.pk}/").status_code, 403)
        self.assertEqual(self.client.get("/kelola-muk/").status_code, 403)
        self.assertEqual(self.client.get("/staf/").status_code, 403)
        # asesor yang TIDAK ditugaskan ditolak
        self.masuk("asesor2@lsp.id")
        self.assertEqual(self.client.get(f"/pendaftaran/{p.pk}/").status_code, 403)
        self.assertEqual(self.client.get(f"/berkas/{dok.pk}/").status_code, 403)
        # admin verifikasi + tunjuk asesor
        # Laman 1: Admin verifikasi FR.APL.01 + ketik nama Admin sendiri + tunjuk asesor -> lanjut ke APL.02
        self.masuk("admin@lsp.id")
        r = self.client.get(f"/pendaftaran/{p.pk}/")
        self.assertContains(r, "1906011201990001")                       # admin melihat NIK lengkap
        self.assertContains(r, str(self.asesor))                         # asesor jadwal tampil
        self.assertContains(r, str(self.asesor2))                        # asesor aktif lain tetap tampil sebagai pilihan
        self.assertContains(r, "1. FR.APL.01")
        self.assertContains(r, "2. FR.APL.02")
        self.assertContains(r, "3. FR.AK.01")
        self.assertContains(r, 'name="rekomendasi_lsp"')
        self.assertContains(r, 'name="nama_admin_apl01"')
        ps = p.persyaratan.first()
        r_v1 = self.client.post(f"/pendaftaran/{p.pk}/", {
            "status": "diterima", "rekomendasi_lsp": "diterima",
            "nama_admin_apl01": "Siti Aminah, S.Kom.", "no_reg_admin_apl01": "ADM-2026-01",
            "asesor": self.asesor.pk, "catatan_admin": "Berkas lengkap",
            f"dok_{dok.pk}": "sah", f"ps_{ps.pk}": "memenuhi",
        })
        self.assertRedirects(r_v1, f"/pendaftaran/{p.pk}/apl02/")
        p.refresh_from_db()
        dok.refresh_from_db()
        ps.refresh_from_db()
        self.assertEqual((p.status, p.asesor_id, dok.status), ("diterima", self.asesor.pk, "sah"))
        self.assertEqual((ps.hasil, p.rekomendasi_lsp, p.admin_apl01.email), ("memenuhi", "diterima", "admin@lsp.id"))
        self.assertEqual((p.nama_admin_apl01, p.no_reg_admin_apl01), ("Siti Aminah, S.Kom.", "ADM-2026-01"))
        r_cek = self.client.get(f"/pendaftaran/{p.pk}/")
        self.assertContains(r_cek, "Siti Aminah, S.Kom.")
        r = self.client.get(f"/cetak/apl01/{p.pk}/")
        self.assertContains(r, "FR.APL.01. PERMOHONAN SERTIFIKASI KOMPETENSI")
        self.assertContains(r, "1906011201990001")
        self.assertContains(r, "Siti Aminah, S.Kom.")
        self.assertContains(r, "ADM-2026-01")
        self.assertContains(r, "Diverifikasi elektronik")
        self.assertEqual(self.client.get(f"/berkas/{dok.pk}/").status_code, 200)

        # Laman 2: Asesor verifikasi FR.APL.02 -> lanjut ke Laman 3 FR.AK.01
        self.masuk("asesor@lsp.id")
        r = self.client.get(f"/pendaftaran/{p.pk}/")
        self.assertNotContains(r, "1906011201990001")
        self.assertContains(r, "1906********0001")
        self.assertNotContains(r, "Simpan Verifikasi Admin")
        r2 = self.client.get(f"/pendaftaran/{p.pk}/apl02/")
        self.assertContains(r2, "Verifikasi Asesor Penguji (FR.APL.02)")
        self.assertEqual(self.client.get(f"/berkas/{dok.pk}/").status_code, 200)
        r_v2 = self.client.post(f"/pendaftaran/{p.pk}/apl02/", {
            "rekomendasi_apl02": "lanjut", "catatan_asesor": "Bukti cukup",
            "status": "ditolak", "rekomendasi_lsp": "tidak_diterima",
        })
        self.assertRedirects(r_v2, f"/pendaftaran/{p.pk}/ak01/")
        p.refresh_from_db()
        self.assertEqual(p.rekomendasi_apl02, "lanjut")
        self.assertIsNotNone(p.ttd_asesor_apl02)
        self.assertEqual(p.rekomendasi_lsp, "diterima")                   # asesor tidak bisa mengubah verifikasi admin
        r = self.client.get(f"/cetak/apl02/{p.pk}/")
        self.assertContains(r, "FR.APL.02. ASESMEN MANDIRI")
        self.assertContains(r, "Dikonfirmasi lewat pindai QR")
        self.assertGreaterEqual(r.content.decode().count("☑"), 13)       # centang K tercetak
        self.assertContains(r, "Kriteria Unjuk Kerja")
        self.assertContains(r, "MET.000.0001 2024")
        self.assertContains(r, "Sertifikat pelatihan / SKL")              # tampil nama bukti saja di cetak APL.02
        self.assertNotContains(r, "skl-baru.pdf")                         # nama file unggahan tidak tampil di cetak APL.02
        self.assertNotContains(self.client.get(f"/cetak/apl01/{p.pk}/"), "1906011201990001")   # asesor: NIK tersamar
        self.assertEqual(p.status, "diterima")                            # asesor tidak bisa mengubah status

        # Laman 3: FR.AK.01 — Asesor isi bukti + ketik TUK baru + verifikasi, lalu Asesi ikut verifikasi
        r_ak_as = self.client.post(f"/pendaftaran/{p.pk}/ak01/", {
            "ak01_bukti": ["observasi", "lisan"],
            "ak01_tanggal": str(self.jadwal.mulai),
            "ak01_waktu": "09.00 - 14.00 WIB",
            "tuk_baru": "TUK Studio Desain Tanjungpandan",
            "tuk_baru_jenis": "sewaktu",
            "tuk_baru_alamat": "Tanjungpandan",
            "ak01_asesor_setuju": "on",
        })
        self.assertRedirects(r_ak_as, f"/pendaftaran/{p.pk}/ak01/")
        p.refresh_from_db()
        self.assertTrue(p.ak01_asesor_setuju)
        self.assertIsNotNone(p.ak01_tgl_asesor)
        self.assertEqual(p.ak01_bukti, ["observasi", "lisan"])
        self.assertTrue(TUK.objects.filter(nama="TUK Studio Desain Tanjungpandan").exists())
        self.assertEqual(p.ak01_tuk.nama, "TUK Studio Desain Tanjungpandan")

        # Asesi menyetujui FR.AK.01 (2 pernyataan wajib) + cetak FR.AK.01
        self.client.logout()
        self.client.force_login(User.objects.get(email="budi@contoh.id"))
        r_ak_asi = self.client.post(f"/pendaftaran/{p.pk}/ak01/", {
            "ak01_bukti": ["observasi", "lisan"],
            "ak01_tanggal": str(self.jadwal.mulai),
            "ak01_waktu": "09.00 - 14.00 WIB",
            "ak01_tuk": p.ak01_tuk_id,
            "ak01_asesi_banding": "on",
            "ak01_asesi_setuju": "on",
        })
        self.assertRedirects(r_ak_asi, f"/pendaftaran/{p.pk}/ak01/")
        p.refresh_from_db()
        self.assertTrue(p.ak01_asesi_banding and p.ak01_asesi_setuju)
        self.assertIsNotNone(p.ak01_tgl_asesi)
        r_cetak_ak = self.client.get(f"/cetak/ak01/{p.pk}/")
        self.assertContains(r_cetak_ak, "FR.AK.01. PERSETUJUAN ASESMEN DAN KERAHASIAAN")
        self.assertContains(r_cetak_ak, "TUK Studio Desain Tanjungpandan")
        self.assertContains(r_cetak_ak, "Disetujui elektronik oleh")

        # Non-owner (sari) tetap ditolak pada FR.AK.01
        self.client.logout()
        self.client.force_login(User.objects.get(email="sari@contoh.id"))
        self.assertEqual(self.client.get(f"/pendaftaran/{p.pk}/ak01/").status_code, 403)
        self.assertEqual(self.client.get(f"/cetak/ak01/{p.pk}/").status_code, 403)

        # Akun Admin LSP juga bisa dipakai verifikasi sebagai Asesor (Laman 2 APL.02 & Laman 3 AK.01)
        self.masuk("admin@lsp.id")
        self.assertContains(self.client.get(f"/pendaftaran/{p.pk}/apl02/"), "Simpan Verifikasi Asesor")
        self.assertRedirects(
            self.client.post(f"/pendaftaran/{p.pk}/apl02/", {"rekomendasi_apl02": "lanjut", "catatan_asesor": "Dicek Admin sbg Asesor"}),
            f"/pendaftaran/{p.pk}/ak01/",
        )
        self.assertContains(self.client.get(f"/pendaftaran/{p.pk}/ak01/"), "Simpan &amp; Verifikasi Asesor (FR.AK.01)")
        self.assertRedirects(
            self.client.post(f"/pendaftaran/{p.pk}/ak01/", {
                "ak01_bukti": ["observasi"], "ak01_tanggal": str(self.jadwal.mulai),
                "ak01_waktu": "10.00 WIB", "ak01_tuk": p.ak01_tuk_id, "ak01_asesor_setuju": "on",
            }),
            f"/pendaftaran/{p.pk}/ak01/",
        )
        p.refresh_from_db()
        self.assertEqual(p.catatan_asesor, "Dicek Admin sbg Asesor")
        self.assertEqual(p.asesor_id, self.asesor.pk)                 # asesor penguji yg ditugaskan tetap terjaga
        self.assertTrue(p.ak01_asesor_setuju)

        # Kembalikan catatan_asesor untuk kelanjutan pengujian
        p.catatan_asesor = "Bukti cukup"
        p.save(update_fields=["catatan_asesor"])

        # pimpinan: hanya melihat, tidak bisa mengubah
        self.masuk("pimpinan@lsp.id")
        self.assertEqual(self.client.get("/staf/").status_code, 200)
        self.client.post(f"/pendaftaran/{p.pk}/", {"status": "ditolak"})
        p.refresh_from_db()
        self.assertEqual(p.status, "diterima")
        self.assertEqual(self.client.get(f"/berkas/{dok.pk}/").status_code, 403)
        # jejak akses data pribadi tercatat
        self.assertTrue(LogAkses.objects.filter(aksi="buka_berkas").exists())

    def test_crud_admin_semua_menu(self):
        budi = self.daftar_asesi("budi.crud@contoh.id")
        budi_prof = budi.asesi
        tuk_pakai = TUK.objects.create(nama="TUK Terpakai Uji", jenis="sewaktu", alamat="Belitung")
        self.jadwal.tuk = tuk_pakai
        self.jadwal.save(update_fields=["tuk"])

        # Non-admin (Manajer, Pimpinan, Asesor, Asesi) wajib ditolak (403) pada menu CRUD Admin
        for email_na in ("manajer@lsp.id", "pimpinan@lsp.id", "asesor@lsp.id", budi.email):
            self.client.logout()
            self.client.force_login(User.objects.get(email=email_na))
            for url in (
                "/tuk/", "/tuk/baru/",
                "/kelola-muk/skema/baru/",
                f"/kelola-muk/{self.skema.pk}/unit/baru/",
                f"/kelola-muk/{self.skema.pk}/syarat/baru/",
                "/pendaftaran/baru/",
                f"/asesi/{budi_prof.pk}/ubah/",
                "/asesor-akun/baru/",
                "/aduan/baru/",
            ):
                self.assertEqual(self.client.get(url).status_code, 403, f"{email_na} seharusnya 403 di {url}")

        # Login sebagai Admin LSP
        self.masuk("admin@lsp.id")

        # 1. TUK: Tambah, Ubah, Hapus (gagal bila dipakai jadwal, sukses bila kosong)
        self.assertRedirects(
            self.client.post("/tuk/baru/", {"nama": "TUK Baru Uji", "jenis": "tempat_kerja", "alamat": "Tanjungpandan"}),
            "/tuk/",
        )
        tuk_baru = TUK.objects.get(nama="TUK Baru Uji")
        self.assertRedirects(
            self.client.post(f"/tuk/{tuk_baru.pk}/ubah/", {"nama": "TUK Baru Revisi", "jenis": "mandiri", "alamat": "Manggar"}),
            "/tuk/",
        )
        tuk_baru.refresh_from_db()
        self.assertEqual((tuk_baru.nama, tuk_baru.jenis), ("TUK Baru Revisi", "mandiri"))
        self.assertContains(self.client.get("/tuk/"), "TUK Baru Revisi")
        self.assertRedirects(self.client.post(f"/tuk/{tuk_baru.pk}/hapus/"), "/tuk/")
        self.assertFalse(TUK.objects.filter(pk=tuk_baru.pk).exists())
        # TUK yang masih dipakai self.jadwal tidak boleh terhapus
        r_tuk_pakai = self.client.post(f"/tuk/{tuk_pakai.pk}/hapus/", follow=True)
        self.assertContains(r_tuk_pakai, "tidak dapat dihapus")
        self.assertTrue(TUK.objects.filter(pk=tuk_pakai.pk).exists())

        # 2. Jadwal & Token: Hapus token belum terpakai, hapus jadwal kosong, tolak hapus jadwal berpendaftar
        m2 = date.today() + timedelta(days=30)
        self.client.post("/jadwal/baru/", {
            "skema": self.skema.pk, "tuk": tuk_pakai.pk, "mulai": str(m2), "selesai": str(m2 + timedelta(days=1)),
            "kuota": "16", "status": "buka", "catatan": "Batch Hapus Uji", "publik": "on",
        })
        j_hps = Jadwal.objects.get(catatan="Batch Hapus Uji")
        tok = j_hps.token_pendaftaran.first()
        self.assertRedirects(self.client.post(f"/jadwal/{j_hps.pk}/token/{tok.pk}/hapus/"), f"/jadwal/{j_hps.pk}/")
        self.assertEqual(j_hps.token_pendaftaran.count(), 15)
        # Jadwal kosong berhasil dihapus beserta tokennya
        self.assertRedirects(self.client.post(f"/jadwal/{j_hps.pk}/hapus/"), "/jadwal/")
        self.assertFalse(Jadwal.objects.filter(pk=j_hps.pk).exists())

        # 3. Skema / Unit / Elemen / Persyaratan (Kelola MUK)
        self.assertRedirects(
            self.client.post("/kelola-muk/skema/baru/", {
                "nama": "Skema Otomotif Uji", "jenis": "Okupasi", "nomor": "SKM-99/TEST/2026",
                "dasar": "SKKNI 2026", "urutan": "99", "aktif": "on",
            }),
            "/kelola-muk/",
        )
        sk_uji = Skema.objects.get(nama="Skema Otomotif Uji")
        self.assertRedirects(
            self.client.post(f"/kelola-muk/skema/{sk_uji.pk}/ubah/", {
                "nama": "Skema Otomotif Revisi", "jenis": "Klaster", "nomor": "SKM-99/REV/2026",
                "dasar": "SKKNI Rev", "urutan": "98", "aktif": "on",
            }),
            "/kelola-muk/",
        )
        sk_uji.refresh_from_db()
        self.assertEqual((sk_uji.nama, sk_uji.jenis), ("Skema Otomotif Revisi", "Klaster"))

        # Unit -> Tambah, Ubah, lalu tambah & ubah Elemen, lalu hapus Elemen, tambah & ubah & hapus Syarat, hapus Unit & Skema
        self.assertRedirects(
            self.client.post(f"/kelola-muk/{sk_uji.pk}/unit/baru/", {
                "urutan": "1", "kode": "OTO.001.01", "judul": "Servis Berkala", "standar": "SKKNI 123",
            }),
            f"/kelola-muk/{sk_uji.pk}/",
        )
        u_uji = Unit.objects.get(skema=sk_uji, kode="OTO.001.01")
        self.assertRedirects(
            self.client.post(f"/kelola-muk/unit/{u_uji.pk}/ubah/", {
                "urutan": "2", "kode": "OTO.001.02", "judul": "Servis Mesin", "standar": "SKKNI 456",
            }),
            f"/kelola-muk/{sk_uji.pk}/",
        )
        u_uji.refresh_from_db()
        self.assertEqual(u_uji.kode, "OTO.001.02")

        self.assertRedirects(
            self.client.post(f"/kelola-muk/unit/{u_uji.pk}/elemen/baru/", {
                "urutan": "1", "judul": "Menyiapkan alat", "kuk": "1.1 Alat dicek\n1.2 APD dipakai",
            }),
            f"/kelola-muk/{sk_uji.pk}/",
        )
        el_uji = Elemen.objects.get(unit=u_uji)
        self.assertRedirects(
            self.client.post(f"/kelola-muk/elemen/{el_uji.pk}/ubah/", {
                "urutan": "1", "judul": "Menyiapkan alat kerja", "kuk": "1.1 Alat disiapkan",
            }),
            f"/kelola-muk/{sk_uji.pk}/",
        )
        el_uji.refresh_from_db()
        self.assertEqual(el_uji.judul, "Menyiapkan alat kerja")
        self.assertRedirects(self.client.post(f"/kelola-muk/elemen/{el_uji.pk}/hapus/"), f"/kelola-muk/{sk_uji.pk}/")
        self.assertFalse(Elemen.objects.filter(pk=el_uji.pk).exists())

        self.assertRedirects(
            self.client.post(f"/kelola-muk/{sk_uji.pk}/syarat/baru/", {
                "jenis": "dasar", "urutan": "1", "teks": "Fotokopi Ijazah SMK",
            }),
            f"/kelola-muk/{sk_uji.pk}/",
        )
        sy_uji = Persyaratan.objects.get(skema=sk_uji)
        self.assertRedirects(
            self.client.post(f"/kelola-muk/syarat/{sy_uji.pk}/ubah/", {
                "jenis": "administratif", "urutan": "2", "teks": "Pasfoto 3x4 latar merah",
            }),
            f"/kelola-muk/{sk_uji.pk}/",
        )
        sy_uji.refresh_from_db()
        self.assertEqual((sy_uji.jenis, sy_uji.teks), ("administratif", "Pasfoto 3x4 latar merah"))
        self.assertRedirects(self.client.post(f"/kelola-muk/syarat/{sy_uji.pk}/hapus/"), f"/kelola-muk/{sk_uji.pk}/")
        self.assertFalse(Persyaratan.objects.filter(pk=sy_uji.pk).exists())

        self.assertRedirects(self.client.post(f"/kelola-muk/unit/{u_uji.pk}/hapus/"), f"/kelola-muk/{sk_uji.pk}/")
        self.assertFalse(Unit.objects.filter(pk=u_uji.pk).exists())
        self.assertRedirects(self.client.post(f"/kelola-muk/skema/{sk_uji.pk}/hapus/"), "/kelola-muk/")
        self.assertFalse(Skema.objects.filter(pk=sk_uji.pk).exists())

        # 4. Pendaftaran & Ubah Data Asesi oleh Admin + proteksi hapus jadwal yang berpendaftar
        r_pd_ok = self.client.post("/pendaftaran/baru/", {
            "asesi": budi_prof.pk, "jadwal": self.jadwal.pk,
            "tujuan": "sertifikasi", "asal_pelatihan": "BPVP", "status": "diajukan",
            "catatan_admin": "Input Admin",
        })
        p_cek = Pendaftaran.objects.get(asesi=budi_prof, jadwal=self.jadwal)
        self.assertRedirects(r_pd_ok, f"/pendaftaran/{p_cek.pk}/")
        # Jadwal yang sudah punya pendaftar ditolak hapus
        r_j_tolak = self.client.post(f"/jadwal/{self.jadwal.pk}/hapus/", follow=True)
        self.assertContains(r_j_tolak, "tidak dapat dihapus")
        self.assertTrue(Jadwal.objects.filter(pk=self.jadwal.pk).exists())
        # Pendaftaran duplikat ditolak
        r_pd_dup = self.client.post("/pendaftaran/baru/", {
            "asesi": budi_prof.pk, "jadwal": self.jadwal.pk,
            "tujuan": "sertifikasi", "asal_pelatihan": "BPVP", "status": "diajukan",
            "catatan_admin": "Duplikat",
        })
        self.assertContains(r_pd_dup, "sudah terdaftar")
        # Ubah p_cek dan ubah profil asesi
        self.assertRedirects(
            self.client.post(f"/pendaftaran/{p_cek.pk}/ubah/", {
                "asesi": budi_prof.pk, "jadwal": self.jadwal.pk,
                "tujuan": "pkt", "asal_pelatihan": "Mandiri", "status": "diterima",
                "asesor": self.asesor.pk, "catatan_admin": "Diubah Admin",
            }),
            f"/pendaftaran/{p_cek.pk}/",
        )
        p_cek.refresh_from_db()
        self.assertEqual((p_cek.tujuan, p_cek.status, p_cek.asesor), ("pkt", "diterima", self.asesor))
        self.assertRedirects(
            self.client.post(f"/asesi/{budi_prof.pk}/ubah/?p={p_cek.pk}", {
                "nama_lengkap": "Budi Santoso", "nik": budi_prof.nik,
                "tempat_lahir": "Tanjungpandan", "tanggal_lahir": "1999-05-05",
                "jenis_kelamin": "L", "kebangsaan": "Indonesia", "alamat": "Jl. Sudirman Revisi",
                "telepon": "081234567899", "pendidikan": "SMK", "setuju": "on",
            }),
            f"/pendaftaran/{p_cek.pk}/",
        )
        budi_prof.refresh_from_db()
        self.assertEqual(budi_prof.alamat, "Jl. Sudirman Revisi")
        # Hapus pendaftaran -> kembali ke staf_beranda & token (jika ada) dibebaskan
        tok_link = TokenPendaftaran.objects.create(jadwal=self.jadwal, kode="TES99999", pendaftaran=p_cek)
        self.assertRedirects(self.client.post(f"/pendaftaran/{p_cek.pk}/hapus/"), "/staf/")
        self.assertFalse(Pendaftaran.objects.filter(pk=p_cek.pk).exists())
        tok_link.refresh_from_db()
        self.assertIsNone(tok_link.pendaftaran)

        # 5. Asesor: Tambah, Ubah, Hapus
        self.assertRedirects(
            self.client.post("/asesor-akun/baru/", {
                "nama_lengkap": "Drs. Anton Wijaya", "email": "anton.asesor@gmail.com",
                "no_met": "MET.000.9999 2026", "berlaku_sampai": "2028-12-31", "skema": [self.skema.pk],
            }),
            "/asesor-akun/",
        )
        as_baru = ProfilAsesor.objects.get(no_met="MET.000.9999 2026")
        self.assertEqual(as_baru.user.email, "anton.asesor@gmail.com")
        self.assertRedirects(
            self.client.post(f"/asesor-akun/{as_baru.pk}/ubah/", {
                "nama_lengkap": "Anton Wijaya Revisi", "email": "anton.rev@gmail.com",
                "no_met": "MET.000.8888 2026", "berlaku_sampai": "2029-01-01", "skema": [],
            }),
            "/asesor-akun/",
        )
        as_baru.refresh_from_db()
        self.assertEqual((as_baru.no_met, as_baru.user.email), ("MET.000.8888 2026", "anton.rev@gmail.com"))
        u_as = as_baru.user
        self.assertRedirects(self.client.post(f"/asesor-akun/{as_baru.pk}/hapus/"), "/asesor-akun/")
        self.assertFalse(ProfilAsesor.objects.filter(pk=as_baru.pk).exists())
        u_as.refresh_from_db()
        self.assertFalse(u_as.is_active)

        # 6. Banding / Keluhan (Aduan): Tambah & Hapus
        self.assertRedirects(
            self.client.post("/aduan/baru/", {
                "pengaju": budi.pk, "jenis": "keluhan",
                "isi": "Kendala unggah dokumen pada sesi uji", "status": "diterima",
            }),
            "/aduan/",
        )
        ad_uji = Aduan.objects.get(isi="Kendala unggah dokumen pada sesi uji")
        self.assertRedirects(self.client.post(f"/aduan/{ad_uji.pk}/hapus/"), "/aduan/")
        self.assertFalse(Aduan.objects.filter(pk=ad_uji.pk).exists())

        # 7. Beranda Staf: Pencarian (nama/NIK/skema), Filter Jadwal, & Indikator 3 Tahap
        p_cari = Pendaftaran.objects.create(asesi=budi_prof, jadwal=self.jadwal, status="diajukan")
        r_st = self.client.get(f"/staf/?status=diajukan&jadwal={self.jadwal.pk}&q=Santoso")
        self.assertContains(r_st, "Budi Santoso")
        self.assertContains(r_st, f"/pendaftaran/{p_cari.pk}/apl01/")
        self.assertContains(r_st, f"/pendaftaran/{p_cari.pk}/apl02/")
        self.assertContains(r_st, f"/pendaftaran/{p_cari.pk}/ak01/")
        self.assertNotContains(self.client.get("/staf/?status=diajukan&q=TidakAdaXYZ"), "Budi Santoso")

        # 8. Master Data Asesi (/asesi-kelola/) & Akun Staf (/staf-akun/) + kontrol akses non-admin
        for email_na in ("manajer@lsp.id", "pimpinan@lsp.id", "asesor@lsp.id", budi.email):
            self.client.logout()
            self.client.force_login(User.objects.get(email=email_na))
            for u_adm in ("/asesi-kelola/", "/asesi-kelola/baru/", "/staf-akun/", "/staf-akun/baru/"):
                self.assertEqual(self.client.get(u_adm).status_code, 403, f"{email_na} wajib 403 di {u_adm}")

        self.masuk("admin@lsp.id")
        # Buat Asesi baru dari UI Admin -> Cari -> Ubah -> Hapus (jika kosong)
        self.assertRedirects(
            self.client.post("/asesi-kelola/baru/", {
                "username": "asesi.baru", "email": "asesibaru@contoh.id", "password": "Password-123",
                "nama_lengkap": "Rina Marlina", "nik": "1906021501990007", "tempat_lahir": "Manggar",
                "tanggal_lahir": "1999-01-15", "jenis_kelamin": "P", "kebangsaan": "Indonesia",
                "alamat": "Jl. Merdeka", "telepon": "081299887766", "pendidikan": "SMA",
            }),
            "/asesi-kelola/",
        )
        rina = ProfilAsesi.objects.get(nik="1906021501990007")
        self.assertContains(self.client.get("/asesi-kelola/?q=1906021501990007"), "Rina Marlina")
        self.assertRedirects(
            self.client.post(f"/asesi/{rina.pk}/ubah/", {
                "nama_lengkap": "Rina Marlina Revisi", "nik": rina.nik, "tempat_lahir": "Manggar",
                "tanggal_lahir": "1999-01-15", "jenis_kelamin": "P", "kebangsaan": "Indonesia",
                "alamat": "Jl. Baru", "telepon": "081299887766", "pendidikan": "D3",
            }),
            "/asesi-kelola/",
        )
        # budi_prof masih punya p_cari -> tolak hapus
        r_del_budi = self.client.post(f"/asesi-kelola/{budi_prof.pk}/hapus/", follow=True)
        self.assertContains(r_del_budi, "masih memiliki data pendaftaran")
        # rina kosong -> berhasil dihapus
        self.assertRedirects(self.client.post(f"/asesi-kelola/{rina.pk}/hapus/"), "/asesi-kelola/")
        self.assertFalse(ProfilAsesi.objects.filter(pk=rina.pk).exists())
        p_cari.delete()

        # Kelola Akun Staf (/staf-akun/): Tambah -> Ubah -> Hapus + proteksi hapus diri sendiri
        self.assertRedirects(
            self.client.post("/staf-akun/baru/", {
                "username": "manajer02", "email": "manajer02@lsp.bpvpbelitung.my.id",
                "nama_lengkap": "Dina Manajer", "peran": "manajer", "no_reg": "REG.MJR.02",
                "password": "Lsp-Staf-2026", "aktif": "on",
            }),
            "/staf-akun/",
        )
        m2_u = User.objects.get(username="manajer02")
        self.assertEqual((m2_u.petugas.no_reg, set(m2_u.groups.values_list("name", flat=True))), ("REG.MJR.02", {"manajer"}))
        self.assertContains(self.client.get("/staf-akun/"), "manajer02")
        self.assertRedirects(
            self.client.post(f"/staf-akun/{m2_u.pk}/ubah/", {
                "username": "manajer02", "email": "manajer02@lsp.bpvpbelitung.my.id",
                "nama_lengkap": "Dina Pimpinan", "peran": "pimpinan", "no_reg": "", "aktif": "on",
            }),
            "/staf-akun/",
        )
        m2_u.refresh_from_db()
        self.assertEqual(set(m2_u.groups.values_list("name", flat=True)), {"pimpinan"})
        # Tidak bisa menghapus akun sendiri yang sedang login
        r_self = self.client.post(f"/staf-akun/{self.admin.pk}/hapus/", follow=True)
        self.assertContains(r_self, "akun Anda sendiri")
        self.assertRedirects(self.client.post(f"/staf-akun/{m2_u.pk}/hapus/"), "/staf-akun/")
        self.assertFalse(User.objects.filter(pk=m2_u.pk).exists())

    def test_tolak_berkas_palsu_dan_nik(self):
        self.daftar_asesi("dedi@contoh.id")
        palsu = SimpleUploadedFile("ktp.pdf", b"bukan pdf", content_type="application/pdf")
        r = self.client.post("/asesi/dokumen/", {"jenis": "ktp", "berkas": palsu})
        self.assertContains(r, "Hanya berkas JPG, PNG, atau PDF")
        r = self.client.post("/asesi/profil/", {"nama_lengkap": "X", "nik": "123", "tempat_lahir": "a",
                                                "tanggal_lahir": "2000-01-01", "jenis_kelamin": "L", "alamat": "a",
                                                "telepon": "08123456789", "pendidikan": "SMA", "setuju": "on"})
        self.assertContains(r, "NIK harus 16 digit")

    def test_halaman_login_google(self):
        r = self.client.get("/akun/login/")
        self.assertContains(r, "Masuk dengan Google")
        self.assertContains(r, 'type="text" name="login"')
        self.assertEqual(self.client.get("/asesi/").status_code, 302)        # wajib login
        u = User.objects.create_user("ketuauji", "ketuauji@lsp.bpvpbelitung.my.id", "Lsp-Uji-2026",
                                     is_staff=True, is_superuser=True)
        u.groups.add(Group.objects.get(name="admin"))
        r_log = self.client.post("/akun/login/", {"login": "ketuauji", "password": "Lsp-Uji-2026"}, follow=True)
        self.assertRedirects(r_log, "/staf/")
        self.assertEqual(self.client.get("/staf/").status_code, 200)
        self.assertEqual(self.client.get("/kelola/").status_code, 200)


class PopupLogin(TestCase):
    @classmethod
    def setUpTestData(cls):
        call_command("siapkan_lsp", "--domain", "testserver", verbosity=0)

    def test_popup_bingkai_daftar_masuk(self):
        r = self.client.get("/akun/popup/")
        self.assertEqual(r.status_code, 200)
        self.assertContains(r, 'type="text" name="login"')
        self.assertIn("frame-ancestors 'self' https://lsp.bpvpbelitung.my.id", r["Content-Security-Policy"])
        self.assertNotIn("X-Frame-Options", r)
        self.assertContains(r, 'target="_top"')                              # Google dibuka di jendela utama
        r = self.client.post("/akun/popup/", {"mode": "daftar", "email": "pop@contoh.id",
                                              "password1": "Kuat-Sekali-123", "password2": "Kuat-Sekali-123"})
        self.assertRedirects(r, "/akun/popup-selesai/", fetch_redirect_response=False)
        u = User.objects.get(email="pop@contoh.id")
        self.assertTrue(u.groups.filter(name="asesi").exists())
        r = self.client.get("/akun/popup-selesai/")
        self.assertContains(r, "window.top.location.href")
        self.client.logout()
        r = self.client.post("/akun/popup/", {"mode": "masuk", "login": "pop@contoh.id", "password": "salah-salah"})
        self.assertContains(r, "kata sandi salah")
        self.assertIn("frame-ancestors", r["Content-Security-Policy"])
        r = self.client.post("/akun/popup/", {"mode": "masuk", "login": "pop@contoh.id", "password": "Kuat-Sekali-123"})
        self.assertRedirects(r, "/akun/popup-selesai/", fetch_redirect_response=False)
        self.client.logout()
        u_adm = User.objects.create_user("popadm", "popadm@lsp.bpvpbelitung.my.id", "Lsp-Pop-2026", is_staff=True)
        r_u = self.client.post("/akun/popup/", {"mode": "masuk", "login": "popadm", "password": "Lsp-Pop-2026"})
        self.assertRedirects(r_u, "/akun/popup-selesai/", fetch_redirect_response=False)
        self.assertEqual(self.client.get("/akun/login/").get("X-Frame-Options"), "DENY")   # halaman biasa tetap dilindungi

    def test_jadwal_publik_dan_lanjut_daftar(self):
        sk = Skema.objects.get(nama="Desainer Grafis Muda")
        besok = date.today() + timedelta(days=7)
        j = Jadwal.objects.create(skema=sk, mulai=besok, selesai=besok, kuota=10)
        Jadwal.objects.create(skema=sk, mulai=besok, selesai=besok, publik=False)              # uji coba: tersembunyi
        Jadwal.objects.create(skema=sk, mulai=besok, selesai=besok, status="tutup")
        Jadwal.objects.create(skema=sk, mulai=date.today() - timedelta(days=9), selesai=date.today() - timedelta(days=8))
        d = self.client.get("/api/jadwal.json").json()
        self.assertEqual([x["id"] for x in d["jadwal"]], [j.pk])
        self.assertEqual((d["jadwal"][0]["sisa"], d["jadwal"][0]["skema"]), (10, "Desainer Grafis Muda"))
        self.assertTrue(d["jadwal"][0]["url_daftar"].endswith(f"/asesi/daftar/{j.pk}/"))
        # pop-up dengan tujuan: setelah daftar → ke halaman daftar jadwal; tujuan luar ditolak
        self.client.get("/akun/popup/?mode=daftar&next=https://jahat.example/x")
        self.client.post("/akun/popup/", {"mode": "daftar", "email": "j@contoh.id",
                                          "password1": "Kuat-Sekali-123", "password2": "Kuat-Sekali-123"})
        self.assertContains(self.client.get("/akun/popup-selesai/"), 'var tujuan = "/"')
        self.client.get(f"/akun/popup/?next=/asesi/daftar/{j.pk}/")                     # sudah masuk → langsung selesai
        r = self.client.get(f"/akun/popup/?next=/asesi/daftar/{j.pk}/")
        self.assertContains(r, f"/asesi/daftar/{j.pk}/")
        self.assertContains(r, "window.top.location.href")
        # belum punya profil → diingat, dilanjutkan setelah profil & dokumen lengkap
        r = self.client.get(f"/asesi/daftar/{j.pk}/")
        self.assertRedirects(r, "/asesi/profil/", fetch_redirect_response=False)
        self.assertEqual(self.client.session["daftar_jadwal"], j.pk)


@override_settings(PRIVATE_ROOT=TMP)
class Tahap23(AlurPortal):
    """Asesmen → keputusan (bukan oleh asesor) → sertifikat → banding → laporan & ekspor."""

    def test_alur_lengkap_dan_hak_akses(self):          # jalankan alur tahap 1 dulu lalu tahap 2–3
        super().test_alur_lengkap_dan_hak_akses()
        p = Pendaftaran.objects.get(asesi__user__email="budi@contoh.id")
        units = list(self.skema.unit.all())
        # asesor lain tidak boleh mengisi
        self.masuk("asesor2@lsp.id")
        self.assertEqual(self.client.get(f"/asesmen/{p.pk}/").status_code, 403)
        self.masuk("asesor@lsp.id")
        base = {"tanggal_asesmen": str(self.jadwal.mulai), "umpan_balik": "Bagus", "pernyataan": "on"}
        data = base | {f"m_{u.id}": "observasi" for u in units} | {f"h_{u.id}": "K" for u in units}
        data[f"h_{units[0].id}"] = "BK"
        r = self.client.post(f"/asesmen/{p.pk}/", data | {"rekomendasi_akhir": "K"})
        self.assertContains(r, "tidak boleh Kompeten")                   # konsistensi K/BK
        data[f"h_{units[0].id}"] = "K"
        self.client.post(f"/asesmen/{p.pk}/", {"unggah": "1", "keterangan": "FR.IA.01", "berkas": pdf("ia01.pdf")})
        self.client.post(f"/asesmen/{p.pk}/", data | {"rekomendasi_akhir": "K"})
        p.refresh_from_db()
        self.assertEqual((p.status, p.rekomendasi_akhir, p.asesmen.count(), p.bukti.count()), ("asesmen", "K", len(units), 1))
        self.assertEqual(self.client.get(f"/keputusan/{p.pk}/").status_code, 403)   # asesor tidak memutuskan
        # asesor yang juga admin tetap tidak boleh memutuskan asesinya sendiri
        self.asesor_u.groups.add(Group.objects.get(name="admin"))
        self.client.post(f"/keputusan/{p.pk}/", {"hasil": "kompeten", "tanggal": str(date.today())})
        p.refresh_from_db()
        self.assertFalse(hasattr(p, "keputusan") and Keputusan.objects.filter(pendaftaran=p).exists())
        self.asesor_u.groups.remove(Group.objects.get(name="admin"))
        # admin memutuskan + unggah sertifikat (PDF saja)
        self.masuk("admin@lsp.id")
        r = self.client.post(f"/keputusan/{p.pk}/", {"hasil": "kompeten", "tanggal": str(date.today()),
                                                     "no_sertifikat": "62090 2423 3 0001234 2026", "berkas_sertifikat": jpg()})
        self.assertContains(r, "Hanya PDF")
        self.client.post(f"/keputusan/{p.pk}/", {"hasil": "kompeten", "tanggal": str(date.today()),
                                                 "no_sertifikat": "62090 2423 3 0001234 2026", "berkas_sertifikat": pdf("s.pdf")})
        p.refresh_from_db()
        k = Keputusan.objects.get(pendaftaran=p)
        self.assertEqual(p.status, "kompeten")
        self.assertEqual(self.client.get(f"/pendaftaran/{p.pk}/").status_code, 200)       # tanpa form verifikasi
        # sertifikat: pemilik boleh, asesi lain tidak
        self.client.logout(); self.client.login(username="sari@contoh.id", password="Kuat-Sekali-123")
        self.assertEqual(self.client.get(f"/berkas/sertifikat/{k.pk}/").status_code, 403)
        self.assertEqual(self.client.get(f"/berkas/bukti/{p.bukti.first().pk}/").status_code, 403)
        self.client.logout(); self.client.login(username="budi@contoh.id", password="Kuat-Sekali-123")
        self.assertContains(self.client.get("/asesi/"), "Unduh sertifikat")
        self.assertEqual(self.client.get(f"/berkas/sertifikat/{k.pk}/").status_code, 200)
        self.assertEqual(self.client.get(f"/berkas/bukti/{p.bukti.first().pk}/").status_code, 403)  # bukti hanya LSP/asesor
        # banding
        self.client.post("/aduan/", {"jenis": "banding", "pendaftaran": p.pk, "isi": "Saya keberatan."})
        a = Aduan.objects.get(pengaju__email="budi@contoh.id")
        self.masuk("asesor@lsp.id")
        self.assertEqual(self.client.get("/aduan/").status_code, 403)
        self.masuk("admin@lsp.id")
        self.client.post(f"/aduan/{a.pk}/", {"status": "selesai", "tanggapan": "Ditinjau, keputusan tetap."})
        a.refresh_from_db()
        self.assertEqual((a.status, a.ditangani_oleh.email), ("selesai", "admin@lsp.id"))
        # laporan & ekspor
        r = self.client.get(f"/laporan/?tahun={self.jadwal.mulai.year}")
        self.assertContains(r, "Desainer Grafis Muda")
        r = self.client.get(f"/laporan/ekspor.csv?tahun={self.jadwal.mulai.year}")
        teks = r.content.decode("utf-8-sig")
        self.assertIn("'1906011201990001", teks)
        self.assertIn("62090 2423 3 0001234 2026", teks)
        self.masuk("pimpinan@lsp.id")
        self.assertEqual(self.client.get("/laporan/").status_code, 200)
        self.assertEqual(self.client.get("/laporan/ekspor.csv").status_code, 403)       # data pribadi: bukan pimpinan
        self.assertTrue(LogAkses.objects.filter(aksi="ekspor_data").exists())
        # dasbor per jadwal
        self.masuk("admin@lsp.id")
        r = self.client.get("/jadwal/")
        self.assertContains(r, "Desainer Grafis Muda")
        r = self.client.get(f"/jadwal/{self.jadwal.pk}/")
        self.assertContains(r, "Budi Uji")
        self.assertEqual(r.context["r"]["kompeten"], 1)
        self.assertEqual(r.context["r"]["qr"], 1)
        r = self.client.get(f"/jadwal/{self.jadwal.pk}/ekspor.csv")
        self.assertIn("Budi Uji", r.content.decode("utf-8"))
        self.assertIn("62090 2423 3 0001234 2026", r.content.decode("utf-8"))
        # Token pendaftaran: HANYA Admin LSP yang bisa melihat, mengekspor, dan menambah token
        tokens = list(self.jadwal.token_pendaftaran.values_list("kode", flat=True))
        self.assertEqual(len(tokens), 16)
        r_adm = self.client.get(f"/jadwal/{self.jadwal.pk}/")
        self.assertContains(r_adm, tokens[0])
        self.assertContains(r_adm, "Token Pendaftaran")
        r_csv = self.client.get(f"/jadwal/{self.jadwal.pk}/token.csv")
        self.assertEqual(r_csv.status_code, 200)
        self.assertIn(tokens[0], r_csv.content.decode("utf-8"))
        self.assertRedirects(self.client.post(f"/jadwal/{self.jadwal.pk}/token/", {"jumlah": "4"}), f"/jadwal/{self.jadwal.pk}/")
        self.assertEqual(self.jadwal.token_pendaftaran.count(), 20)
        for email_non_admin in ("manajer@lsp.id", "pimpinan@lsp.id"):
            self.masuk(email_non_admin)
            r_na = self.client.get(f"/jadwal/{self.jadwal.pk}/")
            self.assertEqual(r_na.status_code, 200)
            self.assertNotContains(r_na, tokens[0])
            self.assertNotContains(r_na, "Token Pendaftaran")
            self.assertEqual(self.client.get(f"/jadwal/{self.jadwal.pk}/token.csv").status_code, 403)
            self.assertEqual(self.client.post(f"/jadwal/{self.jadwal.pk}/token/", {"jumlah": "2"}).status_code, 403)
        for email in ("asesor@lsp.id", "budi@contoh.id"):
            self.client.logout()
            self.client.force_login(User.objects.get(email=email))
            self.assertEqual(self.client.get(f"/jadwal/{self.jadwal.pk}/").status_code, 403)
            self.assertEqual(self.client.get(f"/jadwal/{self.jadwal.pk}/token.csv").status_code, 403)

        # Buat & ubah jadwal langsung dari Portal UI (hanya Admin LSP)
        for email_na in ("manajer@lsp.id", "pimpinan@lsp.id", "asesor@lsp.id", "budi@contoh.id"):
            self.client.logout()
            self.client.force_login(User.objects.get(email=email_na))
            self.assertEqual(self.client.get("/jadwal/baru/").status_code, 403)
            self.assertEqual(self.client.get(f"/jadwal/{self.jadwal.pk}/ubah/").status_code, 403)

        self.masuk("admin@lsp.id")
        self.assertContains(self.client.get("/jadwal/baru/"), "Simpan &amp; Buat 16 Token")
        m_tgl = date.today() + timedelta(days=20)
        # Validasi tanggal selesai < mulai ditolak
        r_bad = self.client.post("/jadwal/baru/", {
            "skema": self.skema.pk, "mulai": str(m_tgl), "selesai": str(m_tgl - timedelta(days=1)),
            "kuota": "16", "status": "buka", "publik": "on"})
        self.assertContains(r_bad, "lebih awal")
        # Buat jadwal baru -> otomatis 16 token, ketik TUK baru -> otomatis masuk master TUK LSP, redirect ke dasbor
        r_ok = self.client.post("/jadwal/baru/", {
            "skema": self.skema.pk, "mulai": str(m_tgl), "selesai": str(m_tgl + timedelta(days=1)),
            "kuota": "16", "status": "buka", "asesor": [self.asesor.pk], "catatan": "Batch UI Portal",
            "tuk_baru": "TUK Workshop Barista", "tuk_baru_jenis": "sewaktu", "tuk_baru_alamat": "Sijuk, Belitung",
            "publik": "on"})
        j_ui = Jadwal.objects.get(catatan="Batch UI Portal")
        self.assertRedirects(r_ok, f"/jadwal/{j_ui.pk}/")
        self.assertEqual(j_ui.token_pendaftaran.count(), 16)
        self.assertIn(self.asesor, j_ui.asesor.all())
        self.assertIsNotNone(j_ui.tuk)
        self.assertEqual(j_ui.tuk.nama, "TUK Workshop Barista")
        self.assertTrue(TUK.objects.filter(nama="TUK Workshop Barista").exists())
        self.assertContains(self.client.get("/jadwal/baru/"), "TUK Workshop Barista")
        # Ubah jadwal lewat Portal UI + ketik ulang nama TUK sama (case-insensitive) tidak membuat duplikat
        r_ed = self.client.post(f"/jadwal/{j_ui.pk}/ubah/", {
            "skema": self.skema.pk, "mulai": str(m_tgl), "selesai": str(m_tgl + timedelta(days=2)),
            "kuota": "20", "status": "buka", "catatan": "Batch UI Diubah",
            "tuk_baru": "tuk workshop barista", "tuk_baru_jenis": "sewaktu", "publik": "on"})
        self.assertRedirects(r_ed, f"/jadwal/{j_ui.pk}/")
        j_ui.refresh_from_db()
        self.assertEqual((j_ui.kuota, j_ui.catatan), (20, "Batch UI Diubah"))
        self.assertEqual(TUK.objects.filter(nama__iexact="TUK Workshop Barista").count(), 1)

    def test_crud_admin_semua_menu(self):
        pass

    def test_tolak_berkas_palsu_dan_nik(self):
        pass

    def test_halaman_login_google(self):
        pass



def _docx(tables):
    """Buat .docx minimal berisi tabel (untuk uji pengurai MUK)."""
    W = 'xmlns:w="http://schemas.openxmlformats.org/wordprocessingml/2006/main"'
    def cell(t):
        return "<w:tc>" + "".join(f"<w:p><w:r><w:t>{x}</w:t></w:r></w:p>" for x in t.split("|")) + "</w:tc>"
    body = "".join("<w:tbl>" + "".join("<w:tr>" + "".join(cell(c) for c in row) + "</w:tr>" for row in tb) + "</w:tbl>" for tb in tables)
    import zipfile
    b = io.BytesIO()
    with zipfile.ZipFile(b, "w") as z:
        z.writestr("[Content_Types].xml", "<Types/>")
        z.writestr("word/document.xml", f"<w:document {W}><w:body>{body}</w:body></w:document>")
    return b.getvalue()


@override_settings(PRIVATE_ROOT=TMP)
class ImporMUK(TestCase):
    @classmethod
    def setUpTestData(cls):
        call_command("siapkan_lsp", "--domain", "testserver", verbosity=0)

    def test_data_bawaan_dan_impor_docx(self):
        from .models import Elemen
        self.assertGreater(Elemen.objects.count(), 400)                   # data MUK dimuat otomatis
        self.assertEqual(Skema.objects.filter(aktif=True).count(), 48)
        self.assertEqual(Skema.objects.get(nama="Desainer Grafis Muda").dasar, "KEP. 4078/BNSP/XI/2026")
        sk = Skema.objects.get(nama="Pengoperasian Mesin Bubut")
        u1 = sk.unit.first()
        apl02 = _docx([[["Skema Sertifikasi", "Judul", ":", sk.nama]],
                       [["Unit Kompetensi 1", "Kode Unit", ":", u1.kode.replace("I", "1", 1)], ["", "Judul Unit", ":", u1.judul],
                        ["Dapatkah Saya?", "K", "BK", "Bukti"],
                        ["1. Elemen: Elemen uji satu|Kriteria Unjuk Kerja:|1.1 KUK pertama ☐|1.2 KUK kedua yang|panjang", "", "", ""]]])
        apl01 = _docx([[["No.", "Bukti Persyaratan Dasar", "Ada", "Tidak Ada"], ["1.", "Sertifikat uji coba", "", ""],
                        ["2.", "Copy KTP atau KK", "", ""]]])
        admin = User.objects.create_user("adm@lsp.id", "adm@lsp.id", "Rahasia-12345")
        admin.groups.add(Group.objects.get(name="admin"))
        self.client.login(username="adm@lsp.id", password="Rahasia-12345")
        r = self.client.post("/kelola-muk/", {"skema": sk.pk, "apl01": SimpleUploadedFile("a1.docx", apl01),
                                              "apl02": SimpleUploadedFile("a2.docx", apl02)})
        self.assertEqual(r.status_code, 200)
        e = Elemen.objects.get(unit=u1)
        self.assertEqual((e.judul, e.daftar_kuk), ("Elemen uji satu", ["KUK pertama", "KUK kedua yang panjang"]))
        self.assertEqual(list(sk.persyaratan.filter(jenis="dasar").values_list("teks", flat=True)), ["Sertifikat uji coba"])
        self.assertEqual(list(sk.persyaratan.filter(jenis="administratif").values_list("teks", flat=True)), ["Copy KTP atau KK"])
        r = self.client.post("/kelola-muk/", {"skema": sk.pk, "apl02": SimpleUploadedFile("x.docx", b"bukan docx")})
        self.assertContains(r, "bukan .docx yang valid")
        self.assertEqual(self.client.get(f"/kelola-muk/{sk.pk}/").status_code, 200)


@override_settings(PRIVATE_ROOT=TMP)
class CetakPendaftaranLama(TestCase):
    """Pendaftaran yang diisi per unit sebelum data elemen MUK dimuat tetap tercetak dengan centangnya."""
    def test_cetak_per_unit(self):
        call_command("siapkan_lsp", "--domain", "testserver", verbosity=0)
        sk = Skema.objects.get(nama="Desainer Grafis Muda")
        u = User.objects.create_user("lama@contoh.id", "lama@contoh.id", "Rahasia-12345")
        u.groups.add(Group.objects.get(name="asesi"))
        prof = ProfilAsesi.objects.create(user=u, nama_lengkap="Lama", nik="1906011201990002", tempat_lahir="X",
                                          tanggal_lahir=date(2000, 1, 1), jenis_kelamin="P", alamat="X", telepon="0812345678", pendidikan="SMK")
        j = Jadwal.objects.create(skema=sk, mulai=date.today(), selesai=date.today())
        p = Pendaftaran.objects.create(asesi=prof, jadwal=j, status="diajukan")
        for un in sk.unit.all():
            APL02.objects.create(pendaftaran=p, unit=un, kompeten=True, bukti="Sertifikat")
        self.client.login(username="lama@contoh.id", password="Rahasia-12345")
        r = self.client.get(f"/cetak/apl02/{p.pk}/")
        self.assertEqual(r.content.decode().count("☑"), 5)


class AkunAsesor(TestCase):
    @classmethod
    def setUpTestData(cls):
        for g in ("admin", "asesor", "asesi"):
            Group.objects.get_or_create(name=g)
        cls.admin = User.objects.create_user("admin@lsp.id", "admin@lsp.id", "Rahasia-12345")
        cls.admin.groups.add(Group.objects.get(name="admin"))
        def impor(nama):                 # seperti hasil impor: tanpa email, tanpa kata sandi
            u = User.objects.create_user(f"asesor.{nama}", "", None, first_name=nama.title())
            u.groups.add(Group.objects.get(name="asesor"))
            return ProfilAsesor.objects.create(user=u, no_met=f"MET.{nama}")
        cls.a1, cls.a2 = impor("cerly"), impor("dodi")

    def test_isi_email_dan_tautkan(self):
        from allauth.account.models import EmailAddress
        self.client.login(username="admin@lsp.id", password="Rahasia-12345")
        r = self.client.get("/asesor-akun/")
        self.assertContains(r, "Cerly")
        # isi email
        self.client.post("/asesor-akun/", {"aksi": "email", "profil": self.a1.pk, "email": "Cerly@Gmail.com"})
        self.a1.user.refresh_from_db()
        self.assertEqual(self.a1.user.email, "cerly@gmail.com")
        self.assertTrue(EmailAddress.objects.get(user=self.a1.user).verified)
        # email yang sudah dipakai ditolak
        r = self.client.post("/asesor-akun/", {"aksi": "email", "profil": self.a2.pk, "email": "admin@lsp.id"}, follow=True)
        self.assertContains(r, "sudah dipakai")
        # asesor mendaftar sendiri (jadi asesi) lalu ditautkan
        sendiri = User.objects.create_user("dodi@gmail.com", "dodi@gmail.com", "Kuat-Sekali-123")
        sendiri.groups.add(Group.objects.get(name="asesi"))
        lama = self.a2.user
        r = self.client.get("/asesor-akun/")
        self.assertContains(r, "dodi@gmail.com")
        self.client.post("/asesor-akun/", {"aksi": "tautkan", "profil": self.a2.pk, "akun": sendiri.pk})
        self.a2.refresh_from_db(); lama.refresh_from_db()
        self.assertEqual(self.a2.user, sendiri)
        self.assertEqual(self.a2.no_met, "MET.dodi")
        self.assertEqual(set(sendiri.groups.values_list("name", flat=True)), {"asesor"})
        self.assertFalse(lama.is_active)
        self.client.force_login(sendiri)
        self.assertRedirects(self.client.get("/"), "/asesor/", fetch_redirect_response=False)
        # akun admin tidak bisa ditautkan; non-admin tidak boleh membuka halaman
        self.client.force_login(self.admin)
        self.client.post("/asesor-akun/", {"aksi": "tautkan", "profil": self.a1.pk, "akun": self.admin.pk})
        self.a1.refresh_from_db()
        self.assertNotEqual(self.a1.user, self.admin)
        self.client.force_login(sendiri)
        self.assertEqual(self.client.get("/asesor-akun/").status_code, 403)


class TestPublicAPI(TestCase):
    @classmethod
    def setUpTestData(cls):
        for g in ("admin", "asesor", "asesi"):
            Group.objects.get_or_create(name=g)
        cls.skema = Skema.objects.create(nama="Barista Kopi", jenis="Klaster", nomor="SKM-01", aktif=True)
        cls.unit = Unit.objects.create(skema=cls.skema, kode="I.563030.001.01", judul="Mengelola Bahan Baku", urutan=1)
        Elemen.objects.create(unit=cls.unit, urutan=1, judul="Menyiapkan bahan", kuk="Menakar biji kopi")
        Persyaratan.objects.create(skema=cls.skema, jenis="dasar", urutan=1, teks="Sertifikat pelatihan barista")
        cls.tuk = TUK.objects.create(nama="TUK Workshop Barista", jenis="sewaktu", alamat="BPVP Belitung")
        cls.jadwal = Jadwal.objects.create(
            skema=cls.skema, tuk=cls.tuk,
            mulai=date.today(), selesai=date.today(),
            kuota=16, status="buka", publik=True,
        )
        u_asesi = User.objects.create_user("asesi.api@lsp.id", "asesi.api@lsp.id", "Kuat-Sekali-123")
        u_asesi.groups.add(Group.objects.get(name="asesi"))
        cls.asesi = ProfilAsesi.objects.create(
            user=u_asesi, nama_lengkap="Budi Santoso", nik="1902010101990001",
            tempat_lahir="Tanjungpandan", tanggal_lahir="1999-01-01",
            jenis_kelamin="L", alamat="Sijuk", telepon="08123456789", pendidikan="SMK",
        )
        cls.pendaftaran = Pendaftaran.objects.create(asesi=cls.asesi, jadwal=cls.jadwal, status="selesai")
        Keputusan.objects.create(
            pendaftaran=cls.pendaftaran, hasil="kompeten",
            no_sertifikat="BNSP-2026-0001", diputuskan_oleh=u_asesi,
        )

    def test_api_skema_statistik_dan_sertifikat(self):
        r_skema = self.client.get("/api/skema.json")
        self.assertEqual(r_skema.status_code, 200)
        d_skema = r_skema.json()
        self.assertEqual(len(d_skema["skema"]), 1)
        self.assertEqual(d_skema["skema"][0]["persyaratan_dasar"], ["Sertifikat pelatihan barista"])

        r_stat = self.client.get("/api/statistik.json")
        self.assertEqual(r_stat.status_code, 200)
        self.assertEqual(r_stat.json()["sertifikat_terbit"], 1)

        r_short = self.client.get("/api/sertifikat.json?q=ab")
        self.assertEqual(r_short.json()["hasil"], [])

        r_cert = self.client.get("/api/sertifikat.json?q=BNSP-2026-0001")
        self.assertEqual(r_cert.status_code, 200)
        d_cert = r_cert.json()
        self.assertEqual(len(d_cert["hasil"]), 1)
        self.assertEqual(d_cert["hasil"][0]["nama"], "Budi Santoso")
        self.assertNotIn("nik", d_cert["hasil"][0])


class TestDokumenAK(TestCase):
    @classmethod
    def setUpTestData(cls):
        for g in ("admin", "asesor", "asesi"):
            Group.objects.get_or_create(name=g)
        cls.admin = User.objects.create_user("admin.ak@lsp.id", "admin.ak@lsp.id", "Kuat-Sekali-123")
        cls.admin.groups.add(Group.objects.get(name="admin"))
        cls.u_as = User.objects.create_user("asesor.ak@lsp.id", "asesor.ak@lsp.id", "Kuat-Sekali-123")
        cls.u_as.groups.add(Group.objects.get(name="asesor"))
        cls.asesor = ProfilAsesor.objects.create(user=cls.u_as, no_met="MET.001")
        cls.u_asi = User.objects.create_user("asesi.ak@lsp.id", "asesi.ak@lsp.id", "Kuat-Sekali-123")
        cls.u_asi.groups.add(Group.objects.get(name="asesi"))
        cls.u_lain = User.objects.create_user("lain.ak@lsp.id", "lain.ak@lsp.id", "Kuat-Sekali-123")
        cls.u_lain.groups.add(Group.objects.get(name="asesi"))
        cls.asesi = ProfilAsesi.objects.create(
            user=cls.u_asi, nama_lengkap="Siti Rahma", nik="1902010202990002",
            tempat_lahir="Sijuk", tanggal_lahir="1999-02-02",
            jenis_kelamin="P", alamat="Sijuk", telepon="08123456789", pendidikan="SMA",
        )
        cls.skema = Skema.objects.create(nama="Desainer Grafis Muda", jenis="Okupasi", nomor="SKM-DG", aktif=True)
        cls.unit = Unit.objects.create(skema=cls.skema, kode="M.74100.001.02", judul="Mengaplikasikan Prinsip Desain", urutan=1)
        cls.tuk = TUK.objects.create(nama="TUK Workshop TIK", jenis="sewaktu", alamat="BPVP Belitung")
        cls.jadwal = Jadwal.objects.create(
            skema=cls.skema, tuk=cls.tuk, mulai=date.today(), selesai=date.today(),
            kuota=16, status="buka", publik=True,
        )
        cls.jadwal.asesor.add(cls.asesor)
        cls.p = Pendaftaran.objects.create(
            asesi=cls.asesi, jadwal=cls.jadwal, status="diterima",
            asesor=cls.asesor, rekomendasi_akhir="K", umpan_balik="Baik sekali",
        )
        AsesmenUnit.objects.create(pendaftaran=cls.p, unit=cls.unit, metode="observasi", hasil="K")

    def test_cetak_ak02_kartu_ak03_ak05_dan_zip(self):
        # Asesi mengisi FR.AK.03 dan mencetak Kartu & AK.02/03
        self.client.force_login(self.u_asi)
        post_ak03 = {f"j_{k}": "ya" for k, _ in Pendaftaran.AK03_KOMPONEN}
        post_ak03["catatan"] = "Pelaksanaan asesmen sangat tertib"
        r = self.client.post(f"/pendaftaran/{self.p.pk}/ak03/", post_ak03)
        self.assertRedirects(r, f"/pendaftaran/{self.p.pk}/ak03/")
        self.p.refresh_from_db()
        self.assertIsNotNone(self.p.ak03_diisi)
        self.assertEqual(self.p.ak03_catatan, "Pelaksanaan asesmen sangat tertib")

        for kode, teks in (("ak02", "FR.AK.02"), ("ak03", "FR.AK.03"), ("kartu", "KARTU PESERTA")):
            rc = self.client.get(f"/cetak/{kode}/{self.p.pk}/")
            self.assertEqual(rc.status_code, 200)
            self.assertContains(rc, teks)

        # Asesi tidak boleh akses jadwal dokumen / zip
        self.assertEqual(self.client.get(f"/jadwal/{self.jadwal.pk}/ak05/").status_code, 403)
        self.assertEqual(self.client.get(f"/jadwal/{self.jadwal.pk}/arsip.zip").status_code, 403)

        # Asesi lain ditolak akses AK.03 & cetak
        self.client.force_login(self.u_lain)
        self.assertEqual(self.client.get(f"/pendaftaran/{self.p.pk}/ak03/").status_code, 403)

        # Asesor mengisi FR.AK.05 & mencetak daftar hadir & surat tugas
        self.client.force_login(self.u_as)
        ra = self.client.post(f"/jadwal/{self.jadwal.pk}/ak05/", {
            "surat_tugas_nomor": "ST/099/LSP/2026",
            "ak05_aspek_negatif": "Berjalan lancar",
            "ak05_pencatatan": "Tidak ada",
            "ak05_saran": "Pertahankan",
            "ak05_catatan": "Selesai tepat waktu",
        })
        self.assertRedirects(ra, f"/jadwal/{self.jadwal.pk}/ak05/")
        for doc in ("ak05", "hadir", "surat-tugas"):
            rd = self.client.get(f"/jadwal/{self.jadwal.pk}/cetak/{doc}/")
            self.assertEqual(rd.status_code, 200)
        self.assertContains(self.client.get(f"/jadwal/{self.jadwal.pk}/cetak/surat-tugas/"), "ST/099/LSP/2026")

        # Admin mengunduh arsip ZIP lengkap
        self.client.force_login(self.admin)
        rz = self.client.get(f"/jadwal/{self.jadwal.pk}/arsip.zip")
        self.assertEqual(rz.status_code, 200)
        self.assertEqual(rz["Content-Type"], "application/zip")
        import io as _io, zipfile as _zf
        with _zf.ZipFile(_io.BytesIO(rz.content)) as zf:
            names = zf.namelist()
        self.assertIn("00-rekap-peserta.csv", names)
        self.assertIn("03-FR-AK-05-laporan-asesmen.html", names)
        self.assertTrue(any(n.endswith("FR-AK-02.html") for n in names))
        self.assertTrue(any(n.endswith("kartu-peserta.html") for n in names))



class TesAkunHPOtp(TestCase):
    def test_normalisasi_hp_dan_sms_gateway(self):
        from unittest.mock import patch
        from django.test import override_settings
        from lsp.sms import format_hp_e164, format_hp_lokal, kirim_sms, normalisasi_hp, samarkan_hp

        self.assertEqual(normalisasi_hp("0812-3456-7890"), "6281234567890")
        self.assertEqual(normalisasi_hp("+62 812 3456 7890"), "6281234567890")
        self.assertEqual(format_hp_lokal("6281234567890"), "081234567890")
        self.assertEqual(format_hp_e164("6281234567890"), "+6281234567890")
        self.assertEqual(samarkan_hp("6281234567890"), "0812••••7890")
        with self.assertRaises(ValueError):
            normalisasi_hp("abc123")

        with override_settings(DEBUG=False, SMS_PROVIDER=""):
            ok, msg = kirim_sms("6281234567890", "Tes")
            self.assertFalse(ok)
            self.assertIn("belum dikonfigurasi", msg)

        with override_settings(DEBUG=False, SMS_PROVIDER="zenziva", SMS_ZENZIVA_USERKEY="u", SMS_ZENZIVA_PASSKEY="p"):
            with patch("lsp.sms.requests.post") as mock_post:
                mock_post.return_value.ok = True
                mock_post.return_value.headers = {"content-type": "application/json"}
                mock_post.return_value.json.return_value = {"status": "1", "text": "Success"}
                ok, prov = kirim_sms("6281234567890", "OTP 123456")
                self.assertTrue(ok)
                self.assertEqual(prov, "zenziva")

        with override_settings(DEBUG=False, SMS_PROVIDER="twilio", TWILIO_ACCOUNT_SID="AC1", TWILIO_AUTH_TOKEN="tok", TWILIO_FROM_NUMBER="+15005550006"):
            with patch("lsp.sms.requests.post") as mock_post:
                mock_post.return_value.status_code = 201
                ok, prov = kirim_sms("6281234567890", "OTP 123456")
                self.assertTrue(ok)
                self.assertEqual(prov, "twilio")

    def test_daftar_dan_login_hp_otp_serta_kata_sandi(self):
        from unittest.mock import patch
        from django.test import override_settings
        from lsp.models import AkunHP, KodeOTP, peran_user

        sent_messages = []

        def fake_kirim(hp, pesan):
            sent_messages.append((hp, pesan))
            return True, "console"

        with override_settings(SMS_PROVIDER="console", OTP_RESEND_COOLDOWN=60):
            with patch("lsp.sms.kirim_sms", side_effect=fake_kirim):
                # 1. Buka halaman daftar No. HP
                self.assertEqual(self.client.get("/akun/hp/daftar/").status_code, 200)
                r1 = self.client.post("/akun/hp/daftar/", {
                    "nama_lengkap": "Siti Aisyah",
                    "no_hp": "081299887766",
                    "password1": "Rahasia-LSP-2026",
                    "password2": "Rahasia-LSP-2026",
                })
                self.assertEqual(r1.status_code, 200)
                self.assertContains(r1, "0812••••7766")
                self.assertEqual(len(sent_messages), 1)
                kode_otp = sent_messages[-1][1].split("Belitung: ")[1][:6]

                # 2. OTP salah ditolak & tidak langsung membuat user
                r_bad = self.client.post("/akun/hp/daftar/", {"aksi": "verifikasi", "otp": "000000"})
                self.assertContains(r_bad, "Kode OTP tidak sesuai")
                self.assertFalse(AkunHP.objects.filter(no_hp="6281299887766").exists())

                # 3. OTP benar membuat user asesi + AkunHP + login otomatis
                r_ok = self.client.post("/akun/hp/daftar/", {"aksi": "verifikasi", "otp": kode_otp})
                self.assertRedirects(r_ok, "/", fetch_redirect_response=False)
                akun = AkunHP.objects.select_related("user").get(no_hp="6281299887766")
                self.assertEqual(peran_user(akun.user), "asesi")
                self.assertEqual(akun.user.get_full_name(), "Siti Aisyah")

                # Profil prefill otomatis terisi No. HP
                r_prof = self.client.get("/asesi/profil/")
                self.assertContains(r_prof, "081299887766")
                self.client.post("/akun/logout/")

                # 4. Login menggunakan No. HP + Kata Sandi (via /akun/login/ dan /akun/popup/)
                r_pw = self.client.post("/akun/login/", {"login": "081299887766", "password": "Rahasia-LSP-2026"})
                self.assertRedirects(r_pw, "/", fetch_redirect_response=False)
                self.client.post("/akun/logout/")

                r_pop_pw = self.client.post("/akun/popup/", {
                    "mode": "masuk", "login": "+62 812-9988-7766", "password": "Rahasia-LSP-2026",
                })
                self.assertRedirects(r_pop_pw, "/akun/popup-selesai/", fetch_redirect_response=False)
                self.client.post("/akun/logout/")

                # 5. Login menggunakan No. HP + OTP SMS via /akun/popup/?mode=masuk_otp
                KodeOTP.objects.all().delete()
                r_m1 = self.client.post("/akun/popup/", {"mode": "masuk_otp", "no_hp": "081299887766"})
                self.assertEqual(r_m1.status_code, 200)
                self.assertContains(r_m1, "0812••••7766")
                kode_masuk = sent_messages[-1][1].split("Belitung: ")[1][:6]
                r_m2 = self.client.post("/akun/popup/", {"mode": "masuk_otp", "aksi": "verifikasi", "otp": kode_masuk})
                self.assertRedirects(r_m2, "/akun/popup-selesai/", fetch_redirect_response=False)


    def test_wa_gateway_dan_kirim_otp(self):
        from unittest.mock import patch
        from django.contrib.auth.models import Group, User
        from django.test import override_settings
        from lsp.sms import kirim_sms

        with override_settings(
            DEBUG=False, SMS_PROVIDER="whatsapp",
            WA_GATEWAY_URL="http://wa-test:3000", WA_GATEWAY_USER="u", WA_GATEWAY_PASS="p", WA_DEVICE_ID="lsp-otp"
        ):
            with patch("lsp.sms.requests.request") as mock_req:
                mock_req.return_value.ok = True
                mock_req.return_value.status_code = 200
                mock_req.return_value.json.return_value = {"code": "SUCCESS", "message": "Sent"}
                ok, prov = kirim_sms("6281234567890", "Kode OTP 123456")
                self.assertTrue(ok)
                self.assertEqual(prov, "whatsapp")

                mock_req.return_value.ok = False
                mock_req.return_value.status_code = 401
                mock_req.return_value.json.return_value = {"code": "AUTHENTICATION_ERROR", "message": "not connect"}
                ok2, msg2 = kirim_sms("6281234567890", "Kode OTP 123456")
                self.assertFalse(ok2)
                self.assertIn("WhatsApp Gateway LSP belum terhubung", msg2)

        # Halaman /wa-gateway/ hanya untuk admin
        u_asi = User.objects.create_user("wates", "wates@contoh.id", "Sandinya123!")
        u_asi.groups.add(Group.objects.get_or_create(name="asesi")[0])
        self.client.force_login(u_asi)
        self.assertEqual(self.client.get("/wa-gateway/").status_code, 403)

        u_adm = User.objects.create_user("waadm", "waadm@lsp.id", "Sandinya123!", is_staff=True)
        u_adm.groups.add(Group.objects.get_or_create(name="admin")[0])
        self.client.force_login(u_adm)
        with override_settings(WA_GATEWAY_URL=""):
            r_adm = self.client.get("/wa-gateway/")
            self.assertEqual(r_adm.status_code, 200)
            self.assertContains(r_adm, "WhatsApp Gateway OTP")


    def test_wa_gateway_state_connected_tanpa_jid_tetap_tampilkan_qr_dan_pair(self):
        from unittest.mock import patch
        from django.contrib.auth.models import Group, User
        from django.test import override_settings
        from lsp.sms import wa_status

        u_adm, _ = User.objects.get_or_create(username="waadm2", defaults={"email": "waadm2@lsp.id", "is_staff": True})
        u_adm.groups.add(Group.objects.get_or_create(name="admin")[0])
        self.client.force_login(u_adm)

        class FakeResp:
            def __init__(self, payload, content=b"", ok=True, status_code=200):
                self._p = payload
                self.content = content
                self.ok = ok
                self.status_code = status_code
            def json(self):
                return self._p

        def fake_wa_req(method, path, with_device=True, **kwargs):
            if path == "/devices":
                return FakeResp({"results": [{"id": "lsp-otp", "state": "connected"}]}), ""
            if path == "/app/devices":
                return FakeResp({"results": [{"device": "lsp-otp", "jid": ""}]}), ""
            if path == "/app/login":
                return FakeResp({"results": {"qr_link": "http://wa-test:3000/statics/qrcode/qr.png", "qr_duration": 30}}), ""
            if path == "/statics/qrcode/qr.png":
                return FakeResp({}, content=b"PNGDATA"), ""
            if path == "/app/login-with-code":
                return FakeResp({"results": {"pair_code": "ABCD-1234"}}), ""
            return FakeResp({}), ""

        with override_settings(WA_GATEWAY_URL="http://wa-test:3000", WA_GATEWAY_USER="u", WA_GATEWAY_PASS="p", WA_DEVICE_ID="lsp-otp"):
            with patch("lsp.sms._wa_req", side_effect=fake_wa_req):
                st = wa_status()
                self.assertFalse(st["terhubung"])
                r_qr = self.client.post("/wa-gateway/", {"aksi": "tampilkan_qr"})
                self.assertContains(r_qr, "data:image/png;base64,")
                r_pair = self.client.post("/wa-gateway/", {"aksi": "pair_code", "no_wa": "081234567890"})
                self.assertContains(r_pair, "ABCD-1234")

    def test_reset_kata_sandi_via_hp_otp(self):
        from unittest.mock import patch
        from django.contrib.auth.models import Group, User
        from django.test import override_settings
        from lsp.models import AkunHP, KodeOTP, LogAkses

        # Akun asesi & akun non-asesi (petugas)
        g_asi, _ = Group.objects.get_or_create(name="asesi")
        g_adm, _ = Group.objects.get_or_create(name="admin")
        u_asi = User.objects.create_user("hp_6281311223344", "", "SandiLama-2026!", first_name="Budi")
        u_asi.groups.add(g_asi)
        AkunHP.objects.create(user=u_asi, no_hp="6281311223344", terverifikasi=True)

        u_adm = User.objects.create_user("adm_hp", "admhp@lsp.id", "AdminSandi-2026!", is_staff=True)
        u_adm.groups.add(g_adm)
        AkunHP.objects.create(user=u_adm, no_hp="6281399001122", terverifikasi=True)

        sent = []

        def fake_kirim(hp, pesan):
            sent.append((hp, pesan))
            return True, "console"

        with override_settings(SMS_PROVIDER="console", OTP_RESEND_COOLDOWN=60):
            with patch("lsp.sms.kirim_sms", side_effect=fake_kirim):
                self.assertEqual(self.client.get("/akun/hp/reset/").status_code, 200)
                self.assertEqual(self.client.get("/akun/popup/?mode=reset_hp").status_code, 200)

                # Non-terdaftar dan non-asesi ditolak
                r_nf = self.client.post("/akun/hp/reset/", {"no_hp": "081900001111"})
                self.assertContains(r_nf, "Nomor HP belum terdaftar")
                r_adm = self.client.post("/akun/hp/reset/", {"no_hp": "081399001122"})
                self.assertContains(r_adm, "khusus untuk asesi")
                self.assertEqual(len(sent), 0)

                # Langkah 1: kirim OTP reset untuk asesi
                r1 = self.client.post("/akun/hp/reset/", {"no_hp": "0813-1122-3344"})
                self.assertEqual(r1.status_code, 200)
                self.assertContains(r1, "0813••••3344")
                self.assertEqual(len(sent), 1)
                kode = sent[-1][1].split("Belitung: ")[1][:6]

                # Konfirmasi sandi tidak cocok tidak mengonsumsi OTP
                r_mismatch = self.client.post("/akun/hp/reset/", {
                    "aksi": "verifikasi",
                    "otp": kode,
                    "password1": "SandiBaru-2026!",
                    "password2": "Beda-2026!",
                })
                self.assertContains(r_mismatch, "tidak cocok")
                self.assertIsNone(KodeOTP.objects.filter(no_hp="6281311223344", tujuan="reset").first().dipakai_pada)

                # OTP salah ditolak
                r_bad = self.client.post("/akun/hp/reset/", {
                    "aksi": "verifikasi",
                    "otp": "000000",
                    "password1": "SandiBaru-2026!",
                    "password2": "SandiBaru-2026!",
                })
                self.assertContains(r_bad, "Kode OTP tidak sesuai")

                # OTP benar + sandi baru cocok berhasil & langsung masuk
                r_ok = self.client.post("/akun/hp/reset/", {
                    "aksi": "verifikasi",
                    "otp": kode,
                    "password1": "SandiBaru-2026!",
                    "password2": "SandiBaru-2026!",
                })
                self.assertRedirects(r_ok, "/", fetch_redirect_response=False)
                self.assertTrue(LogAkses.objects.filter(user=u_asi, aksi="reset_hp_otp").exists())
                self.client.post("/akun/logout/")

                # Sandi lama ditolak, sandi baru diterima
                r_old = self.client.post("/akun/login/", {"login": "081311223344", "password": "SandiLama-2026!"})
                self.assertEqual(r_old.status_code, 200)
                r_new = self.client.post("/akun/login/", {"login": "081311223344", "password": "SandiBaru-2026!"})
                self.assertRedirects(r_new, "/", fetch_redirect_response=False)
                self.client.post("/akun/logout/")

                # Uji juga via popup (?mode=reset_hp)
                KodeOTP.objects.all().delete()
                r_p1 = self.client.post("/akun/popup/", {"mode": "reset_hp", "no_hp": "081311223344"})
                self.assertContains(r_p1, "0813••••3344")
                kode_pop = sent[-1][1].split("Belitung: ")[1][:6]
                r_p2 = self.client.post("/akun/popup/", {
                    "mode": "reset_hp",
                    "aksi": "verifikasi",
                    "otp": kode_pop,
                    "password1": "SandiPopup-2026!",
                    "password2": "SandiPopup-2026!",
                })
                self.assertRedirects(r_p2, "/akun/popup-selesai/", fetch_redirect_response=False)

