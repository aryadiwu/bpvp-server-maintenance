"""Model data Portal Sertifikasi LSP P2 BPVP Belitung."""
import secrets
import uuid

from django.conf import settings
from django.core.files.storage import FileSystemStorage
from django.db import models, transaction
from django.db.models.signals import post_save
from django.dispatch import receiver
from django.utils import timezone

PERAN = (("admin", "Admin LSP"), ("manajer", "Manajer Sertifikasi"), ("pimpinan", "Pimpinan"),
         ("asesor", "Asesor"), ("asesi", "Asesi"))


def peran_user(user):
    """Peran utama pengguna (dari grup Django); default asesi."""
    if not user.is_authenticated:
        return None
    if user.is_superuser:
        return "admin"
    names = set(user.groups.values_list("name", flat=True))
    for kode, _label in PERAN:
        if kode in names:
            return kode
    return "asesi"


class Skema(models.Model):
    nama = models.CharField(max_length=200, unique=True)
    jenis = models.CharField(max_length=40)
    dasar = models.CharField("Dasar ruang lingkup", max_length=120, default="KEP. 4078/BNSP/XI/2026")
    aktif = models.BooleanField(default=True)
    urutan = models.PositiveIntegerField(default=0)
    nomor = models.CharField("Nomor skema", max_length=80, blank=True)
    muk_sumber = models.CharField("Sumber data MUK (APL-01/02)", max_length=250, blank=True)
    muk_perlu_diperiksa = models.BooleanField("Data MUK perlu diperiksa ulang", default=False,
                                              help_text="Dicentang bila elemen/KUK diketik ulang dari PDF/scan.")
    muk_diperbarui = models.DateTimeField(null=True, blank=True)

    class Meta:
        ordering = ["urutan", "nama"]
        verbose_name_plural = "skema"

    def __str__(self):
        return self.nama


class Unit(models.Model):
    skema = models.ForeignKey(Skema, related_name="unit", on_delete=models.CASCADE)
    kode = models.CharField(max_length=40)
    judul = models.CharField(max_length=300)
    urutan = models.PositiveIntegerField(default=0)
    standar = models.CharField("Standar kompetensi kerja", max_length=150, blank=True)

    class Meta:
        ordering = ["skema", "urutan"]
        unique_together = [("skema", "kode")]

    def __str__(self):
        return f"{self.kode} {self.judul}"


class Elemen(models.Model):
    """Elemen kompetensi + Kriteria Unjuk Kerja (dari FR.APL.02 MUK)."""
    unit = models.ForeignKey(Unit, related_name="elemen", on_delete=models.CASCADE)
    urutan = models.PositiveIntegerField(default=0)
    judul = models.CharField(max_length=400)
    kuk = models.TextField("Kriteria Unjuk Kerja (satu per baris)", blank=True)

    class Meta:
        ordering = ["unit", "urutan"]
        verbose_name_plural = "elemen"

    def __str__(self):
        return f"{self.urutan}. {self.judul}"

    @property
    def daftar_kuk(self):
        return [x for x in self.kuk.splitlines() if x.strip()]


class Persyaratan(models.Model):
    """Bukti persyaratan dasar / administratif pemohon (FR.APL.01 bagian 3), per skema."""
    JENIS = (("dasar", "Bukti persyaratan dasar"), ("administratif", "Bukti administratif"))
    skema = models.ForeignKey(Skema, related_name="persyaratan", on_delete=models.CASCADE)
    jenis = models.CharField(max_length=14, choices=JENIS)
    urutan = models.PositiveIntegerField(default=0)
    teks = models.CharField(max_length=500)

    class Meta:
        ordering = ["skema", "-jenis", "urutan"]       # 'dasar' (3.1) sebelum 'administratif' (3.2)
        verbose_name_plural = "persyaratan"

    def __str__(self):
        return self.teks


class Petugas(models.Model):
    """No. registrasi admin/petugas LSP yang dicetak di FR.APL.01."""
    user = models.OneToOneField(settings.AUTH_USER_MODEL, related_name="petugas", on_delete=models.CASCADE)
    no_reg = models.CharField("No. Reg", max_length=60, blank=True)

    class Meta:
        verbose_name_plural = "petugas (No. Reg admin)"

    def __str__(self):
        return self.user.get_full_name() or self.user.email


