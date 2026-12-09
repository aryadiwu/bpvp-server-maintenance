import re

from django import forms
from django.conf import settings
from django.db.models import Case, IntegerField, Value, When
from django.utils import timezone

from django.contrib.auth import get_user_model
from django.core.validators import validate_email

from .models import (APL02, APL02Elemen, Dokumen, Elemen, Jadwal, Pendaftaran,
                     PenilaianPersyaratan, Persyaratan, ProfilAsesi, ProfilAsesor,
                     Skema, TUK, TokenPendaftaran, Unit)

W = {"class": "form-control"}
S = {"class": "form-select"}


def _ambil_atau_buat_tuk(nama_baru, jenis="sewaktu", alamat=""):
    """Ambil TUK yang sudah ada (case-insensitive) atau buat permanen di master TUK LSP."""
    nama = " ".join((nama_baru or "").split())
    if not nama:
        return None
    tuk_obj = TUK.objects.filter(nama__iexact=nama).first()
    if tuk_obj:
        return tuk_obj
    return TUK.objects.create(
        nama=nama,
        jenis=jenis or "sewaktu",
        alamat=" ".join((alamat or "").split()),
    )


class JadwalForm(forms.ModelForm):
    """Form buat/ubah Jadwal UJK langsung dari antarmuka Portal oleh Admin LSP."""
    tuk_baru = forms.CharField(
        label="Atau ketik nama TUK baru",
        max_length=150,
        required=False,
        widget=forms.TextInput(attrs={**W, "placeholder": "Ketik nama TUK baru (otomatis tersimpan jadi TUK LSP)"}),
    )
    tuk_baru_jenis = forms.ChoiceField(
        label="Jenis TUK baru",
        choices=TUK._meta.get_field("jenis").choices,
        initial="sewaktu",
        required=False,
        widget=forms.Select(attrs=S),
    )
    tuk_baru_alamat = forms.CharField(
        label="Alamat / lokasi TUK baru (opsional)",
        max_length=250,
        required=False,
        widget=forms.TextInput(attrs={**W, "placeholder": "mis. Kec. Sijuk, Kab. Belitung"}),
    )

    class Meta:
        model = Jadwal
        fields = ["skema", "tuk", "mulai", "selesai", "kuota", "status", "asesor", "catatan", "publik"]
        labels = {
            "skema": "Skema sertifikasi",
            "tuk": "Tempat Uji Kompetensi (TUK)",
            "mulai": "Tanggal mulai",
            "selesai": "Tanggal selesai",
            "kuota": "Kuota peserta",
            "status": "Status pendaftaran",
            "asesor": "Asesor yang ditugaskan",
            "catatan": "Catatan jadwal (opsional)",
            "publik": "Tampilkan jadwal di website utama LSP",
        }
        widgets = {
            "skema": forms.Select(attrs=S),
            "tuk": forms.Select(attrs=S),
            "mulai": forms.DateInput(attrs={**W, "type": "date"}, format="%Y-%m-%d"),
            "selesai": forms.DateInput(attrs={**W, "type": "date"}, format="%Y-%m-%d"),
            "kuota": forms.NumberInput(attrs={**W, "min": 1, "max": 200}),
            "status": forms.Select(attrs=S),
            "asesor": forms.CheckboxSelectMultiple(),
            "catatan": forms.TextInput(attrs={**W, "placeholder": "mis. Batch 1 PBK Angkatan I 2026"}),
        }

    def __init__(self, *a, **kw):
        super().__init__(*a, **kw)
        aktif = Skema.objects.filter(aktif=True)
        if self.instance.pk and self.instance.skema_id:
            aktif = Skema.objects.filter(pk=self.instance.skema_id) | aktif
        self.fields["skema"].queryset = aktif.distinct().order_by("urutan", "nama")
        self.fields["tuk"].queryset = TUK.objects.order_by("nama")
        self.fields["tuk"].required = False
        self.fields["asesor"].queryset = (ProfilAsesor.objects.filter(user__is_active=True)
                                          .select_related("user").order_by("user__first_name", "user__last_name", "user__email"))
        self.fields["tuk"].empty_label = "— Pilih TUK terdaftar / atau ketik TUK baru —"

    def clean(self):
        cd = super().clean()
        m, s = cd.get("mulai"), cd.get("selesai")
        if m and s and s < m:
            self.add_error("selesai", "Tanggal selesai tidak boleh lebih awal dari tanggal mulai.")
        cd["tuk_baru"] = " ".join((cd.get("tuk_baru") or "").split())
        cd["tuk_baru_alamat"] = " ".join((cd.get("tuk_baru_alamat") or "").split())
        return cd

    def save(self, commit=True):
        obj = super().save(commit=False)
        tuk_obj = _ambil_atau_buat_tuk(
            self.cleaned_data.get("tuk_baru"),
            self.cleaned_data.get("tuk_baru_jenis"),
            self.cleaned_data.get("tuk_baru_alamat"),
        )
        if tuk_obj:
            obj.tuk = tuk_obj
        if commit:
            obj.save()
            self.save_m2m()
        return obj