class TUK(models.Model):
    nama = models.CharField(max_length=150)
    alamat = models.CharField(max_length=250, blank=True)
    jenis = models.CharField(max_length=30, choices=(("sewaktu", "Sewaktu"), ("tempat_kerja", "Tempat Kerja"),
                                                     ("mandiri", "Mandiri")), default="sewaktu")

    class Meta:
        verbose_name = "TUK"
        verbose_name_plural = "TUK"

    def __str__(self):
        return self.nama


class ProfilAsesor(models.Model):
    user = models.OneToOneField(settings.AUTH_USER_MODEL, related_name="asesor", on_delete=models.CASCADE)
    no_met = models.CharField("No. registrasi (MET)", max_length=60, blank=True)
    berlaku_sampai = models.DateField(null=True, blank=True)
    skema = models.ManyToManyField(Skema, blank=True, related_name="asesor")

    class Meta:
        verbose_name_plural = "profil asesor"

    def __str__(self):
        return self.user.get_full_name() or self.user.email


class Jadwal(models.Model):
    STATUS = (("buka", "Pendaftaran dibuka"), ("tutup", "Pendaftaran ditutup"), ("selesai", "Selesai"))
    skema = models.ForeignKey(Skema, on_delete=models.PROTECT, related_name="jadwal")
    tuk = models.ForeignKey(TUK, on_delete=models.PROTECT, null=True, blank=True)
    mulai = models.DateField()
    selesai = models.DateField()
    kuota = models.PositiveIntegerField(default=16)
    status = models.CharField(max_length=10, choices=STATUS, default="buka")
    asesor = models.ManyToManyField(ProfilAsesor, blank=True, related_name="jadwal")
    catatan = models.CharField(max_length=250, blank=True)
    publik = models.BooleanField("Tampilkan di website LSP", default=True,
                                 help_text="Matikan untuk jadwal uji coba/internal agar tidak tampil di halaman Jadwal website.")
    surat_tugas_nomor = models.CharField("Nomor Surat Tugas Asesor", max_length=100, blank=True)
    ak05_aspek_negatif = models.TextField("Aspek negatif & positif dalam asesmen (FR.AK.05)", blank=True)
    ak05_pencatatan = models.TextField("Pencatatan penolakan hasil asesmen (FR.AK.05)", blank=True)
    ak05_saran = models.TextField("Saran perbaikan (FR.AK.05)", blank=True)
    ak05_catatan = models.TextField("Catatan laporan asesmen (FR.AK.05)", blank=True)
    ak05_asesor = models.ForeignKey(ProfilAsesor, null=True, blank=True, on_delete=models.SET_NULL,
                                    related_name="+", verbose_name="Asesor pengisi FR.AK.05")
    ak05_dibuat = models.DateTimeField("Waktu pengisian FR.AK.05", null=True, blank=True)

    class Meta:
        ordering = ["-mulai"]
        verbose_name_plural = "jadwal"

    def __str__(self):
        return f"{self.skema} — {self.mulai:%d/%m/%Y}"

    @property
    def terisi(self):
        return self.pendaftaran.exclude(status__in=("draft", "ditolak", "batal")).count()

    def buat_token(self, jumlah=16):
        """Generate sejumlah token pendaftaran unik untuk jadwal ini."""
        alfabet = "ABCDEFGHJKLMNPQRSTUVWXYZ23456789"
        baru = []
        with transaction.atomic():
            ada = set(TokenPendaftaran.objects.values_list("kode", flat=True))
            while len(baru) < jumlah:
                kode = "".join(secrets.choice(alfabet) for _ in range(8))
                if kode not in ada:
                    ada.add(kode)
                    baru.append(TokenPendaftaran(jadwal=self, kode=kode))
            TokenPendaftaran.objects.bulk_create(baru)
        return baru


class TokenPendaftaran(models.Model):
    """Token pendaftaran sekali pakai per Jadwal UJK (hanya diketahui Admin LSP)."""
    jadwal = models.ForeignKey(Jadwal, related_name="token_pendaftaran", on_delete=models.CASCADE)
    kode = models.CharField("Kode token", max_length=16, unique=True, db_index=True)
    pendaftaran = models.OneToOneField("Pendaftaran", null=True, blank=True,
                                       related_name="token_dipakai", on_delete=models.SET_NULL)
    dibuat = models.DateTimeField(default=timezone.now)
    digunakan_pada = models.DateTimeField(null=True, blank=True)

    class Meta:
        ordering = ["pendaftaran_id", "id"]
        verbose_name = "token pendaftaran"
        verbose_name_plural = "token pendaftaran"

    def __str__(self):
        status = "terpakai" if self.pendaftaran_id else "tersedia"
        return f"{self.kode} ({status})"