class ProfilForm(forms.ModelForm):
    setuju = forms.BooleanField(
        label="Saya menyetujui LSP P2 BPVP Belitung memproses data pribadi saya untuk keperluan sertifikasi kompetensi "
              "sesuai UU Pelindungan Data Pribadi.", required=True)

    class Meta:
        model = ProfilAsesi
        fields = ["nama_lengkap", "nik", "tempat_lahir", "tanggal_lahir", "jenis_kelamin", "kebangsaan", "alamat",
                  "kode_pos", "telp_rumah", "telp_kantor", "telepon", "pendidikan",
                  "institusi", "jabatan", "alamat_kantor", "kode_pos_kantor", "telp_instansi", "fax_instansi", "email_instansi"]
        labels = {"nik": "No. KTP/NIK", "telepon": "No. HP", "pendidikan": "Kualifikasi pendidikan", "alamat": "Alamat rumah"}
        widgets = {"tanggal_lahir": forms.DateInput(attrs={**W, "type": "date"}), "jenis_kelamin": forms.Select(attrs=S),
                   "alamat": forms.Textarea(attrs={**W, "rows": 2}), "nik": forms.TextInput(attrs={**W, "inputmode": "numeric"})}

    PEKERJAAN = ("institusi", "jabatan", "alamat_kantor", "kode_pos_kantor", "telp_instansi", "fax_instansi", "email_instansi")

    def __init__(self, *a, **kw):
        super().__init__(*a, **kw)
        for n, f in self.fields.items():
            if n != "setuju" and "class" not in f.widget.attrs:
                f.widget.attrs.update(W)

    def pribadi(self):
        return [self[n] for n in self.fields if n not in self.PEKERJAAN and n != "setuju"]

    def pekerjaan(self):
        return [self[n] for n in self.PEKERJAAN]

    def clean_nik(self):
        nik = self.cleaned_data["nik"].strip()
        if not (nik.isdigit() and len(nik) == 16):
            raise forms.ValidationError("NIK harus 16 digit angka.")
        return nik

    def clean_telepon(self):
        t = self.cleaned_data["telepon"].replace(" ", "").replace("-", "")
        if not t.lstrip("+").isdigit() or len(t) < 9:
            raise forms.ValidationError("Nomor telepon tidak valid.")
        return t

    def save(self, commit=True):
        obj = super().save(commit=False)
        obj.setuju_data = obj.setuju_data or timezone.now()
        if commit:
            obj.save()
        return obj


class DokumenForm(forms.ModelForm):
    class Meta:
        model = Dokumen
        fields = ["jenis", "berkas"]
        widgets = {"jenis": forms.Select(attrs=S), "berkas": forms.ClearableFileInput(attrs={**W, "accept": ".jpg,.jpeg,.png,.pdf"})}

    def clean_berkas(self):
        f = self.cleaned_data["berkas"]
        if f.size > settings.MAX_UPLOAD_MB * 1024 * 1024:
            raise forms.ValidationError(f"Ukuran berkas maksimal {settings.MAX_UPLOAD_MB} MB.")
        ext = f.name.rsplit(".", 1)[-1].lower()
        head = f.read(8)
        f.seek(0)
        if ext == "pdf" and head.startswith(b"%PDF"):
            return f
        if ext in ("jpg", "jpeg", "png"):
            from PIL import Image
            try:
                Image.open(f).verify()
                f.seek(0)
                return f
            except Exception:
                pass
        raise forms.ValidationError("Hanya berkas JPG, PNG, atau PDF yang valid.")


class PendaftaranForm(forms.ModelForm):
    """FR.APL.01 bagian 2 & 3: tujuan asesmen + bukti persyaratan (pemohon menyatakan ada & menautkan dokumen)."""

    class Meta:
        model = Pendaftaran
        fields = ["tujuan", "asal_pelatihan"]
        widgets = {"tujuan": forms.Select(attrs=S), "asal_pelatihan": forms.TextInput(
            attrs={**W, "placeholder": "mis. Pelatihan Desainer Grafis Muda BPVP Belitung 2026"})}

    def __init__(self, *a, skema=None, asesi=None, jadwal=None, **kw):
        super().__init__(*a, **kw)
        self.jadwal = jadwal
        self._token_obj = None
        if not self.instance.pk and jadwal is not None:
            self.fields["token"] = forms.CharField(
                label="Token Pendaftaran",
                max_length=24,
                required=True,
                widget=forms.TextInput(attrs={
                    **W,
                    "placeholder": "Masukkan 8 karakter kode token dari Admin LSP",
                    "autocomplete": "off",
                    "style": "text-transform:uppercase;letter-spacing:0.1em;font-weight:700",
                }),
                help_text="Kode token unik sekali pakai untuk jadwal ini, diperoleh dari Admin LSP.",
            )
        self.syarat = list(skema.persyaratan.all()) if skema else []
        lama = {x.persyaratan_id: x for x in self.instance.persyaratan.all()} if self.instance.pk else {}
        dok = [("", "— pilih dokumen yang sudah diunggah —")] + [
            (d.pk, f"{d.get_jenis_display()} · {d.nama_asli[:40]}") for d in (asesi.dokumen.all() if asesi else [])]
        for x in self.syarat:
            l = lama.get(x.id)
            self.fields[f"ada_{x.id}"] = forms.BooleanField(required=False, label=x.teks, initial=l.ada if l else False)
            self.fields[f"dok_{x.id}"] = forms.TypedChoiceField(choices=dok, required=False, coerce=int, empty_value=None,
                                                               initial=l.dokumen_id if l else None,
                                                               widget=forms.Select(attrs={"class": "form-select form-select-sm"}))

    def clean_token(self):
        kode = re.sub(r"[\s-]+", "", (self.cleaned_data.get("token") or "")).upper()
        if not kode or not self.jadwal:
            raise forms.ValidationError("Token pendaftaran wajib diisi.")
        tok = TokenPendaftaran.objects.filter(jadwal=self.jadwal, kode=kode).first()
        if not tok:
            raise forms.ValidationError("Token pendaftaran tidak valid untuk jadwal ini. Hubungi Admin LSP.")
        if tok.pendaftaran_id is not None:
            raise forms.ValidationError("Token pendaftaran ini sudah digunakan. Gunakan token lain dari Admin LSP.")
        self._token_obj = tok
        return kode

    def baris_syarat(self):
        return [(x, self[f"ada_{x.id}"], self[f"dok_{x.id}"]) for x in self.syarat]

    def save(self, commit=True):
        p = super().save(commit=commit)
        if commit:
            self.simpan_syarat(p)
        return p

    def simpan_syarat(self, p):
        ids = set(p.asesi.dokumen.values_list("pk", flat=True))
        for x in self.syarat:
            d = self.cleaned_data.get(f"dok_{x.id}")
            PenilaianPersyaratan.objects.update_or_create(pendaftaran=p, persyaratan=x, defaults={
                "ada": bool(self.cleaned_data.get(f"ada_{x.id}")), "dokumen_id": d if d in ids else None})


BARU = "baru"


def label_dokumen(d):
    return f"{d.get_jenis_display()}: {d.nama_asli}"


class APL02Form(forms.Form):
    """FR.APL.02: per ELEMEN (dengan KUK) bila data MUK skema tersedia; unit tanpa elemen dinilai per unit.
    Setiap penilaian K wajib menunjuk berkas bukti yang sudah diunggah asesi (atau berkas baru di halaman ini)."""
    pernyataan = forms.BooleanField(required=False, label="Dengan ini saya menyatakan bahwa data pada FR.APL.01 dan "
                                    "penilaian diri pada FR.APL.02 ini saya isi dengan sebenar-benarnya.")
    sertifikat = forms.FileField(required=False, label="Sertifikat / surat keterangan lulus pelatihan (PDF/JPG/PNG, maks. 5 MB)",
                                 widget=forms.ClearableFileInput(attrs={**W, "accept": ".pdf,.jpg,.jpeg,.png"}))

    def clean_sertifikat(self):
        f = self.cleaned_data.get("sertifikat")
        return _cek_berkas(f) if f else None

    def _pasang(self, kunci_k, kunci_b, lama, label=None):
        self.fields[kunci_k] = forms.ChoiceField(label=label or "", required=False, choices=(("1", "K"), ("0", "BK")), widget=forms.RadioSelect,
                                                 initial=("1" if lama.kompeten else "0") if lama else None)
        self.fields[kunci_b] = forms.ChoiceField(required=False, choices=self.pilihan_dok,
                                                 initial=str(lama.dokumen_id) if lama and lama.dokumen_id else "",
                                                 widget=forms.Select(attrs={"class": "form-select form-select-sm bukti"}))
        self.pasangan.append((kunci_k, kunci_b))

    def __init__(self, *args, pendaftaran=None, **kw):
        super().__init__(*args, **kw)
        self.pendaftaran = pendaftaran
        self.dok = {str(d.pk): d for d in pendaftaran.asesi.dokumen.exclude(status="tolak")}
        self.pilihan_dok = ([("", "— pilih berkas bukti —")] + [(k, label_dokumen(d)) for k, d in self.dok.items()]
                            + [(BARU, "Sertifikat yang diunggah di atas (baru)")])
        self.pasangan = []
        self.per_elemen = pendaftaran.per_elemen
        self.units = []
        lama_u = {a.unit_id: a for a in pendaftaran.apl02.all()}
        if self.per_elemen:
            lama_e = {a.elemen_id: a for a in pendaftaran.apl02_elemen.all()}
            for u in pendaftaran.jadwal.skema.unit.prefetch_related("elemen"):
                if not u.elemen.all():          # unit belum punya data elemen MUK → dinilai per unit
                    self._pasang(f"k_{u.id}", f"b_{u.id}", lama_u.get(u.id))
                    self.units.append((u, [], self[f"k_{u.id}"], self[f"b_{u.id}"]))
                    continue
                rows = []
                for e in u.elemen.all():
                    self._pasang(f"e_{e.id}", f"eb_{e.id}", lama_e.get(e.id))
                    rows.append((e, self[f"e_{e.id}"], self[f"eb_{e.id}"]))
                self.units.append((u, rows, None, None))
            return
        for u in pendaftaran.jadwal.skema.unit.all():
            self._pasang(f"k_{u.id}", f"b_{u.id}", lama_u.get(u.id), label=f"{u.kode} — {u.judul}")

    def clean(self):
        data = super().clean()
        perlu_baru = False
        ajukan = "ajukan" in self.data
        for k, b in self.pasangan:
            if ajukan and not data.get(k):
                self.add_error(k, "Pilih K atau BK.")
            if data.get(k) == "1" and not data.get(b):
                self.add_error(b, "Pilih berkas bukti untuk penilaian K.")
            if data.get(b) == BARU:
                perlu_baru = True
        if perlu_baru and not data.get("sertifikat"):
            self.add_error("sertifikat", "Anda memilih 'sertifikat yang diunggah di atas' — unggah berkasnya di sini.")
        return data

    def _bukti(self, kunci, dok_baru):
        v = self.cleaned_data.get(kunci) or ""
        d = dok_baru if v == BARU else self.dok.get(v)
        return d, (label_dokumen(d) if d else "")

    def save(self, dok_baru=None):
        p = self.pendaftaran
        for u, rows, kf, _bf in (self.units if self.per_elemen else [(u, [], True, None) for u in p.jadwal.skema.unit.all()]):
            if kf is not None:
                if not self.cleaned_data.get(f"k_{u.id}"):
                    continue
                d, teks = self._bukti(f"b_{u.id}", dok_baru)
                APL02.objects.update_or_create(pendaftaran=p, unit=u, defaults={
                    "kompeten": self.cleaned_data[f"k_{u.id}"] == "1", "bukti": teks[:300], "dokumen": d})
                continue
            hasil = []
            for e, _f, _b in rows:
                if not self.cleaned_data.get(f"e_{e.id}"):
                    continue
                k = self.cleaned_data[f"e_{e.id}"] == "1"
                d, teks = self._bukti(f"eb_{e.id}", dok_baru)
                APL02Elemen.objects.update_or_create(pendaftaran=p, elemen=e, defaults={"kompeten": k, "bukti": teks[:300], "dokumen": d})
                hasil.append((k, teks))
            if len(hasil) == len(rows):                                          # ringkasan per unit bila lengkap
                APL02.objects.update_or_create(pendaftaran=p, unit=u, defaults={
                    "kompeten": all(k for k, _ in hasil), "bukti": "; ".join(dict.fromkeys(t for _, t in hasil if t))[:300]})


def _atur_pilihan_asesor(field, jadwal=None):
    """Tampilkan seluruh asesor aktif, urut prioritas: Jadwal -> Skema -> lainnya."""
    qs = ProfilAsesor.objects.filter(user__is_active=True).select_related("user")
    if jadwal is None:
        field.queryset = qs.order_by("user__first_name", "user__last_name", "user__email")
        return
    j_ids = set(jadwal.asesor.values_list("pk", flat=True))
    s_ids = set(ProfilAsesor.objects.filter(skema=jadwal.skema_id).values_list("pk", flat=True))
    field.queryset = qs.annotate(
        _prio=Case(
            When(pk__in=j_ids, then=Value(0)),
            When(pk__in=s_ids, then=Value(1)),
            default=Value(2),
            output_field=IntegerField(),
        )
    ).order_by("_prio", "user__first_name", "user__last_name", "user__email")
    field.empty_label = "— Pilih asesor penguji —"

    def label_asesor(obj):
        if obj.pk in j_ids:
            return f"{obj} — Ditugaskan di Jadwal"
        if obj.pk in s_ids:
            return f"{obj} — Sesuai Skema"
        return str(obj)

    field.label_from_instance = label_asesor