@receiver(post_save, sender=Jadwal)
def _buat_token_jadwal_baru(sender, instance, created, **kwargs):
    if created and not instance.token_pendaftaran.exists():
        instance.buat_token(16)


class ProfilAsesi(models.Model):
    user = models.OneToOneField(settings.AUTH_USER_MODEL, related_name="asesi", on_delete=models.CASCADE)
    nama_lengkap = models.CharField(max_length=150)
    nik = models.CharField("NIK", max_length=16)
    tempat_lahir = models.CharField(max_length=80)
    tanggal_lahir = models.DateField()
    jenis_kelamin = models.CharField(max_length=1, choices=(("L", "Laki-laki"), ("P", "Perempuan")))
    alamat = models.TextField()
    telepon = models.CharField(max_length=20)
    pendidikan = models.CharField("Pendidikan terakhir", max_length=40)
    pekerjaan = models.CharField("Pekerjaan / instansi", max_length=150, blank=True)
    kebangsaan = models.CharField(max_length=40, default="Indonesia")
    kode_pos = models.CharField("Kode pos", max_length=10, blank=True)
    telp_rumah = models.CharField("Telepon rumah", max_length=20, blank=True)
    telp_kantor = models.CharField("Telepon kantor", max_length=20, blank=True)
    institusi = models.CharField("Nama institusi / perusahaan", max_length=150, blank=True)
    jabatan = models.CharField(max_length=100, blank=True)
    alamat_kantor = models.CharField("Alamat kantor", max_length=250, blank=True)
    kode_pos_kantor = models.CharField("Kode pos kantor", max_length=10, blank=True)
    telp_instansi = models.CharField("Telp kantor/instansi", max_length=20, blank=True)
    fax_instansi = models.CharField("Fax", max_length=20, blank=True)
    email_instansi = models.EmailField("E-mail kantor", blank=True)
    setuju_data = models.DateTimeField("Persetujuan pemrosesan data pribadi", null=True)

    class Meta:
        verbose_name_plural = "profil asesi"

    def __str__(self):
        return self.nama_lengkap

    @property
    def nik_tersamar(self):
        return f"{self.nik[:4]}********{self.nik[-4:]}" if len(self.nik) == 16 else "—"


def _privat():
    return FileSystemStorage(location=settings.PRIVATE_ROOT, base_url=None)   # tidak pernah dilayani langsung


def _dok_path(instance, filename):
    ext = filename.rsplit(".", 1)[-1].lower()
    return f"asesi/{instance.asesi.user_id}/{instance.jenis}-{uuid.uuid4().hex[:10]}.{ext}"


class Dokumen(models.Model):
    JENIS = (("ktp", "KTP"), ("foto", "Pas foto 3x4 latar merah"), ("pelatihan", "Sertifikat pelatihan / SKL"),
             ("ijazah", "Ijazah terakhir"), ("lain", "Dokumen pendukung lain"))
    STATUS = (("menunggu", "Menunggu verifikasi"), ("sah", "Sah"), ("tolak", "Perlu diganti"))
    asesi = models.ForeignKey(ProfilAsesi, related_name="dokumen", on_delete=models.CASCADE)
    jenis = models.CharField(max_length=12, choices=JENIS)
    berkas = models.FileField(upload_to=_dok_path, storage=_privat)
    nama_asli = models.CharField(max_length=200)
    status = models.CharField(max_length=10, choices=STATUS, default="menunggu")
    catatan = models.CharField(max_length=250, blank=True)
    diunggah = models.DateTimeField(default=timezone.now)

    class Meta:
        ordering = ["jenis", "-diunggah"]
        verbose_name_plural = "dokumen"

    def __str__(self):
        return f"{self.get_jenis_display()} — {self.asesi}"