class VerifikasiForm(forms.ModelForm):
    """Verifikasi 1 oleh Admin LSP (FR.APL.01): kelayakan administrasi, rekomendasi, nama admin, dan asesor."""

    class Meta:
        model = Pendaftaran
        fields = ["status", "rekomendasi_lsp", "nama_admin_apl01", "no_reg_admin_apl01", "asesor", "catatan_admin"]
        labels = {
            "status": "Status pendaftaran",
            "rekomendasi_lsp": "Rekomendasi Admin LSP (FR.APL.01)",
            "nama_admin_apl01": "Nama Admin LSP yang memeriksa (tampil di PDF)",
            "no_reg_admin_apl01": "No. Reg / NIP Admin LSP (opsional, tampil di PDF)",
            "asesor": "Asesor penguji yang ditugaskan",
            "catatan_admin": "Catatan Admin LSP",
        }
        widgets = {
            "status": forms.Select(attrs=S),
            "rekomendasi_lsp": forms.Select(attrs=S),
            "nama_admin_apl01": forms.TextInput(attrs={**W, "placeholder": "Ketik nama lengkap Admin LSP (tampil di PDF FR.APL.01)"}),
            "no_reg_admin_apl01": forms.TextInput(attrs={**W, "placeholder": "mis. NIP / No. Reg Admin (opsional)"}),
            "asesor": forms.Select(attrs=S),
            "catatan_admin": forms.Textarea(attrs={**W, "rows": 3}),
        }

    def __init__(self, *a, petugas_user=None, **kw):
        super().__init__(*a, **kw)
        self.fields["status"].choices = [c for c in Pendaftaran.STATUS if c[0] in (
            "diajukan", "perbaikan", "diterima", "ditolak")]
        self.fields["rekomendasi_lsp"].required = False
        self.fields["rekomendasi_lsp"].choices = [("", "— Ikuti status pendaftaran / pilih rekomendasi —")] + list(
            Pendaftaran._meta.get_field("rekomendasi_lsp").choices
        )
        if not self.is_bound and self.instance and self.instance.pk and not self.instance.nama_admin_apl01 and petugas_user:
            self.fields["nama_admin_apl01"].initial = petugas_user.get_full_name() or ""
        jadwal = self.instance.jadwal if (self.instance and self.instance.pk) else None
        _atur_pilihan_asesor(self.fields["asesor"], jadwal)


class RekomendasiForm(forms.ModelForm):
    """Verifikasi 2 oleh Asesor Penguji (FR.APL.02): asesmen dapat / tidak dapat dilanjutkan."""

    class Meta:
        model = Pendaftaran
        fields = ["rekomendasi_apl02", "catatan_asesor"]
        labels = {
            "rekomendasi_apl02": "Rekomendasi Asesor (FR.APL.02)",
            "catatan_asesor": "Catatan Asesor Penguji",
        }
        widgets = {"rekomendasi_apl02": forms.RadioSelect, "catatan_asesor": forms.Textarea(attrs={**W, "rows": 3})}

    def __init__(self, *a, **kw):
        super().__init__(*a, **kw)
        self.fields["rekomendasi_apl02"].required = True

    def save(self, commit=True):
        obj = super().save(commit=False)
        obj.ttd_asesor_apl02 = timezone.now()
        if commit:
            obj.save()
        return obj


class AK01BaseForm(forms.ModelForm):
    """Formulir FR.AK.01 (Persetujuan Asesmen dan Kerahasiaan) — rincian bukti, jadwal, dan TUK."""
    ak01_bukti = forms.MultipleChoiceField(
        label="Bukti yang akan dikumpulkan",
        choices=Pendaftaran.AK01_BUKTI,
        required=False,
        widget=forms.CheckboxSelectMultiple(),
    )
    tuk_baru = forms.CharField(
        label="Atau ketik TUK baru (jika tidak ada di pilihan)",
        max_length=150,
        required=False,
        widget=forms.TextInput(attrs={**W, "placeholder": "Ketik nama TUK baru (otomatis disimpan ke master TUK LSP)"}),
    )
    tuk_baru_jenis = forms.ChoiceField(
        label="Jenis TUK baru",
        choices=TUK._meta.get_field("jenis").choices,
        initial="sewaktu",
        required=False,
        widget=forms.Select(attrs=S),
    )
    tuk_baru_alamat = forms.CharField(
        label="Alamat / lokasi TUK baru (opsional)",
        max_length=250,
        required=False,
        widget=forms.TextInput(attrs={**W, "placeholder": "mis. Kec. Tanjungpandan, Kab. Belitung"}),
    )

    class Meta:
        model = Pendaftaran
        fields = ["ak01_bukti", "ak01_bukti_lain", "ak01_tanggal", "ak01_waktu", "ak01_tuk"]
        labels = {
            "ak01_bukti_lain": "Keterangan bukti lainnya (bila memilih Lainnya)",
            "ak01_tanggal": "Hari / Tanggal pelaksanaan asesmen",
            "ak01_waktu": "Waktu pelaksanaan",
            "ak01_tuk": "Pilih TUK yang ada",
        }
        widgets = {
            "ak01_bukti_lain": forms.TextInput(attrs={**W, "placeholder": "Sebutkan bukti lainnya jika dicentang"}),
            "ak01_tanggal": forms.DateInput(attrs={**W, "type": "date"}, format="%Y-%m-%d"),
            "ak01_waktu": forms.TextInput(attrs={**W, "placeholder": "mis. 08.30 - 15.00 WIB"}),
            "ak01_tuk": forms.Select(attrs=S),
        }

    def __init__(self, *a, **kw):
        super().__init__(*a, **kw)
        self.fields["ak01_tuk"].queryset = TUK.objects.order_by("nama")
        self.fields["ak01_tuk"].required = False
        self.fields["ak01_tuk"].empty_label = "— Pilih TUK terdaftar / atau ketik TUK baru —"
        if not self.is_bound and self.instance and self.instance.pk:
            self.fields["ak01_bukti"].initial = self.instance.ak01_bukti or []
            if not self.instance.ak01_tanggal:
                self.fields["ak01_tanggal"].initial = self.instance.jadwal.mulai
            if not self.instance.ak01_tuk_id and self.instance.jadwal.tuk_id:
                self.fields["ak01_tuk"].initial = self.instance.jadwal.tuk_id

    def clean(self):
        cd = super().clean()
        cd["tuk_baru"] = " ".join((cd.get("tuk_baru") or "").split())
        cd["tuk_baru_alamat"] = " ".join((cd.get("tuk_baru_alamat") or "").split())
        cd["ak01_bukti"] = list(cd.get("ak01_bukti") or [])
        return cd

    def save(self, commit=True):
        obj = super().save(commit=False)
        obj.ak01_bukti = self.cleaned_data.get("ak01_bukti") or []
        tuk_obj = _ambil_atau_buat_tuk(
            self.cleaned_data.get("tuk_baru"),
            self.cleaned_data.get("tuk_baru_jenis"),
            self.cleaned_data.get("tuk_baru_alamat"),
        )
        if tuk_obj:
            obj.ak01_tuk = tuk_obj
        if commit:
            obj.save()
        return obj


class AK01AsesorForm(AK01BaseForm):
    ak01_asesor_setuju = forms.BooleanField(
        label="Saya (Asesor) menyatakan tidak akan membuka hasil pekerjaan yang saya peroleh karena penugasan saya sebagai Asesor dalam pekerjaan Asesmen kepada siapapun atau organisasi apapun selain kepada pihak yang berwenang sehubungan dengan kewajiban saya sebagai Asesor yang ditugaskan oleh LSP.",
        required=True,
    )

    class Meta(AK01BaseForm.Meta):
        fields = AK01BaseForm.Meta.fields + ["ak01_asesor_setuju"]

    def save(self, commit=True):
        obj = super().save(commit=False)
        obj.ak01_asesor_setuju = True
        obj.ak01_tgl_asesor = timezone.now()
        if commit:
            obj.save()
        return obj


class AK01AsesiForm(AK01BaseForm):
    ak01_asesi_banding = forms.BooleanField(
        label="Bahwa saya (Asesi) telah mendapatkan penjelasan terkait hak dan prosedur banding asesmen dari asesor.",
        required=True,
    )
    ak01_asesi_setuju = forms.BooleanField(
        label="Saya (Asesi) setuju mengikuti asesmen dengan pemahaman bahwa informasi yang dikumpulkan hanya digunakan untuk pengembangan profesional dan hanya dapat diakses oleh orang tertentu saja.",
        required=True,
    )

    class Meta(AK01BaseForm.Meta):
        fields = AK01BaseForm.Meta.fields + ["ak01_asesi_banding", "ak01_asesi_setuju"]

    def save(self, commit=True):
        obj = super().save(commit=False)
        obj.ak01_asesi_banding = True
        obj.ak01_asesi_setuju = True
        obj.ak01_tgl_asesi = timezone.now()
        if commit:
            obj.save()
        return obj


# ------------------------------------------------------------------ Tahap 2–3
from .models import AsesmenUnit, Aduan, BuktiAsesmen, Keputusan  # noqa: E402


def _cek_berkas(f, pdf_saja=False):
    if f.size > settings.MAX_UPLOAD_MB * 1024 * 1024:
        raise forms.ValidationError(f"Ukuran berkas maksimal {settings.MAX_UPLOAD_MB} MB.")
    ext = f.name.rsplit(".", 1)[-1].lower()
    head = f.read(8)
    f.seek(0)
    if ext == "pdf" and head.startswith(b"%PDF"):
        return f
    if not pdf_saja and ext in ("jpg", "jpeg", "png"):
        from PIL import Image
        try:
            Image.open(f).verify()
            f.seek(0)
            return f
        except Exception:
            pass
    raise forms.ValidationError("Hanya PDF" + ("" if pdf_saja else ", JPG, atau PNG") + " yang valid.")


class AsesmenForm(forms.Form):
    tanggal_asesmen = forms.DateField(widget=forms.DateInput(attrs={**W, "type": "date"}))
    rekomendasi_akhir = forms.ChoiceField(choices=(("K", "Kompeten"), ("BK", "Belum kompeten")), widget=forms.RadioSelect)
    umpan_balik = forms.CharField(required=False, widget=forms.Textarea(attrs={**W, "rows": 3}))
    pernyataan = forms.BooleanField(label="Saya menyatakan asesmen dilaksanakan sesuai skema, prinsip asesmen (valid, "
                                          "reliabel, fleksibel, adil) dan aturan bukti (valid, asli, terkini, memadai).")

    def __init__(self, *a, pendaftaran=None, **kw):
        super().__init__(*a, **kw)
        self.pendaftaran = pendaftaran
        lama = {x.unit_id: x for x in pendaftaran.asesmen.all()}
        for u in pendaftaran.jadwal.skema.unit.all():
            x = lama.get(u.id)
            self.fields[f"m_{u.id}"] = forms.ChoiceField(choices=AsesmenUnit.METODE, initial=x.metode if x else "observasi",
                                                          widget=forms.Select(attrs={**S, "class": "form-select form-select-sm"}))
            self.fields[f"h_{u.id}"] = forms.ChoiceField(label=f"{u.kode} — {u.judul}", choices=(("K", "K"), ("BK", "BK")),
                                                          initial=x.hasil if x else None, widget=forms.RadioSelect)
            self.fields[f"c_{u.id}"] = forms.CharField(required=False, initial=x.catatan if x else "",
                                                        widget=forms.TextInput(attrs={**W, "class": "form-control form-control-sm",
                                                                                      "placeholder": "catatan"}))
        p = pendaftaran
        self.fields["tanggal_asesmen"].initial = p.tanggal_asesmen or p.jadwal.mulai
        self.fields["rekomendasi_akhir"].initial = p.rekomendasi_akhir or None
        self.fields["umpan_balik"].initial = p.umpan_balik

    def baris(self):
        return [(u, self[f"m_{u.id}"], self[f"h_{u.id}"], self[f"c_{u.id}"]) for u in self.pendaftaran.jadwal.skema.unit.all()]

    def clean(self):
        data = super().clean()
        units = list(self.pendaftaran.jadwal.skema.unit.all())
        ada_bk = any(data.get(f"h_{u.id}") == "BK" for u in units)
        if data.get("rekomendasi_akhir") == "K" and ada_bk:
            raise forms.ValidationError("Rekomendasi akhir tidak boleh Kompeten bila ada unit Belum Kompeten.")
        return data

    def save(self, user):
        p = self.pendaftaran
        for u in p.jadwal.skema.unit.all():
            AsesmenUnit.objects.update_or_create(pendaftaran=p, unit=u, defaults={
                "metode": self.cleaned_data[f"m_{u.id}"], "hasil": self.cleaned_data[f"h_{u.id}"],
                "catatan": self.cleaned_data.get(f"c_{u.id}", "")})
        p.tanggal_asesmen = self.cleaned_data["tanggal_asesmen"]
        p.rekomendasi_akhir = self.cleaned_data["rekomendasi_akhir"]
        p.umpan_balik = self.cleaned_data["umpan_balik"]
        p.pernyataan_asesor = timezone.now()
        p.status = "asesmen"
        p.save()