class Pendaftaran(models.Model):
    STATUS = (("draft", "Draf"), ("diajukan", "Diajukan — menunggu verifikasi"), ("perbaikan", "Perlu perbaikan"),
              ("diterima", "Berkas lengkap — terjadwal"), ("ditolak", "Tidak memenuhi syarat"), ("batal", "Dibatalkan"),
              ("asesmen", "Sedang diasesmen"), ("kompeten", "Kompeten"), ("belum_kompeten", "Belum kompeten"))
    TUJUAN = (("sertifikasi", "Sertifikasi"), ("pkt", "Pengakuan Kompetensi Terkini (PKT)"),
              ("rpl", "Rekognisi Pembelajaran Lampau (RPL)"), ("lain", "Lainnya"))
    asesi = models.ForeignKey(ProfilAsesi, related_name="pendaftaran", on_delete=models.CASCADE)
    jadwal = models.ForeignKey(Jadwal, related_name="pendaftaran", on_delete=models.PROTECT)
    tujuan = models.CharField("Tujuan asesmen", max_length=12, choices=TUJUAN, default="sertifikasi")
    asal_pelatihan = models.CharField("Program pelatihan yang diikuti", max_length=200, blank=True)
    status = models.CharField(max_length=16, choices=STATUS, default="draft")
    catatan_admin = models.TextField(blank=True)
    rekomendasi_apl02 = models.CharField("Rekomendasi asesor atas APL-02", max_length=10, blank=True,
                                         choices=(("lanjut", "Asesmen dapat dilanjutkan"), ("belum", "Belum dapat dilanjutkan")))
    catatan_asesor = models.TextField(blank=True)
    rekomendasi_akhir = models.CharField("Rekomendasi akhir asesor", max_length=2, blank=True,
                                         choices=(("K", "Kompeten"), ("BK", "Belum kompeten")))
    tanggal_asesmen = models.DateField(null=True, blank=True)
    umpan_balik = models.TextField("Umpan balik untuk asesi", blank=True)
    pernyataan_asesor = models.DateTimeField("Pernyataan asesor (asesmen sesuai prinsip VRFF & aturan bukti)", null=True, blank=True)
    asesor = models.ForeignKey(ProfilAsesor, null=True, blank=True, on_delete=models.SET_NULL, related_name="asesi")
    ttd_asesi = models.DateTimeField("Pernyataan/tanda tangan pemohon (APL-01 & APL-02)", null=True, blank=True)
    rekomendasi_lsp = models.CharField("Rekomendasi LSP (APL-01)", max_length=14, blank=True,
                                       choices=(("diterima", "Diterima sebagai peserta sertifikasi"),
                                                ("tidak_diterima", "Tidak diterima sebagai peserta sertifikasi")))
    admin_apl01 = models.ForeignKey(settings.AUTH_USER_MODEL, null=True, blank=True, related_name="+", on_delete=models.SET_NULL)
    nama_admin_apl01 = models.CharField("Nama Admin LSP (tampil di PDF FR.APL.01)", max_length=150, blank=True)
    no_reg_admin_apl01 = models.CharField("No. Reg Admin LSP (opsional)", max_length=60, blank=True)
    tgl_apl01 = models.DateTimeField(null=True, blank=True)
    ttd_asesor_apl02 = models.DateTimeField(null=True, blank=True)
    AK01_BUKTI = (
        ("portofolio", "Hasil Verifikasi Portofolio"),
        ("reviu_produk", "Hasil Reviu Produk"),
        ("observasi", "Hasil Observasi Langsung"),
        ("terstruktur", "Hasil Kegiatan Terstruktur"),
        ("lisan", "Hasil Pertanyaan Lisan"),
        ("tertulis", "Hasil Pertanyaan Tertulis"),
        ("wawancara", "Hasil Pertanyaan Wawancara"),
        ("lainnya", "Lainnya"),
    )
    ak01_bukti = models.JSONField("Bukti yang akan dikumpulkan (FR.AK.01)", default=list, blank=True)
    ak01_bukti_lain = models.CharField("Bukti lainnya (FR.AK.01)", max_length=200, blank=True)
    ak01_tanggal = models.DateField("Tanggal pelaksanaan asesmen (FR.AK.01)", null=True, blank=True)
    ak01_waktu = models.CharField("Waktu pelaksanaan (FR.AK.01)", max_length=60, blank=True)
    ak01_tuk = models.ForeignKey(TUK, null=True, blank=True, related_name="ak01", on_delete=models.SET_NULL,
                                 verbose_name="TUK pelaksanaan (FR.AK.01)")
    ak01_asesor_setuju = models.BooleanField("Pernyataan kerahasiaan Asesor (FR.AK.01)", default=False)
    ak01_tgl_asesor = models.DateTimeField("Tanggal persetujuan Asesor (FR.AK.01)", null=True, blank=True)
    ak01_asesi_banding = models.BooleanField("Asesi mendapat penjelasan hak & prosedur banding (FR.AK.01)", default=False)
    ak01_asesi_setuju = models.BooleanField("Persetujuan asesmen & kerahasiaan Asesi (FR.AK.01)", default=False)
    ak01_tgl_asesi = models.DateTimeField("Tanggal persetujuan Asesi (FR.AK.01)", null=True, blank=True)
    AK03_KOMPONEN = (
        ("arahan", "Saya mendapatkan penjelasan yang cukup memadai mengenai proses asesmen/uji kompetensi"),
        ("kesempatan", "Saya diberikan kesempatan untuk mempelajari standar kompetensi yang akan diujikan dan menilai diri sendiri"),
        ("metode", "Asesor memberikan kesempatan untuk mendiskusikan/menegosiasikan metode, instrumen dan sumber asesmen serta jadwal asesmen"),
        ("ramah", "Asesor berusaha menggali seluruh bukti pendukung yang sesuai dengan latar belakang pelatihan dan pengalaman yang saya miliki"),
        ("jaminan", "Saya sepenuhnya diberikan jaminan kerahasiaan atas hasil asesmen serta diberikan informasi bahwa umpan balik ini tidak memengaruhi keputusan asesmen"),
        ("motivasi", "Asesor melaksanakan asesmen dengan penuh semangat, ramah dan memotivasi"),
        ("adil", "Asesor menggunakan cara yang adil, tidak diskriminatif dan sesuai prosedur"),
        ("kesesuaian", "Asesor memberikan umpan balik yang mendukung setelah asesmen serta tindak lanjut hasil asesmen"),
        ("banding", "Asesor bersama saya mempelajari semua dokumen asesmen serta menandatangani dokumen tersebut"),
        ("nyaman", "Suasana dan fasilitas Tempat Uji Kompetensi (TUK) mendukung pelaksanaan asesmen dengan baik"),
    )
    ak03_jawaban = models.JSONField("Jawaban umpan balik (FR.AK.03)", default=dict, blank=True)
    ak03_catatan = models.TextField("Catatan / komentar lainnya (FR.AK.03)", blank=True)
    ak03_diisi = models.DateTimeField("Waktu pengisian FR.AK.03", null=True, blank=True)
    konfirmasi_nonce = models.CharField(max_length=32, blank=True)
    konfirmasi_dibuat = models.DateTimeField(null=True, blank=True)
    ttd_perangkat = models.CharField("Konfirmasi QR dari perangkat", max_length=200, blank=True)
    dibuat = models.DateTimeField(default=timezone.now)
    diajukan = models.DateTimeField(null=True, blank=True)

    class Meta:
        ordering = ["-dibuat"]
        verbose_name = "pendaftaran (APL-01)"
        verbose_name_plural = "pendaftaran (APL-01)"
        constraints = [models.UniqueConstraint(fields=["asesi", "jadwal"], name="satu_daftar_per_jadwal")]

    def __str__(self):
        return f"{self.asesi} — {self.jadwal}"

    @property
    def per_elemen(self):
        return Elemen.objects.filter(unit__skema_id=self.jadwal.skema_id).exists()

    @property
    def apl02_lengkap(self):
        return self.apl02.count() == self.jadwal.skema.unit.count() and self.jadwal.skema.unit.exists()