class BuktiForm(forms.ModelForm):
    class Meta:
        model = BuktiAsesmen
        fields = ["keterangan", "berkas"]
        widgets = {"keterangan": forms.TextInput(attrs={**W, "placeholder": "mis. FR.IA.01 ceklis observasi (scan)"}),
                   "berkas": forms.ClearableFileInput(attrs=W)}

    def clean_berkas(self):
        return _cek_berkas(self.cleaned_data["berkas"])


class KeputusanForm(forms.ModelForm):
    class Meta:
        model = Keputusan
        fields = ["hasil", "tanggal", "no_sertifikat", "berkas_sertifikat", "catatan"]
        widgets = {"hasil": forms.Select(attrs=S), "tanggal": forms.DateInput(attrs={**W, "type": "date"}),
                   "no_sertifikat": forms.TextInput(attrs=W), "berkas_sertifikat": forms.ClearableFileInput(attrs=W),
                   "catatan": forms.Textarea(attrs={**W, "rows": 2})}

    def clean_berkas_sertifikat(self):
        f = self.cleaned_data.get("berkas_sertifikat")
        return _cek_berkas(f, pdf_saja=True) if f and hasattr(f, "size") and not getattr(f, "_committed", False) else f


class AduanForm(forms.ModelForm):
    class Meta:
        model = Aduan
        fields = ["jenis", "pendaftaran", "isi"]
        widgets = {"jenis": forms.Select(attrs=S), "pendaftaran": forms.Select(attrs=S),
                   "isi": forms.Textarea(attrs={**W, "rows": 4})}

    def __init__(self, *a, user=None, **kw):
        super().__init__(*a, **kw)
        from .models import Pendaftaran
        self.fields["pendaftaran"].queryset = Pendaftaran.objects.filter(asesi__user=user).exclude(status="draft")
        self.fields["pendaftaran"].required = False

    def clean(self):
        data = super().clean()
        if data.get("jenis") == "banding" and not (data.get("pendaftaran") and hasattr(data["pendaftaran"], "keputusan")):
            raise forms.ValidationError("Banding hanya untuk pendaftaran yang sudah memiliki keputusan sertifikasi.")
        return data


class TanggapanForm(forms.ModelForm):
    class Meta:
        model = Aduan
        fields = ["status", "tanggapan"]
        widgets = {"status": forms.Select(attrs=S), "tanggapan": forms.Textarea(attrs={**W, "rows": 4})}


class TUKForm(forms.ModelForm):
    class Meta:
        model = TUK
        fields = ["nama", "jenis", "alamat"]
        widgets = {"nama": forms.TextInput(attrs=W), "jenis": forms.Select(attrs=S),
                   "alamat": forms.TextInput(attrs={**W, "placeholder": "mis. Desa Keciput, Kec. Sijuk, Kab. Belitung"})}


class SkemaForm(forms.ModelForm):
    JENIS = (("Okupasi", "Okupasi"), ("Klaster", "Klaster"), ("KKNI", "KKNI"))
    jenis = forms.ChoiceField(choices=JENIS, widget=forms.Select(attrs=S))

    class Meta:
        model = Skema
        fields = ["nama", "jenis", "nomor", "dasar", "urutan", "aktif"]
        widgets = {
            "nama": forms.TextInput(attrs=W),
            "nomor": forms.TextInput(attrs={**W, "placeholder": "mis. SKM-01/LSP/2026 (opsional)"}),
            "dasar": forms.TextInput(attrs=W),
            "urutan": forms.NumberInput(attrs={**W, "min": 0}),
        }


class UnitForm(forms.ModelForm):
    class Meta:
        model = Unit
        fields = ["urutan", "kode", "judul", "standar"]
        widgets = {
            "urutan": forms.NumberInput(attrs={**W, "min": 1}),
            "kode": forms.TextInput(attrs={**W, "placeholder": "mis. F.43RAC01.001.1"}),
            "judul": forms.TextInput(attrs=W),
            "standar": forms.TextInput(attrs={**W, "placeholder": "mis. SKKNI Nomor 41 Tahun 2019"}),
        }


class ElemenForm(forms.ModelForm):
    class Meta:
        model = Elemen
        fields = ["urutan", "judul", "kuk"]
        labels = {"kuk": "Kriteria Unjuk Kerja (1 KUK per baris)"}
        widgets = {
            "urutan": forms.NumberInput(attrs={**W, "min": 1}),
            "judul": forms.TextInput(attrs=W),
            "kuk": forms.Textarea(attrs={**W, "rows": 5, "placeholder": "Masukkan satu KUK tiap baris"}),
        }


class PersyaratanForm(forms.ModelForm):
    class Meta:
        model = Persyaratan
        fields = ["jenis", "urutan", "teks"]
        widgets = {
            "jenis": forms.Select(attrs=S),
            "urutan": forms.NumberInput(attrs={**W, "min": 1}),
            "teks": forms.Textarea(attrs={**W, "rows": 2}),
        }