def _nama_bukti(dokumen, teks):
    """Nama jenis bukti yang dilampirkan pada cetak FR.APL.02 tanpa nama file unggahan."""
    if dokumen is not None:
        return dokumen.get_jenis_display()
    if not teks:
        return ""
    hasil = []
    for item in teks.split(";"):
        s = item.strip()
        if ":" in s:
            s = s.split(":", 1)[0].strip()
        if s and s not in hasil:
            hasil.append(s)
    return "; ".join(hasil)


class APL02(models.Model):
    pendaftaran = models.ForeignKey(Pendaftaran, related_name="apl02", on_delete=models.CASCADE)
    unit = models.ForeignKey(Unit, on_delete=models.PROTECT)
    kompeten = models.BooleanField("Saya kompeten pada unit ini")
    bukti = models.CharField("Bukti pendukung", max_length=300, blank=True)
    dokumen = models.ForeignKey("Dokumen", null=True, blank=True, on_delete=models.SET_NULL, related_name="+")

    @property
    def nama_bukti(self):
        return _nama_bukti(self.dokumen, self.bukti)

    class Meta:
        unique_together = [("pendaftaran", "unit")]
        verbose_name = "APL-02 (asesmen mandiri)"
        verbose_name_plural = "APL-02 (asesmen mandiri)"