class AdminPendaftaranForm(forms.ModelForm):
    """Tambah / ubah Pendaftaran langsung oleh Admin LSP tanpa token."""

    class Meta:
        model = Pendaftaran
        fields = ["asesi", "jadwal", "tujuan", "asal_pelatihan", "status", "asesor", "catatan_admin"]
        widgets = {
            "asesi": forms.Select(attrs=S),
            "jadwal": forms.Select(attrs=S),
            "tujuan": forms.Select(attrs=S),
            "asal_pelatihan": forms.TextInput(attrs=W),
            "status": forms.Select(attrs=S),
            "asesor": forms.Select(attrs=S),
            "catatan_admin": forms.Textarea(attrs={**W, "rows": 3}),
        }

    def __init__(self, *a, **kw):
        super().__init__(*a, **kw)
        self.fields["asesi"].queryset = ProfilAsesi.objects.select_related("user").order_by("nama_lengkap")
        self.fields["jadwal"].queryset = Jadwal.objects.select_related("skema").order_by("-mulai")
        _atur_pilihan_asesor(self.fields["asesor"], self.instance.jadwal if (self.instance and self.instance.pk) else None)
        self.fields["asesor"].required = False

    def clean(self):
        cd = super().clean()
        asesi, jadwal = cd.get("asesi"), cd.get("jadwal")
        if asesi and jadwal:
            dup = Pendaftaran.objects.filter(asesi=asesi, jadwal=jadwal)
            if self.instance.pk:
                dup = dup.exclude(pk=self.instance.pk)
            if dup.exists():
                raise forms.ValidationError("Asesi tersebut sudah terdaftar pada jadwal yang dipilih.")
        return cd


class AdminAduanForm(forms.ModelForm):
    class Meta:
        model = Aduan
        fields = ["pengaju", "jenis", "pendaftaran", "isi", "status", "tanggapan"]
        widgets = {
            "pengaju": forms.Select(attrs=S),
            "jenis": forms.Select(attrs=S),
            "pendaftaran": forms.Select(attrs=S),
            "isi": forms.Textarea(attrs={**W, "rows": 4}),
            "status": forms.Select(attrs=S),
            "tanggapan": forms.Textarea(attrs={**W, "rows": 3}),
        }

    def __init__(self, *a, **kw):
        super().__init__(*a, **kw)
        User = get_user_model()
        self.fields["pengaju"].queryset = User.objects.filter(is_active=True).order_by("email")
        self.fields["pendaftaran"].queryset = Pendaftaran.objects.select_related("asesi", "jadwal__skema").order_by("-dibuat")
        self.fields["pendaftaran"].required = False


class AsesorForm(forms.Form):
    """Tambah / ubah data lengkap Asesor Kompetensi oleh Admin LSP."""
    nama_lengkap = forms.CharField(label="Nama lengkap asesor", max_length=150, widget=forms.TextInput(attrs=W))
    email = forms.EmailField(label="Email Google (opsional bila belum diketahui)", required=False, widget=forms.EmailInput(attrs=W))
    no_met = forms.CharField(label="No. registrasi (MET)", max_length=60, required=False,
                             widget=forms.TextInput(attrs={**W, "placeholder": "mis. MET.000.004579 2023"}))
    berlaku_sampai = forms.DateField(label="Sertifikat asesor berlaku sampai", required=False,
                                     widget=forms.DateInput(attrs={**W, "type": "date"}, format="%Y-%m-%d"))
    skema = forms.ModelMultipleChoiceField(
        label="Skema kompetensi yang dikuasai",
        queryset=Skema.objects.none(),
        required=False,
        widget=forms.CheckboxSelectMultiple(),
    )

    def __init__(self, *a, prof=None, **kw):
        self.prof = prof
        super().__init__(*a, **kw)
        self.fields["skema"].queryset = Skema.objects.filter(aktif=True).order_by("urutan", "nama")
        if prof and not self.is_bound:
            self.fields["nama_lengkap"].initial = prof.user.get_full_name() or ""
            self.fields["email"].initial = prof.user.email or ""
            self.fields["no_met"].initial = prof.no_met
            self.fields["berlaku_sampai"].initial = prof.berlaku_sampai
            self.fields["skema"].initial = list(prof.skema.values_list("pk", flat=True))

    def clean_email(self):
        email = (self.cleaned_data.get("email") or "").strip().lower()
        if not email:
            return ""
        validate_email(email)
        User = get_user_model()
        qs = User.objects.filter(email__iexact=email)
        if self.prof:
            qs = qs.exclude(pk=self.prof.user_id)
        if qs.exists():
            raise forms.ValidationError("Email sudah dipakai akun lain. Gunakan 'Tautkan akun' jika akun didaftarkan sendiri oleh asesor.")
        return email


def _cek_akun_unik(username="", email="", exclude_user_id=None):
    """Validasi keunikan username dan email di tabel User."""
    User = get_user_model()
    u_qs = User.objects.filter(username__iexact=username) if username else User.objects.none()
    e_qs = User.objects.filter(email__iexact=email) if email else User.objects.none()
    if exclude_user_id:
        u_qs = u_qs.exclude(pk=exclude_user_id)
        e_qs = e_qs.exclude(pk=exclude_user_id)
    if u_qs.exists():
        return "username", "Username sudah digunakan akun lain."
    if e_qs.exists():
        return "email", "Email sudah digunakan akun lain."
    return None, None


class AdminAsesiBuatForm(ProfilForm):
    """Buat akun Asesi + ProfilAsesi baru langsung oleh Admin LSP."""
    username = forms.CharField(
        label="Username login (opsional, bila kosong pakai email)", max_length=150, required=False,
        widget=forms.TextInput(attrs={**W, "placeholder": "mis. budi.santoso"}),
    )
    email = forms.EmailField(
        label="Email akun asesi (opsional bila pakai username)", required=False,
        widget=forms.EmailInput(attrs={**W, "placeholder": "mis. asesi@gmail.com"}),
    )
    password = forms.CharField(
        label="Kata sandi awal (min. 6 karakter)", min_length=6,
        widget=forms.PasswordInput(attrs={**W, "placeholder": "Kata sandi untuk masuk portal"}),
    )

    class Meta(ProfilForm.Meta):
        pass

    def __init__(self, *a, **kw):
        super().__init__(*a, **kw)
        self.fields["setuju"].required = False
        self.fields["setuju"].initial = True
        self.order_fields(["username", "email", "password"] + [n for n in self.fields if n not in ("username", "email", "password")])

    def clean(self):
        cd = super().clean()
        uname = (cd.get("username") or "").strip()
        email = (cd.get("email") or "").strip().lower()
        if not uname and not email:
            raise forms.ValidationError("Isi minimal username atau email untuk akun login asesi.")
        uname = uname or email
        cd["username"], cd["email"] = uname, email
        fld, msg = _cek_akun_unik(uname, email)
        if fld:
            self.add_error(fld, msg)
        return cd