class APL02Elemen(models.Model):
    """Asesmen mandiri per ELEMEN sesuai FR.APL.02 MUK ("Dapatkah saya?")."""
    pendaftaran = models.ForeignKey(Pendaftaran, related_name="apl02_elemen", on_delete=models.CASCADE)
    elemen = models.ForeignKey(Elemen, on_delete=models.PROTECT)
    kompeten = models.BooleanField()
    bukti = models.CharField("Bukti yang relevan", max_length=300, blank=True)
    dokumen = models.ForeignKey(Dokumen, null=True, blank=True, on_delete=models.SET_NULL, related_name="+")

    @property
    def nama_bukti(self):
        return _nama_bukti(self.dokumen, self.bukti)

    class Meta:
        unique_together = [("pendaftaran", "elemen")]
        verbose_name_plural = "APL-02 per elemen"


class PenilaianPersyaratan(models.Model):
    """FR.APL.01 bagian 3: asesi menyatakan ada/tidak & menautkan dokumen; admin menilai memenuhi syarat."""
    HASIL = (("memenuhi", "Ada — memenuhi syarat"), ("tidak_memenuhi", "Ada — tidak memenuhi syarat"), ("tidak_ada", "Tidak ada"))
    pendaftaran = models.ForeignKey(Pendaftaran, related_name="persyaratan", on_delete=models.CASCADE)
    persyaratan = models.ForeignKey(Persyaratan, on_delete=models.PROTECT)
    ada = models.BooleanField("Ada (menurut pemohon)", default=False)
    dokumen = models.ForeignKey(Dokumen, null=True, blank=True, on_delete=models.SET_NULL)
    hasil = models.CharField(max_length=14, choices=HASIL, blank=True)

    class Meta:
        unique_together = [("pendaftaran", "persyaratan")]
        ordering = ["-persyaratan__jenis", "persyaratan__urutan"]


class LogAkses(models.Model):
    """Jejak akses data pribadi (UU PDP): siapa membuka berkas/profil siapa, kapan."""
    waktu = models.DateTimeField(default=timezone.now)
    user = models.ForeignKey(settings.AUTH_USER_MODEL, null=True, on_delete=models.SET_NULL)
    aksi = models.CharField(max_length=40)
    objek = models.CharField(max_length=200)

    class Meta:
        ordering = ["-waktu"]
        verbose_name_plural = "log akses"


# ------------------------------------------------------------------ Tahap 2–3: asesmen, keputusan, banding/keluhan

class AsesmenUnit(models.Model):
    """Rekaman asesmen asesor per unit (FR.AK.02)."""
    METODE = (("observasi", "Observasi/demonstrasi"), ("tertulis", "Tes tertulis"), ("lisan", "Tanya jawab lisan"),
              ("portofolio", "Verifikasi portofolio"), ("wawancara", "Wawancara"))
    pendaftaran = models.ForeignKey("Pendaftaran", related_name="asesmen", on_delete=models.CASCADE)
    unit = models.ForeignKey(Unit, on_delete=models.PROTECT)
    metode = models.CharField(max_length=12, choices=METODE, default="observasi")
    hasil = models.CharField(max_length=2, choices=(("K", "Kompeten"), ("BK", "Belum kompeten")))
    catatan = models.CharField(max_length=300, blank=True)

    class Meta:
        unique_together = [("pendaftaran", "unit")]
        verbose_name = "rekaman asesmen per unit"
        verbose_name_plural = "rekaman asesmen per unit"


def _bukti_path(instance, filename):
    ext = filename.rsplit(".", 1)[-1].lower()
    return f"asesmen/{instance.pendaftaran_id}/{uuid.uuid4().hex[:12]}.{ext}"