class StafAkunForm(forms.Form):
    """Tambah / ubah akun Staf LSP (Admin LSP, Manajer Sertifikasi, Pimpinan LSP)."""
    PERAN = (
        ("admin", "Admin LSP (akses penuh + Kelola & Verifikasi)"),
        ("manajer", "Manajer Sertifikasi (Keputusan & Laporan)"),
        ("pimpinan", "Pimpinan LSP (Monitoring & Laporan)"),
    )
    username = forms.CharField(label="Username login", max_length=150, widget=forms.TextInput(attrs=W))
    email = forms.EmailField(label="Email (opsional)", required=False, widget=forms.EmailInput(attrs=W))
    nama_lengkap = forms.CharField(label="Nama lengkap", max_length=150, widget=forms.TextInput(attrs=W))
    peran = forms.ChoiceField(label="Peran staf LSP", choices=PERAN, widget=forms.Select(attrs=S))
    no_reg = forms.CharField(label="No. Reg / NIP Petugas (opsional)", max_length=60, required=False, widget=forms.TextInput(attrs=W))
    password = forms.CharField(
        label="Kata sandi (kosongkan jika tidak ingin diubah)", min_length=6, required=False,
        widget=forms.PasswordInput(attrs={**W, "placeholder": "Min. 6 karakter"}),
    )
    aktif = forms.BooleanField(label="Akun aktif dapat masuk ke portal", required=False, initial=True)

    def __init__(self, *a, user_obj=None, **kw):
        self.user_obj = user_obj
        super().__init__(*a, **kw)
        if not user_obj:
            self.fields["password"].required = True
            self.fields["password"].label = "Kata sandi (wajib min. 6 karakter)"
        if user_obj and not self.is_bound:
            self.fields["username"].initial = user_obj.username
            self.fields["email"].initial = user_obj.email
            self.fields["nama_lengkap"].initial = user_obj.get_full_name() or ""
            g = user_obj.groups.filter(name__in=("admin", "manajer", "pimpinan")).values_list("name", flat=True).first()
            self.fields["peran"].initial = g or "admin"
            self.fields["no_reg"].initial = user_obj.petugas.no_reg if hasattr(user_obj, "petugas") else ""
            self.fields["aktif"].initial = user_obj.is_active

    def clean(self):
        cd = super().clean()
        uname = (cd.get("username") or "").strip()
        email = (cd.get("email") or "").strip().lower()
        cd["username"], cd["email"] = uname, email
        fld, msg = _cek_akun_unik(uname, email, exclude_user_id=self.user_obj.pk if self.user_obj else None)
        if fld:
            self.add_error(fld, msg)
        return cd


class AK03Form(forms.Form):
    """Formulir FR.AK.03 (Umpan Balik dan Catatan Asesmen oleh Asesi)."""
    catatan = forms.CharField(
        label="Catatan / komentar lainnya",
        required=False,
        widget=forms.Textarea(attrs={**W, "rows": 3, "placeholder": "Tuliskan masukan atau catatan tambahan terkait pelaksanaan asesmen..."}),
    )

    def __init__(self, *args, pendaftaran, **kwargs):
        super().__init__(*args, **kwargs)
        self.pendaftaran = pendaftaran
        simpan = pendaftaran.ak03_jawaban or {}
        self.komponen = []
        for kode, teks in Pendaftaran.AK03_KOMPONEN:
            fn = f"j_{kode}"
            cn = f"c_{kode}"
            item = simpan.get(kode) if isinstance(simpan.get(kode), dict) else {}
            self.fields[fn] = forms.ChoiceField(
                choices=(("ya", "Ya"), ("tidak", "Tidak")),
                widget=forms.RadioSelect,
                required=True,
                initial=item.get("hasil", "ya"),
                label=teks,
            )
            self.fields[cn] = forms.CharField(
                required=False,
                initial=item.get("catatan", ""),
                widget=forms.TextInput(attrs={**W, "class": "form-control form-control-sm", "placeholder": "Catatan (opsional)"}),
            )
            self.komponen.append((kode, teks, self[fn], self[cn]))
        if not self.is_bound:
            self.fields["catatan"].initial = pendaftaran.ak03_catatan

    def save(self):
        data = {}
        for kode, _ in Pendaftaran.AK03_KOMPONEN:
            data[kode] = {
                "hasil": self.cleaned_data.get(f"j_{kode}", "ya"),
                "catatan": self.cleaned_data.get(f"c_{kode}", "").strip(),
            }
        self.pendaftaran.ak03_jawaban = data
        self.pendaftaran.ak03_catatan = self.cleaned_data.get("catatan", "").strip()
        self.pendaftaran.ak03_diisi = timezone.now()
        self.pendaftaran.save(update_fields=["ak03_jawaban", "ak03_catatan", "ak03_diisi"])
        return self.pendaftaran


class AK05Form(forms.ModelForm):
    """Formulir FR.AK.05 (Laporan Asesmen & Nomor Surat Tugas Asesor per Jadwal)."""
    class Meta:
        model = Jadwal
        fields = ["surat_tugas_nomor", "ak05_aspek_negatif", "ak05_pencatatan", "ak05_saran", "ak05_catatan"]
        widgets = {
            "surat_tugas_nomor": forms.TextInput(attrs={**W, "placeholder": "Contoh: ST/012/LSP-BPVP-BLTG/XII/2026"}),
            "ak05_aspek_negatif": forms.Textarea(attrs={**W, "rows": 3, "placeholder": "Aspek positif dan/atau kendala selama pelaksanaan asesmen..."}),
            "ak05_pencatatan": forms.Textarea(attrs={**W, "rows": 2, "placeholder": "Kosongkan atau tulis 'Tidak ada' bila tidak ada penolakan hasil..."}),
            "ak05_saran": forms.Textarea(attrs={**W, "rows": 3, "placeholder": "Saran perbaikan pelaksanaan asesmen berikutnya..."}),
            "ak05_catatan": forms.Textarea(attrs={**W, "rows": 2, "placeholder": "Catatan tambahan laporan asesmen..."}),
        }