class BuktiAsesmen(models.Model):
    pendaftaran = models.ForeignKey("Pendaftaran", related_name="bukti", on_delete=models.CASCADE)
    keterangan = models.CharField(max_length=150)
    berkas = models.FileField(upload_to=_bukti_path, storage=_privat)
    nama_asli = models.CharField(max_length=200)
    diunggah_oleh = models.ForeignKey(settings.AUTH_USER_MODEL, null=True, on_delete=models.SET_NULL)
    diunggah = models.DateTimeField(default=timezone.now)

    class Meta:
        verbose_name_plural = "bukti asesmen"


class Keputusan(models.Model):
    """Keputusan sertifikasi oleh personel yang BERBEDA dari asesor (ketidakberpihakan)."""
    pendaftaran = models.OneToOneField("Pendaftaran", related_name="keputusan", on_delete=models.CASCADE)
    hasil = models.CharField(max_length=16, choices=(("kompeten", "Kompeten"), ("belum_kompeten", "Belum kompeten")))
    tanggal = models.DateField(default=timezone.localdate)
    catatan = models.TextField(blank=True)
    no_sertifikat = models.CharField("Nomor sertifikat / registrasi BNSP", max_length=80, blank=True)
    berkas_sertifikat = models.FileField(upload_to=_bukti_path, storage=_privat, blank=True)
    diputuskan_oleh = models.ForeignKey(settings.AUTH_USER_MODEL, null=True, on_delete=models.SET_NULL)
    dibuat = models.DateTimeField(default=timezone.now)

    class Meta:
        verbose_name_plural = "keputusan sertifikasi"


class Aduan(models.Model):
    """Banding atas keputusan sertifikasi atau keluhan (Panduan Mutu 9.8–9.9)."""
    JENIS = (("banding", "Banding atas keputusan"), ("keluhan", "Keluhan"))
    STATUS = (("diterima", "Diterima"), ("diproses", "Sedang diproses"), ("selesai", "Selesai"))
    pengaju = models.ForeignKey(settings.AUTH_USER_MODEL, related_name="aduan", on_delete=models.CASCADE)
    jenis = models.CharField(max_length=8, choices=JENIS)
    pendaftaran = models.ForeignKey("Pendaftaran", null=True, blank=True, on_delete=models.SET_NULL)
    isi = models.TextField()
    status = models.CharField(max_length=10, choices=STATUS, default="diterima")
    tanggapan = models.TextField(blank=True)
    ditangani_oleh = models.ForeignKey(settings.AUTH_USER_MODEL, null=True, blank=True, related_name="aduan_ditangani",
                                       on_delete=models.SET_NULL)
    dibuat = models.DateTimeField(default=timezone.now)
    diperbarui = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ["-dibuat"]
        verbose_name_plural = "banding & keluhan"


class AkunHP(models.Model):
    """Tautan nomor HP terverifikasi pada akun pengguna (untuk login No. HP + kata sandi/OTP)."""
    user = models.OneToOneField(settings.AUTH_USER_MODEL, related_name="akun_hp", on_delete=models.CASCADE)
    no_hp = models.CharField("No. HP (format 628...)", max_length=20, unique=True, db_index=True)
    terverifikasi = models.BooleanField(default=True)
    dibuat = models.DateTimeField(default=timezone.now)
    diperbarui = models.DateTimeField(auto_now=True)

    class Meta:
        verbose_name = "akun no. HP"
        verbose_name_plural = "akun no. HP"

    def __str__(self):
        return f"{self.tampil_lokal()} ({self.user})"

    def tampil_lokal(self):
        return "0" + self.no_hp[2:] if self.no_hp.startswith("628") else self.no_hp


class KodeOTP(models.Model):
    """Rekaman OTP SMS sekali pakai (disimpan dalam bentuk hash)."""
    TUJUAN = (("daftar", "Pendaftaran Akun"), ("masuk", "Masuk Portal"), ("reset", "Reset Kata Sandi"))
    no_hp = models.CharField(max_length=20, db_index=True)
    tujuan = models.CharField(max_length=10, choices=TUJUAN)
    kode_hash = models.CharField(max_length=128)
    percobaan = models.PositiveSmallIntegerField(default=0)
    kadaluwarsa = models.DateTimeField()
    dipakai_pada = models.DateTimeField(null=True, blank=True)
    ip_address = models.GenericIPAddressField(null=True, blank=True)
    dibuat = models.DateTimeField(default=timezone.now)

    class Meta:
        ordering = ["-dibuat"]
        verbose_name = "kode OTP"
        verbose_name_plural = "kode OTP"

    def __str__(self):
        return f"{self.no_hp} [{self.tujuan}]"
