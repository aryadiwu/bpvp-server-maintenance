from functools import wraps

from django.contrib import messages
from django.contrib.auth.decorators import login_required
from django.core.exceptions import PermissionDenied
from django.db import transaction
from django.db.models import Count, ProtectedError, Q
from django.http import FileResponse, Http404
from django.shortcuts import get_object_or_404, redirect, render
from django.urls import reverse
from django.utils import timezone

from . import notif
from .forms import (AK01AsesiForm, AK01AsesorForm, AK03Form, AK05Form, AdminAduanForm, AdminAsesiBuatForm, AdminPendaftaranForm,
                    APL02Form, AsesorForm, DokumenForm, ElemenForm, JadwalForm, PendaftaranForm,
                    PersyaratanForm, ProfilForm, RekomendasiForm, SkemaForm, StafAkunForm,
                    TUKForm, UnitForm, VerifikasiForm)
from .models import (Dokumen, Jadwal, LogAkses, Pendaftaran, Persyaratan, Petugas,
                     ProfilAsesi, Skema, TUK, TokenPendaftaran, Unit, peran_user)

STAF = ("admin", "manajer", "pimpinan")
WAJIB = ("ktp", "foto", "pelatihan")


def peran_wajib(*izin):
    def deco(fn):
        @wraps(fn)
        @login_required
        def inner(request, *a, **kw):
            if peran_user(request.user) not in izin:
                raise PermissionDenied
            return fn(request, *a, **kw)
        return inner
    return deco


def _log(request, aksi, objek):
    LogAkses.objects.create(user=request.user, aksi=aksi, objek=str(objek)[:200])


@login_required
def beranda(request):
    p = peran_user(request.user)
    if p == "asesor":
        return redirect("asesor_beranda")
    if p in STAF:
        return redirect("staf_beranda")
    return redirect("asesi_beranda")


# ------------------------------------------------------------------ ASESI

def _profil(request):
    return ProfilAsesi.objects.filter(user=request.user).first()


@peran_wajib("asesi")
def asesi_beranda(request):
    prof = _profil(request)
    if not prof:
        messages.info(request, "Lengkapi profil Anda terlebih dahulu.")
        return redirect("asesi_profil")
    jenis_ada = set(prof.dokumen.exclude(status="tolak").values_list("jenis", flat=True))
    lanjut = request.session.get("daftar_jadwal")
    if lanjut and all(j in jenis_ada for j in WAJIB):
        del request.session["daftar_jadwal"]
        if Jadwal.objects.filter(pk=lanjut, status="buka").exists():
            messages.info(request, "Profil dan dokumen lengkap. Lanjutkan pendaftaran jadwal yang Anda pilih.")
            return redirect("asesi_daftar", lanjut)
    return render(request, "lsp/asesi_beranda.html", {
        "prof": prof, "daftar": prof.pendaftaran.select_related("jadwal__skema", "jadwal__tuk"),
        "kurang": [dict(Dokumen.JENIS)[j] for j in WAJIB if j not in jenis_ada],
        "jadwal": Jadwal.objects.filter(status="buka", mulai__gte=timezone.localdate()).select_related("skema", "tuk")[:8]})


@peran_wajib("asesi")
def asesi_profil(request):
    prof = _profil(request)
    init = {}
    if not prof:
        init["nama_lengkap"] = request.user.get_full_name()
        hp = getattr(request.user, "akun_hp", None)
        if hp:
            init["telepon"] = hp.tampil_lokal()
    form = ProfilForm(request.POST or None, instance=prof, initial=init)
    if prof:
        form.fields["setuju"].initial = True
    if request.method == "POST" and form.is_valid():
        obj = form.save(commit=False)
        obj.user = request.user
        obj.save()
        messages.success(request, "Profil tersimpan.")
        return redirect("asesi_dokumen" if not obj.dokumen.exists() else "asesi_beranda")
    return render(request, "lsp/profil.html", {"form": form})


@peran_wajib("asesi")
def asesi_dokumen(request):
    prof = _profil(request)
    if not prof:
        return redirect("asesi_profil")
    form = DokumenForm(request.POST or None, request.FILES or None)
    if request.method == "POST" and form.is_valid():
        d = form.save(commit=False)
        d.asesi, d.nama_asli = prof, request.FILES["berkas"].name[:200]
        d.save()
        messages.success(request, f"{d.get_jenis_display()} terunggah.")
        return redirect("asesi_dokumen")
    return render(request, "lsp/asesi_dokumen.html", {"form": form, "dok": prof.dokumen.all(),
                                                      "wajib": [dict(Dokumen.JENIS)[j] for j in WAJIB]})


@peran_wajib("asesi")
def asesi_daftar(request, jadwal_id):
    prof = _profil(request)
    if not prof:
        request.session["daftar_jadwal"] = jadwal_id          # dilanjutkan otomatis setelah profil & dokumen lengkap
        messages.info(request, "Lengkapi profil dan dokumen Anda dulu; setelah itu pendaftaran jadwal dilanjutkan.")
        return redirect("asesi_profil")
    jadwal = get_object_or_404(Jadwal, pk=jadwal_id, status="buka")
    ada = Pendaftaran.objects.filter(asesi=prof, jadwal=jadwal).first()
    if ada:
        return redirect("asesi_apl02", ada.pk)
    if jadwal.terisi >= jadwal.kuota:
        messages.error(request, "Kuota jadwal ini sudah penuh.")
        return redirect("asesi_beranda")
    form = PendaftaranForm(request.POST or None, skema=jadwal.skema, asesi=prof, jadwal=jadwal)
    if request.method == "POST" and form.is_valid():
        with transaction.atomic():
            tok = TokenPendaftaran.objects.select_for_update().filter(
                pk=form._token_obj.pk, jadwal=jadwal, pendaftaran__isnull=True).first()
            if not tok:
                form.add_error("token", "Token pendaftaran ini baru saja digunakan oleh pendaftar lain.")
            else:
                p = form.save(commit=False)
                p.asesi, p.jadwal = prof, jadwal
                p.save()
                form.simpan_syarat(p)
                tok.pendaftaran = p
                tok.digunakan_pada = timezone.now()
                tok.save(update_fields=["pendaftaran", "digunakan_pada"])
                messages.success(request, "APL-01 tersimpan. Lanjutkan dengan asesmen mandiri (APL-02).")
                return redirect("asesi_apl02", p.pk)
    return render(request, "lsp/apl01.html", {"form": form, "jadwal": jadwal, "prof": prof})


@peran_wajib("asesi")
def asesi_apl01(request, pk):
    p = get_object_or_404(Pendaftaran.objects.select_related("jadwal__skema"), pk=pk, asesi__user=request.user)
    if p.status not in ("draft", "perbaikan"):
        return redirect("asesi_apl02", pk)
    form = PendaftaranForm(request.POST or None, instance=p, skema=p.jadwal.skema, asesi=p.asesi)
    if request.method == "POST" and form.is_valid():
        form.save()
        messages.success(request, "APL-01 tersimpan.")
        return redirect("asesi_apl02", pk)
    return render(request, "lsp/apl01.html", {"form": form, "jadwal": p.jadwal, "prof": p.asesi, "p": p})


@peran_wajib("asesi")
def asesi_apl02(request, pk):
    p = get_object_or_404(Pendaftaran, pk=pk, asesi__user=request.user)
    if p.status not in ("draft", "perbaikan"):
        return render(request, "lsp/pendaftaran.html", {"p": p, "baca": True, **_apl02_konteks(p)})
    form = APL02Form(request.POST or None, request.FILES or None, pendaftaran=p)
    if request.method == "POST" and form.is_valid():
        f, d = form.cleaned_data.get("sertifikat"), None
        if f:
            d = Dokumen(asesi=p.asesi, jenis="pelatihan", nama_asli=f.name[:200], berkas=f)
            d.save()
        form.save(dok_baru=d)
        if "ajukan" in request.POST:
            if not form.cleaned_data.get("pernyataan"):
                messages.error(request, "Centang pernyataan pemohon sebelum mengajukan.")
                return redirect("asesi_apl02", p.pk)
            jenis_ada = set(p.asesi.dokumen.exclude(status="tolak").values_list("jenis", flat=True))
            kurang = [dict(Dokumen.JENIS)[j] for j in WAJIB if j not in jenis_ada]
            if kurang:
                messages.error(request, "Unggah dulu: " + ", ".join(kurang) + ".")
                return redirect("asesi_apl02" if kurang == [dict(Dokumen.JENIS)["pelatihan"]] else "asesi_dokumen", *([p.pk] if kurang == [dict(Dokumen.JENIS)["pelatihan"]] else []))
            _buat_konfirmasi(p)
            return redirect("asesi_konfirmasi", p.pk)
        messages.success(request, "APL-02 tersimpan sebagai draf.")
        return redirect("asesi_apl02", p.pk)
    return render(request, "lsp/apl02.html", {"p": p, "form": form,
                                              "sertifikat": p.asesi.dokumen.filter(jenis="pelatihan").exclude(status="tolak")})


# ---- Konfirmasi pengajuan lewat pindai QR dari HP asesi (tanda tangan elektronik APL-01 & APL-02)
import secrets  # noqa: E402

from django.core import signing  # noqa: E402
from django.http import JsonResponse  # noqa: E402

KONFIRMASI_MENIT = 20


def _buat_konfirmasi(p):
    p.konfirmasi_nonce, p.konfirmasi_dibuat = secrets.token_hex(8), timezone.now()
    p.save(update_fields=["konfirmasi_nonce", "konfirmasi_dibuat"])


def _token(p):
    return signing.dumps({"p": p.pk, "n": p.konfirmasi_nonce}, salt="konfirmasi-apl")


@peran_wajib("asesi")
def asesi_konfirmasi(request, pk):
    p = get_object_or_404(Pendaftaran.objects.select_related("jadwal__skema"), pk=pk, asesi__user=request.user)
    if p.status not in ("draft", "perbaikan"):
        return redirect("asesi_beranda")
    if not p.konfirmasi_nonce or (timezone.now() - p.konfirmasi_dibuat).total_seconds() > KONFIRMASI_MENIT * 60 - 60:
        _buat_konfirmasi(p)
    url = request.build_absolute_uri(reverse("konfirmasi_hp", args=[_token(p)]))
    import qrcode
    import qrcode.image.svg
    svg = qrcode.make(url, image_factory=qrcode.image.svg.SvgPathImage, box_size=9, border=2).to_string(encoding="unicode")
    return render(request, "lsp/konfirmasi.html", {"p": p, "svg": svg, "url": url, "menit": KONFIRMASI_MENIT})


@peran_wajib("asesi")
def asesi_konfirmasi_status(request, pk):
    p = get_object_or_404(Pendaftaran, pk=pk, asesi__user=request.user)
    return JsonResponse({"selesai": p.status not in ("draft", "perbaikan")})


def konfirmasi_hp(request, token):
    """Halaman yang dibuka dari HP setelah memindai QR. Tidak perlu login; token bertanda tangan, sekali pakai, 20 menit."""
    try:
        d = signing.loads(token, salt="konfirmasi-apl", max_age=KONFIRMASI_MENIT * 60)
    except signing.SignatureExpired:
        return render(request, "lsp/konfirmasi_hp.html", {"galat": "Kode QR sudah kedaluwarsa. Buka kembali halaman konfirmasi di komputer untuk kode baru."})
    except signing.BadSignature:
        return render(request, "lsp/konfirmasi_hp.html", {"galat": "Kode QR tidak valid."})
    p = Pendaftaran.objects.select_related("asesi__user", "jadwal__skema").filter(pk=d["p"]).first()
    if not p or p.status not in ("draft", "perbaikan") or not p.konfirmasi_nonce or p.konfirmasi_nonce != d["n"]:
        selesai = bool(p and p.ttd_asesi and p.status not in ("draft", "perbaikan"))
        return render(request, "lsp/konfirmasi_hp.html", {"galat": None if selesai else "Kode QR ini sudah tidak berlaku.", "selesai": selesai})
    ctx = {"p": p, **_apl02_konteks(p), "dok": p.asesi.dokumen.all()}
    if request.method == "POST":
        if not request.POST.get("cek"):
            ctx["perlu_cek"] = True
            return render(request, "lsp/konfirmasi_hp.html", ctx)
        p.status = "diajukan"
        p.diajukan = p.ttd_asesi = timezone.now()
        p.ttd_perangkat = request.META.get("HTTP_USER_AGENT", "")[:200]
        p.konfirmasi_nonce = ""
        p.save()
        LogAkses.objects.create(user=p.asesi.user, aksi="konfirmasi_qr", objek=str(p)[:200])
        notif.admin(f"Pendaftaran baru (dikonfirmasi lewat QR): {p.asesi} — {p.jadwal}")
        notif.email(p.asesi.user.email, "Pendaftaran uji kompetensi diterima sistem",
                    f"Yth. {p.asesi.nama_lengkap},\n\nPengajuan APL-01 dan APL-02 Anda untuk skema {p.jadwal.skema} "
                    f"({p.jadwal.mulai:%d/%m/%Y}) sudah kami terima pada {timezone.localtime(p.diajukan):%d/%m/%Y %H:%M} WIB "
                    "dan menunggu verifikasi admin LSP. Anda akan menerima email saat statusnya berubah.\n\nLSP P2 BPVP Belitung")
        return render(request, "lsp/konfirmasi_hp.html", {"selesai": True})
    return render(request, "lsp/konfirmasi_hp.html", ctx)


# ------------------------------------------------------------------ ASESOR

@peran_wajib("asesor")
def asesor_beranda(request):
    prof = getattr(request.user, "asesor", None)
    jadwal = prof.jadwal.select_related("skema", "tuk").annotate(n=Count("pendaftaran")) if prof else []
    return render(request, "lsp/asesor_beranda.html", {"prof": prof, "jadwal": jadwal,
                                                       "asesi": Pendaftaran.objects.filter(asesor=prof).exclude(
                                                           status__in=("draft", "batal")).select_related("asesi", "jadwal__skema") if prof else []})


def _boleh_lihat(user, p):
    peran = peran_user(user)
    if peran in STAF:
        return True
    if peran == "asesor":
        prof = getattr(user, "asesor", None)
        return prof is not None and (p.asesor_id == prof.pk or p.jadwal.asesor.filter(pk=prof.pk).exists())
    return p.asesi.user_id == user.id


def _ambil_pendaftaran(request, pk):
    p = get_object_or_404(
        Pendaftaran.objects.select_related(
            "asesi__user", "jadwal__skema", "jadwal__tuk", "asesor__user", "admin_apl01", "ak01_tuk"
        ),
        pk=pk,
    )
    if not _boleh_lihat(request.user, p):
        raise PermissionDenied
    return p, peran_user(request.user)


@login_required
def pendaftaran_detail(request, pk):
    """Laman 1: FR.APL.01 — Data Pemohon, Bukti Kelengkapan, & Verifikasi Admin LSP."""
    p, peran = _ambil_pendaftaran(request, pk)
    _log(request, "lihat_pendaftaran", p)
    form_admin = None
    if peran == "admin" and p.status not in ("asesmen", "kompeten", "belum_kompeten"):
        form_admin = VerifikasiForm(request.POST or None, instance=p, petugas_user=request.user)
        if request.method == "POST" and form_admin.is_valid():
            lama = Pendaftaran.objects.get(pk=pk).status
            obj = form_admin.save(commit=False)
            if not obj.rekomendasi_lsp and obj.status in ("diterima", "ditolak"):
                obj.rekomendasi_lsp = "diterima" if obj.status == "diterima" else "tidak_diterima"
            obj.admin_apl01, obj.tgl_apl01 = request.user, timezone.now()
            obj.save()
            for ps in p.persyaratan.all():
                h = request.POST.get(f"ps_{ps.pk}")
                if h in ("memenuhi", "tidak_memenuhi", "tidak_ada", ""):
                    ps.hasil = h
                    ps.save(update_fields=["hasil"])
            for d in p.asesi.dokumen.all():
                st = request.POST.get(f"dok_{d.pk}")
                if st in ("sah", "tolak", "menunggu") and st != d.status:
                    d.status = st
                    d.catatan = request.POST.get(f"cat_{d.pk}", "")[:250]
                    d.save()
            if p.status != lama:
                notif.email(p.asesi.user.email, f"Status pendaftaran uji kompetensi: {p.get_status_display()}",
                            f"Yth. {p.asesi.nama_lengkap},\n\nStatus pendaftaran Anda untuk skema {p.jadwal.skema} "
                            f"({p.jadwal.mulai:%d %B %Y}) kini: {p.get_status_display()}.\n"
                            + (f"Catatan: {p.catatan_admin}\n" if p.catatan_admin else "")
                            + f"\nLihat detail: {request.build_absolute_uri(reverse('beranda'))}\n\nLSP P2 BPVP Belitung")
                if p.status == "diterima":
                    tautan = request.build_absolute_uri(reverse("pendaftaran_apl02", args=[p.pk]))
                    for a in (p.jadwal.asesor.select_related("user") if not p.asesor_id else [p.asesor]):
                        notif.email(a.user.email, f"Asesi siap ditinjau (FR.APL.02): {p.asesi.nama_lengkap}",
                                    f"Yth. {a},\n\nBerkas {p.asesi.nama_lengkap} untuk skema {p.jadwal.skema} "
                                    f"({p.jadwal.mulai:%d/%m/%Y}) telah diverifikasi admin LSP. Silakan tinjau FR.APL.02 "
                                    f"dan beri rekomendasi:\n{tautan}\n\nLSP P2 BPVP Belitung")
            messages.success(request, "Verifikasi Admin LSP (FR.APL.01) tersimpan. Lanjut ke halaman FR.APL.02.")
            return redirect("pendaftaran_apl02", pk)
    return render(request, "lsp/pendaftaran.html", {
        "p": p, "tahap": "apl01", "form": form_admin, "form_admin": form_admin,
        "peran_halaman": peran, "nama_admin_tampil": p.nama_admin_apl01 or (p.admin_apl01.get_full_name() or p.admin_apl01.email if p.admin_apl01 else ""),
    })


def _boleh_verif_asesor(user, peran, p):
    """Admin LSP dan Asesor yang ditugaskan dapat memverifikasi FR.APL.02 & FR.AK.01 sebagai asesor."""
    return not hasattr(p, "keputusan") and (peran == "admin" or (peran == "asesor" and _asesor_ditugaskan(user, p)))


@login_required
def pendaftaran_apl02(request, pk):
    """Laman 2: FR.APL.02 — Asesmen Mandiri & Verifikasi Asesor Penguji (dapat juga diisi Admin LSP)."""
    p, peran = _ambil_pendaftaran(request, pk)
    form_asesor = None
    if _boleh_verif_asesor(request.user, peran, p):
        form_asesor = RekomendasiForm(request.POST or None, instance=p)
        if request.method == "POST" and form_asesor.is_valid():
            obj = form_asesor.save(commit=False)
            if not obj.asesor_id and getattr(request.user, "asesor", None):
                obj.asesor = request.user.asesor
            obj.save()
            notif.admin(f"Rekomendasi APL-02 ({peran}): {p} → {p.get_rekomendasi_apl02_display()}")
            messages.success(request, "Verifikasi Asesor (FR.APL.02) tersimpan. Lanjut ke halaman FR.AK.01.")
            return redirect("pendaftaran_ak01", pk)
    return render(request, "lsp/pendaftaran_apl02.html", {
        "p": p, "tahap": "apl02", "form_asesor": form_asesor, "peran_halaman": peran,
        "apl02": p.apl02.select_related("unit"), **_apl02_konteks(p),
    })


@login_required
def pendaftaran_ak01(request, pk):
    """Laman 3: FR.AK.01 — Persetujuan Asesmen dan Kerahasiaan (diverifikasi Asesor/Admin & Asesi)."""
    p, peran = _ambil_pendaftaran(request, pk)
    form_cls = None
    if not hasattr(p, "keputusan"):
        if _boleh_verif_asesor(request.user, peran, p):
            form_cls = AK01AsesorForm
        elif peran == "asesi" and p.asesi.user_id == request.user.id:
            form_cls = AK01AsesiForm
    form = form_cls(request.POST or None, instance=p) if form_cls else None
    if request.method == "POST" and form and form.is_valid():
        obj = form.save(commit=False)
        if not obj.asesor_id and getattr(request.user, "asesor", None):
            obj.asesor = request.user.asesor
        obj.save()
        _log(request, f"verifikasi_ak01_{peran}", p)
        if peran == "asesi":
            messages.success(request, "FR.AK.01 berhasil disetujui dan diverifikasi oleh Asesi.")
        else:
            messages.success(request, "FR.AK.01 berhasil diverifikasi sebagai Asesor Penguji.")
        return redirect("pendaftaran_ak01", pk)
    tuk_tampil = p.ak01_tuk or p.jadwal.tuk
    return render(request, "lsp/pendaftaran_ak01.html", {
        "p": p, "tahap": "ak01", "form": form, "peran_halaman": peran,
        "tuk_tampil": tuk_tampil, "bukti_labels": dict(Pendaftaran.AK01_BUKTI),
    })


def _apl02_konteks(p):
    """Jawaban APL-02 per elemen dikelompokkan per unit (untuk tampilan & cetak)."""
    jaw = {a.elemen_id: a for a in p.apl02_elemen.select_related("dokumen")}
    per_unit = {a.unit_id: a for a in p.apl02.select_related("dokumen", "unit")}
    units = []
    for u in p.jadwal.skema.unit.prefetch_related("elemen"):
        units.append((u, [(e, jaw.get(e.id)) for e in u.elemen.all()], per_unit.get(u.id)))
    # tampilkan sesuai format yang benar-benar diisi asesi (pendaftaran lama bisa per unit)
    ada_elemen = any(r for _u, r, _a in units)
    per_elemen = ada_elemen and (bool(jaw) or (not per_unit and p.status in ("draft", "perbaikan")))
    return {"apl02_unit": units, "per_elemen": per_elemen}


def _cetak_konteks_pendaftaran(p, user):
    peran = peran_user(user)
    petugas = getattr(p.admin_apl01, "petugas", None) if p.admin_apl01 else None
    admin_nama = p.nama_admin_apl01 or (p.admin_apl01.get_full_name() or p.admin_apl01.email if p.admin_apl01 else "")
    admin_noreg = p.no_reg_admin_apl01 or (petugas.no_reg if petugas else "")
    tuk_ak01 = p.ak01_tuk or p.jadwal.tuk
    asesmen_map = {a.unit_id: a for a in p.asesmen.select_related("unit")}
    unit_asesmen = [(u, asesmen_map.get(u.pk)) for u in p.jadwal.skema.unit.all()]
    return {
        "p": p, "a": p.asesi, "sk": p.jadwal.skema,
        "nik": p.asesi.nik if peran in ("admin", "manajer") or p.asesi.user_id == user.id else p.asesi.nik_tersamar,
        "syarat": p.persyaratan.select_related("persyaratan", "dokumen"),
        "admin_nama": admin_nama, "petugas_noreg": admin_noreg,
        "tuk_ak01": tuk_ak01, "ak01_bukti_pilihan": Pendaftaran.AK01_BUKTI,
        "unit_asesmen": unit_asesmen,
        "ak03_komponen": Pendaftaran.AK03_KOMPONEN,
        "ak03_jawaban": p.ak03_jawaban or {},
        "no_peserta": f"UJK-{p.jadwal_id:03d}-{p.pk:04d}",
        "p_foto": p.asesi.dokumen.filter(jenis="foto").exclude(status="tolak").first(),
        **_apl02_konteks(p),
    }


@login_required
def cetak(request, form, pk):
    p = get_object_or_404(Pendaftaran.objects.select_related("asesi__user", "jadwal__skema", "jadwal__tuk", "asesor__user",
                                                             "admin_apl01", "ak01_tuk"), pk=pk)
    if form not in ("apl01", "apl02", "ak01", "ak02", "ak03", "kartu") or not _boleh_lihat(request.user, p):
        raise PermissionDenied
    _log(request, f"cetak_{form}", p)
    return render(request, f"lsp/cetak_{form}.html", _cetak_konteks_pendaftaran(p, request.user))


@login_required
def pendaftaran_ak03(request, pk):
    """Laman 4: FR.AK.03 — Umpan Balik dan Catatan Asesmen oleh Asesi."""
    p, peran = _ambil_pendaftaran(request, pk)
    boleh_isi = (peran == "admin") or (peran == "asesi" and p.asesi.user_id == request.user.id)
    form = AK03Form(request.POST or None, pendaftaran=p) if boleh_isi else None
    if request.method == "POST" and form and form.is_valid():
        form.save()
        _log(request, "isi_ak03", p)
        messages.success(request, "Umpan balik asesmen (FR.AK.03) berhasil disimpan.")
        return redirect("pendaftaran_ak03", pk)
    return render(request, "lsp/pendaftaran_ak03.html", {
        "p": p, "tahap": "ak03", "form": form, "peran_halaman": peran,
        "ak03_komponen": Pendaftaran.AK03_KOMPONEN, "ak03_jawaban": p.ak03_jawaban or {},
    })


@login_required
def berkas(request, pk):
    d = get_object_or_404(Dokumen.objects.select_related("asesi"), pk=pk)
    peran = peran_user(request.user)
    ok = d.asesi.user_id == request.user.id or peran in ("admin", "manajer") or (
        peran == "asesor" and Pendaftaran.objects.filter(asesi=d.asesi).filter(
            Q(asesor__user=request.user) | Q(jadwal__asesor__user=request.user)).exists())
    if not ok:
        raise PermissionDenied
    _log(request, "buka_berkas", f"{d.get_jenis_display()} #{d.pk} milik {d.asesi}")
    try:
        return FileResponse(d.berkas.open("rb"), filename=d.nama_asli)
    except FileNotFoundError:
        raise Http404


# ------------------------------------------------------------------ STAF (admin / manajer / pimpinan)

@peran_wajib(*STAF)
def staf_beranda(request):
    status = request.GET.get("status", "diajukan")
    q = (request.GET.get("q") or "").strip()
    jadwal_raw = (request.GET.get("jadwal") or "").strip()
    jadwal_id = int(jadwal_raw) if jadwal_raw.isdigit() else None
    qs = (Pendaftaran.objects
          .select_related("asesi__user", "jadwal__skema", "asesor__user")
          .exclude(status="draft"))
    if status != "semua":
        qs = qs.filter(status=status)
    if jadwal_id:
        qs = qs.filter(jadwal_id=jadwal_id)
    if q:
        qs = qs.filter(
            Q(asesi__nama_lengkap__icontains=q)
            | Q(asesi__nik__icontains=q)
            | Q(asesi__user__email__icontains=q)
            | Q(jadwal__skema__nama__icontains=q)
            | Q(asal_pelatihan__icontains=q)
        )
    rekap = dict(Pendaftaran.objects.values_list("status").annotate(n=Count("id")))
    return render(request, "lsp/staf_beranda.html", {
        "daftar": qs[:200], "status": status, "q": q, "jadwal_id": jadwal_id,
        "semua_jadwal": Jadwal.objects.select_related("skema").order_by("-mulai")[:100],
        "pilihan": Pendaftaran.STATUS, "rekap": rekap,
        "jadwal": Jadwal.objects.filter(status="buka").select_related("skema").annotate(n=Count("pendaftaran")),
        "n_skema": Skema.objects.filter(aktif=True).count(), "n_asesi": ProfilAsesi.objects.count()})


# ------------------------------------------------------------------ Tahap 2–3
import csv  # noqa: E402

from django.http import HttpResponse  # noqa: E402

from .forms import AduanForm, AsesmenForm, BuktiForm, KeputusanForm, TanggapanForm  # noqa: E402
from .models import Aduan, BuktiAsesmen, Keputusan  # noqa: E402


def _asesor_ditugaskan(user, p):
    prof = getattr(user, "asesor", None)
    return prof is not None and (p.asesor_id == prof.pk or (p.asesor_id is None and p.jadwal.asesor.filter(pk=prof.pk).exists()))


@peran_wajib("asesor")
def asesmen(request, pk):
    p = get_object_or_404(Pendaftaran.objects.select_related("asesi", "jadwal__skema"), pk=pk)
    if not _asesor_ditugaskan(request.user, p):
        raise PermissionDenied
    if p.status not in ("diterima", "asesmen") or hasattr(p, "keputusan"):
        messages.info(request, "Rekaman asesmen hanya dapat diisi untuk asesi yang terjadwal dan belum diputuskan.")
        return redirect("pendaftaran_detail", pk)
    form = AsesmenForm(request.POST or None, pendaftaran=p)
    bukti = BuktiForm()
    if request.method == "POST" and "unggah" in request.POST:
        bukti = BuktiForm(request.POST, request.FILES)
        form = AsesmenForm(pendaftaran=p)
        if bukti.is_valid():
            b = bukti.save(commit=False)
            b.pendaftaran, b.diunggah_oleh, b.nama_asli = p, request.user, request.FILES["berkas"].name[:200]
            b.save()
            messages.success(request, "Bukti asesmen terunggah.")
            return redirect("asesmen", pk)
    elif request.method == "POST" and form.is_valid():
        form.save(request.user)
        notif.admin(f"Rekaman asesmen masuk: {p} → rekomendasi {p.get_rekomendasi_akhir_display()}")
        messages.success(request, "Rekaman asesmen tersimpan. Keputusan sertifikasi diambil oleh LSP.")
        return redirect("asesor_beranda")
    return render(request, "lsp/asesmen.html", {"p": p, "form": form, "bukti_form": bukti, "bukti": p.bukti.all()})


@peran_wajib("admin", "manajer")
def keputusan(request, pk):
    p = get_object_or_404(Pendaftaran.objects.select_related("asesi", "jadwal__skema", "asesor__user"), pk=pk)
    if p.asesor and p.asesor.user_id == request.user.id:
        messages.error(request, "Keputusan sertifikasi harus diambil oleh personel yang berbeda dari asesor.")
        return redirect("pendaftaran_detail", pk)
    if not p.rekomendasi_akhir:
        messages.error(request, "Belum ada rekaman asesmen dari asesor.")
        return redirect("pendaftaran_detail", pk)
    inst = getattr(p, "keputusan", None)
    form = KeputusanForm(request.POST or None, request.FILES or None, instance=inst,
                         initial={} if inst else {"hasil": "kompeten" if p.rekomendasi_akhir == "K" else "belum_kompeten"})
    if request.method == "POST" and form.is_valid():
        k = form.save(commit=False)
        k.pendaftaran, k.diputuskan_oleh = p, request.user
        k.save()
        p.status = k.hasil
        p.save()
        _log(request, "keputusan", f"{p} → {k.get_hasil_display()}")
        notif.email(p.asesi.user.email, f"Hasil uji kompetensi: {k.get_hasil_display()}",
                    f"Yth. {p.asesi.nama_lengkap},\n\nKeputusan sertifikasi skema {p.jadwal.skema}: {k.get_hasil_display()}.\n"
                    f"Lihat rincian dan umpan balik di portal: {request.build_absolute_uri(reverse('beranda'))}\n\n"
                    "Bila tidak setuju, Anda dapat mengajukan banding melalui portal.\n\nLSP P2 BPVP Belitung")
        messages.success(request, "Keputusan sertifikasi tersimpan.")
        return redirect("pendaftaran_detail", pk)
    return render(request, "lsp/form.html", {"form": form, "judul": f"Keputusan Sertifikasi — {p.asesi}",
                                             "info": f"{p.jadwal.skema} · rekomendasi asesor: {p.get_rekomendasi_akhir_display()}"})


@login_required
def berkas_asesmen(request, jenis, pk):
    peran = peran_user(request.user)
    if jenis == "bukti":
        obj = get_object_or_404(BuktiAsesmen, pk=pk)
        p, f, nama = obj.pendaftaran, obj.berkas, obj.nama_asli
        ok = peran in ("admin", "manajer") or (peran == "asesor" and _asesor_ditugaskan(request.user, p))
    else:
        obj = get_object_or_404(Keputusan, pk=pk)
        p, f, nama = obj.pendaftaran, obj.berkas_sertifikat, f"sertifikat-{obj.pendaftaran.jadwal.skema}.pdf"
        ok = peran in ("admin", "manajer") or p.asesi.user_id == request.user.id
    if not ok or not f:
        raise PermissionDenied
    _log(request, f"buka_{jenis}", f"#{pk} {p}")
    return FileResponse(f.open("rb"), filename=nama)


@login_required
def aduan(request):
    peran = peran_user(request.user)
    if peran in STAF:
        return render(request, "lsp/aduan_staf.html", {"aduan": Aduan.objects.select_related("pengaju", "pendaftaran__jadwal__skema")})
    if peran != "asesi":
        raise PermissionDenied
    form = AduanForm(request.POST or None, user=request.user)
    if request.method == "POST" and form.is_valid():
        a = form.save(commit=False)
        a.pengaju = request.user
        a.save()
        notif.admin(f"{a.get_jenis_display()} baru dari {request.user.email}")
        messages.success(request, f"{a.get_jenis_display()} diterima. Kami akan menanggapi melalui portal.")
        return redirect("aduan")
    return render(request, "lsp/aduan_asesi.html", {"form": form, "aduan": Aduan.objects.filter(pengaju=request.user)})


@peran_wajib("admin", "manajer")
def aduan_tanggapi(request, pk):
    a = get_object_or_404(Aduan.objects.select_related("pendaftaran__asesor"), pk=pk)
    if a.pendaftaran and a.pendaftaran.asesor and a.pendaftaran.asesor.user_id == request.user.id:
        raise PermissionDenied          # yang menangani harus berbeda dari pihak yang dikeluhkan/dibanding
    form = TanggapanForm(request.POST or None, instance=a)
    if request.method == "POST" and form.is_valid():
        a = form.save(commit=False)
        a.ditangani_oleh = request.user
        a.save()
        notif.email(a.pengaju.email, f"Tanggapan atas {a.get_jenis_display().lower()} Anda",
                    f"Status: {a.get_status_display()}\n\n{a.tanggapan}\n\nLSP P2 BPVP Belitung")
        messages.success(request, "Tanggapan tersimpan.")
        return redirect("aduan")
    return render(request, "lsp/form.html", {"form": form, "judul": f"{a.get_jenis_display()} dari {a.pengaju.email}",
                                             "info": a.isi})


def _rekap(tahun):
    qs = Pendaftaran.objects.exclude(status__in=("draft", "batal")).filter(jadwal__mulai__year=tahun)
    rows = []
    for sk in Skema.objects.filter(aktif=True):
        q = qs.filter(jadwal__skema=sk)
        n = q.count()
        if n:
            rows.append({"skema": sk.nama, "daftar": n, "kompeten": q.filter(status="kompeten").count(),
                         "bk": q.filter(status="belum_kompeten").count(),
                         "proses": q.exclude(status__in=("kompeten", "belum_kompeten", "ditolak")).count()})
    return rows


@peran_wajib(*STAF)
def laporan(request):
    tahun = int(request.GET.get("tahun") or timezone.localdate().year)
    rows = _rekap(tahun)
    total = {k: sum(r[k] for r in rows) for k in ("daftar", "kompeten", "bk", "proses")}
    return render(request, "lsp/laporan.html", {"rows": rows, "total": total, "tahun": tahun,
                                                "boleh_ekspor": peran_user(request.user) in ("admin", "manajer")})


@peran_wajib("admin", "manajer")
def laporan_ekspor(request):
    tahun = int(request.GET.get("tahun") or timezone.localdate().year)
    _log(request, "ekspor_data", f"rekap asesi {tahun}")
    resp = HttpResponse(content_type="text/csv; charset=utf-8")
    resp["Content-Disposition"] = f'attachment; filename="rekap-asesi-{tahun}.csv"'
    resp.write("﻿")                       # BOM agar Excel membaca UTF-8
    w = csv.writer(resp, delimiter=";")
    w.writerow(["Nama", "NIK", "Tempat lahir", "Tanggal lahir", "Jenis kelamin", "Alamat", "Telepon", "Email",
                "Pendidikan", "Pekerjaan", "Skema", "Tanggal UJK", "TUK", "Asesor", "Rekomendasi asesor", "Keputusan",
                "Tanggal keputusan", "No. sertifikat"])
    qs = Pendaftaran.objects.filter(jadwal__mulai__year=tahun).exclude(status__in=("draft", "batal")).select_related(
        "asesi__user", "jadwal__skema", "jadwal__tuk", "asesor__user")
    for p in qs:
        a, k = p.asesi, getattr(p, "keputusan", None)
        w.writerow([a.nama_lengkap, "'" + a.nik, a.tempat_lahir, a.tanggal_lahir.strftime("%d/%m/%Y"), a.get_jenis_kelamin_display(),
                    a.alamat, a.telepon, a.user.email, a.pendidikan, a.pekerjaan, p.jadwal.skema.nama,
                    p.jadwal.mulai.strftime("%d/%m/%Y"), p.jadwal.tuk or "", p.asesor or "", p.get_rekomendasi_akhir_display(),
                    k.get_hasil_display() if k else p.get_status_display(), k.tanggal.strftime("%d/%m/%Y") if k else "",
                    k.no_sertifikat if k else ""])
    return resp


# ------------------------------------------------------------------ Kelola MUK (impor FR.APL.01/02 .docx)
from . import muk  # noqa: E402
from .models import Elemen  # noqa: E402


@peran_wajib("admin", "manajer")
def kelola_muk(request):
    laporan = None
    if request.method == "POST":
        sk = get_object_or_404(Skema, pk=request.POST.get("skema"))
        f1, f2 = request.FILES.get("apl01"), request.FILES.get("apl02")
        if not (f1 or f2):
            messages.error(request, "Pilih berkas FR.APL.01 dan/atau FR.APL.02 (.docx).")
        else:
            try:
                d1 = muk.parse_apl01(f1.read()) if f1 else None
                d2 = muk.parse_apl02(f2.read()) if f2 else None
                sumber = "Unggahan " + ", ".join(x.name for x in (f1, f2) if x) + f" oleh {request.user.email}"
                laporan = muk.terapkan(sk, d1, d2, sumber=sumber, perlu_diperiksa=bool(request.POST.get("perlu_diperiksa")))
                laporan["skema"] = sk
                _log(request, "impor_muk", f"{sk} ({sumber})")
                messages.success(request, f"MUK {sk} diperbarui.")
            except muk.MUKError as e:
                messages.error(request, str(e))
    skema = Skema.objects.all().order_by("-aktif", "urutan", "nama").annotate(
        n_unit=Count("unit", distinct=True), n_el=Count("unit__elemen", distinct=True),
        n_syarat=Count("persyaratan", distinct=True))
    return render(request, "lsp/kelola_muk.html", {"skema": skema, "laporan": laporan})


@peran_wajib(*STAF)
def lihat_muk(request, pk):
    sk = get_object_or_404(Skema, pk=pk)
    return render(request, "lsp/lihat_muk.html", {"sk": sk, "units": sk.unit.prefetch_related("elemen"),
                                                  "dasar": sk.persyaratan.filter(jenis="dasar"),
                                                  "adm": sk.persyaratan.filter(jenis="administratif")})


# ------------------------------------------------------------------ Dasbor per jadwal
def _kemajuan(p):
    """Satu baris kemajuan asesi pada sebuah jadwal (tahap pendaftaran → keputusan)."""
    n_el = Elemen.objects.filter(unit__skema_id=p.jadwal.skema_id).count()
    if n_el:
        isi, total = p.apl02_elemen.count(), n_el
    else:
        isi, total = p.apl02.count(), p.jadwal.skema.unit.count()
    k = getattr(p, "keputusan", None)
    return {"p": p, "apl01": bool(p.ttd_asesi), "apl02_isi": isi, "apl02_total": total,
            "apl02_lengkap": total > 0 and isi >= total, "qr": bool(p.ttd_perangkat),
            "verifikasi": p.get_rekomendasi_lsp_display() if p.rekomendasi_lsp else "",
            "rek_apl02": p.get_rekomendasi_apl02_display() if p.rekomendasi_apl02 else "",
            "rek_akhir": p.get_rekomendasi_akhir_display() if p.rekomendasi_akhir else "",
            "keputusan": k.get_hasil_display() if k else "", "no_sertifikat": k.no_sertifikat if k else ""}


def _baris_jadwal(j):
    qs = (j.pendaftaran.exclude(status="batal").select_related("asesi__user", "asesor__user", "jadwal__skema", "keputusan")
          .prefetch_related("apl02", "apl02_elemen").order_by("asesi__nama_lengkap"))
    return [_kemajuan(p) for p in qs]


@peran_wajib(*STAF)
def jadwal_daftar(request):
    qs = Jadwal.objects.select_related("skema", "tuk").annotate(
        n=Count("pendaftaran", filter=~Q(pendaftaran__status__in=("draft", "batal", "ditolak"))),
        n_draf=Count("pendaftaran", filter=Q(pendaftaran__status="draft")),
        n_tunggu=Count("pendaftaran", filter=Q(pendaftaran__status="diajukan")),
        n_k=Count("pendaftaran", filter=Q(pendaftaran__status="kompeten")))
    if request.GET.get("semua") != "1":
        qs = qs.exclude(status="selesai")
    return render(request, "lsp/jadwal_daftar.html", {"jadwal": qs, "semua": request.GET.get("semua") == "1"})


@peran_wajib("admin")
def jadwal_buat(request):
    form = JadwalForm(request.POST or None)
    if request.method == "POST" and form.is_valid():
        j = form.save()
        _log(request, "buat_jadwal", f"jadwal #{j.pk} ({j.skema})")
        n_tok = j.token_pendaftaran.count()
        messages.success(request, f"Jadwal berhasil dibuat beserta {n_tok} token pendaftaran.")
        return redirect("jadwal_dasbor", pk=j.pk)
    return render(request, "lsp/jadwal_form.html", {"form": form, "judul": "Buat Jadwal Uji Kompetensi"})


@peran_wajib("admin")
def jadwal_ubah(request, pk):
    j = get_object_or_404(Jadwal, pk=pk)
    form = JadwalForm(request.POST or None, instance=j)
    if request.method == "POST" and form.is_valid():
        j = form.save()
        _log(request, "ubah_jadwal", f"jadwal #{j.pk} ({j.skema})")
        messages.success(request, "Perubahan jadwal berhasil disimpan.")
        return redirect("jadwal_dasbor", pk=j.pk)
    return render(request, "lsp/jadwal_form.html", {"form": form, "j": j, "judul": "Ubah Jadwal Uji Kompetensi"})


@peran_wajib(*STAF)
def jadwal_dasbor(request, pk):
    j = get_object_or_404(Jadwal.objects.select_related("skema", "tuk"), pk=pk)
    rows = _baris_jadwal(j)
    ringkas = {"total": len(rows), "apl01": sum(r["apl01"] for r in rows), "apl02": sum(r["apl02_lengkap"] for r in rows),
               "qr": sum(r["qr"] for r in rows), "diterima": sum(r["p"].rekomendasi_lsp == "diterima" for r in rows),
               "kompeten": sum(r["p"].status == "kompeten" for r in rows),
               "bk": sum(r["p"].status == "belum_kompeten" for r in rows)}
    is_admin = peran_user(request.user) == "admin"
    ctx = {
        "j": j, "rows": rows, "r": ringkas, "asesor": j.asesor.select_related("user"),
        "boleh_ekspor": peran_user(request.user) in ("admin", "manajer"),
        "is_admin": is_admin,
    }
    if is_admin:
        tokens = list(j.token_pendaftaran.select_related("pendaftaran__asesi").order_by("id"))
        ctx["tokens"] = tokens
        ctx["token_tersedia"] = [t.kode for t in tokens if t.pendaftaran_id is None]
        ctx["token_terpakai"] = len(tokens) - len(ctx["token_tersedia"])
    return render(request, "lsp/jadwal_dasbor.html", ctx)


@peran_wajib("admin")
def jadwal_token_tambah(request, pk):
    j = get_object_or_404(Jadwal, pk=pk)
    if request.method == "POST":
        try:
            jumlah = max(1, min(50, int(request.POST.get("jumlah", "16"))))
        except ValueError:
            jumlah = 16
        j.buat_token(jumlah)
        _log(request, "buat_token", f"{jumlah} token untuk jadwal #{j.pk}")
        messages.success(request, f"{jumlah} token pendaftaran baru berhasil dibuat.")
    return redirect("jadwal_dasbor", pk=j.pk)


@peran_wajib("admin")
def jadwal_token_ekspor(request, pk):
    j = get_object_or_404(Jadwal.objects.select_related("skema"), pk=pk)
    _log(request, "ekspor_token", f"token jadwal #{j.pk}")
    resp = HttpResponse(content_type="text/csv; charset=utf-8")
    resp["Content-Disposition"] = f'attachment; filename="token-jadwal-{j.pk}-{j.mulai:%Y%m%d}.csv"'
    resp.write("\ufeff")
    w = csv.writer(resp, delimiter=";")
    w.writerow(["No", "Kode Token", "Status", "Dipakai Oleh", "Waktu Dipakai"])
    for i, t in enumerate(j.token_pendaftaran.select_related("pendaftaran__asesi").order_by("id"), 1):
        w.writerow([
            i,
            t.kode,
            "Terpakai" if t.pendaftaran_id else "Tersedia",
            t.pendaftaran.asesi.nama_lengkap if t.pendaftaran_id else "",
            timezone.localtime(t.digunakan_pada).strftime("%d/%m/%Y %H:%M") if t.digunakan_pada else "",
        ])
    return resp


@peran_wajib("admin", "manajer")
def jadwal_ekspor(request, pk):
    j = get_object_or_404(Jadwal.objects.select_related("skema"), pk=pk)
    _log(request, "ekspor_data", f"rekap jadwal #{j.pk}")
    resp = HttpResponse(content_type="text/csv; charset=utf-8")
    resp["Content-Disposition"] = f'attachment; filename="rekap-jadwal-{j.pk}-{j.mulai:%Y%m%d}.csv"'
    resp.write("﻿")
    w = csv.writer(resp, delimiter=";")
    w.writerow(["No", "Nama", "Email", "Telepon", "Status", "APL-01 ditandatangani", "APL-02 terisi", "Konfirmasi QR",
                "Verifikasi LSP", "Asesor", "Rekomendasi APL-02", "Rekomendasi akhir", "Keputusan", "No. sertifikat"])
    for i, r in enumerate(_baris_jadwal(j), 1):
        p = r["p"]
        w.writerow([i, p.asesi.nama_lengkap, p.asesi.user.email, p.asesi.telepon, p.get_status_display(),
                    timezone.localtime(p.ttd_asesi).strftime("%d/%m/%Y %H:%M") if p.ttd_asesi else "",
                    f'{r["apl02_isi"]}/{r["apl02_total"]}', "ya" if r["qr"] else "", r["verifikasi"], p.asesor or "",
                    r["rek_apl02"], r["rek_akhir"], r["keputusan"], r["no_sertifikat"]])
    return resp


# ------------------------------------------------------------------ Akun asesor (isi email / tautkan akun yang daftar sendiri)
from allauth.account.models import EmailAddress  # noqa: E402
from django.contrib.auth import get_user_model  # noqa: E402
from django.contrib.auth.models import Group  # noqa: E402
from django.db import transaction  # noqa: E402

from .models import ProfilAsesor  # noqa: E402


def _calon_akun():
    """Akun yang mendaftar sendiri (peran asesi) dan belum pernah mengajukan pendaftaran UJK."""
    User = get_user_model()
    return (User.objects.filter(is_active=True, is_staff=False, is_superuser=False, asesor__isnull=True)
            .exclude(groups__name__in=("admin", "manajer", "pimpinan", "asesor"))
            .exclude(asesi__pendaftaran__status__in=[s for s, _ in Pendaftaran.STATUS if s != "draft"])
            .exclude(email="").distinct().order_by("-date_joined"))


@peran_wajib("admin")
def asesor_akun(request):
    User = get_user_model()
    if request.method == "POST":
        prof = get_object_or_404(ProfilAsesor.objects.select_related("user"), pk=request.POST.get("profil"))
        aksi = request.POST.get("aksi")
        if aksi == "email":
            email = request.POST.get("email", "").strip().lower()
            from django.core.validators import validate_email
            try:
                validate_email(email)
            except Exception:
                messages.error(request, "Alamat email tidak valid.")
                return redirect("asesor_akun")
            lain = User.objects.filter(email__iexact=email).exclude(pk=prof.user_id).first()
            if lain:
                messages.error(request, f"{email} sudah dipakai akun lain. Jika itu akun yang didaftarkan sendiri oleh "
                                        "asesor, gunakan pilihan \"Tautkan akun\".")
                return redirect("asesor_akun")
            with transaction.atomic():
                prof.user.email = email
                prof.user.save(update_fields=["email"])
                EmailAddress.objects.filter(user=prof.user).delete()
                EmailAddress.objects.create(user=prof.user, email=email, verified=True, primary=True)
            _log(request, "isi_email_asesor", f"{prof} → {email}")
            messages.success(request, f"Email {prof} disimpan. Asesor kini bisa masuk dengan Google memakai {email}.")
        elif aksi == "tautkan":
            akun_id = request.POST.get("akun", "")
            baru = _calon_akun().filter(pk=akun_id).first() if akun_id.isdigit() else None
            if not baru:
                messages.error(request, "Pilih akun yang akan ditautkan.")
                return redirect("asesor_akun")
            with transaction.atomic():
                lama = prof.user
                baru.first_name, baru.last_name = lama.first_name or baru.first_name, lama.last_name or baru.last_name
                baru.save(update_fields=["first_name", "last_name"])
                baru.groups.remove(*Group.objects.filter(name="asesi"))
                baru.groups.add(Group.objects.get_or_create(name="asesor")[0])
                prof.user = baru
                prof.save(update_fields=["user"])
                if not lama.has_usable_password() and lama.last_login is None:
                    lama.is_active = False          # akun impor kosong; tidak dihapus agar jejak tetap ada
                    lama.username = f"{lama.username}-lama-{lama.pk}"[:150]
                    lama.save(update_fields=["is_active", "username"])
            _log(request, "tautkan_asesor", f"{prof} → {baru.email}")
            messages.success(request, f"Akun {baru.email} kini terhubung sebagai asesor {prof} (No. MET dan skema terbawa).")
        return redirect("asesor_akun")

    semua = ProfilAsesor.objects.select_related("user").prefetch_related("skema").order_by("user__first_name", "user__last_name")
    return render(request, "lsp/asesor_akun.html", {
        "tanpa_email": [a for a in semua if not a.user.email],
        "dengan_email": [a for a in semua if a.user.email], "calon": _calon_akun()[:100], "hari_ini": timezone.localdate()})


# ------------------------------------------------------------------ CRUD Admin LSP di semua menu
def _simpan_form(request, form_cls, *, judul, kembali, log_aksi, msg, instance=None, info="", extra_save=None, **form_kw):
    """Helper terpadu untuk tambah/ubah objek lewat template lsp/form.html."""
    if hasattr(form_cls, "_meta"):
        form = form_cls(request.POST or None, instance=instance, **form_kw)
    else:
        form = form_cls(request.POST or None, **form_kw)
    if callable(kembali):
        back_url = kembali(instance) if instance else None
    else:
        back_url = reverse(kembali) if (isinstance(kembali, str) and not kembali.startswith("/")) else kembali
    if request.method == "POST" and form.is_valid():
        obj = extra_save(form) if extra_save else form.save()
        _log(request, log_aksi, str(obj)[:200])
        messages.success(request, msg.format(obj=obj))
        return redirect(kembali(obj) if callable(kembali) else kembali)
    return render(request, "lsp/form.html", {"form": form, "judul": judul, "info": info, "kembali": back_url})


def _hapus_aman(request, obj, *, kembali, log_aksi, msg_ok, msg_gagal="Data tidak dapat dihapus karena masih digunakan."):
    """Helper terpadu untuk penghapusan POST dengan penanganan ProtectedError."""
    if request.method == "POST":
        label = str(obj)
        try:
            obj.delete()
            _log(request, log_aksi, label)
            messages.success(request, msg_ok.format(obj=label))
        except ProtectedError:
            messages.error(request, msg_gagal)
    return redirect(kembali)


@peran_wajib("admin")
def pendaftaran_buat(request):
    return _simpan_form(
        request, AdminPendaftaranForm,
        judul="Tambah Pendaftaran Asesi", kembali=lambda p: reverse("pendaftaran_detail", args=[p.pk]),
        log_aksi="buat_pendaftaran", msg="Pendaftaran {obj} berhasil dibuat.",
    )


@peran_wajib("admin")
def pendaftaran_ubah(request, pk):
    p = get_object_or_404(Pendaftaran, pk=pk)
    return _simpan_form(
        request, AdminPendaftaranForm, instance=p,
        judul=f"Ubah Pendaftaran — {p.asesi}", kembali=reverse("pendaftaran_detail", args=[p.pk]),
        log_aksi="ubah_pendaftaran", msg="Data pendaftaran {obj} diperbarui.",
    )


@peran_wajib("admin")
def pendaftaran_hapus(request, pk):
    p = get_object_or_404(Pendaftaran, pk=pk)
    if request.method == "POST":
        label = str(p)
        with transaction.atomic():
            Aduan.objects.filter(pendaftaran=p).update(pendaftaran=None)
            Keputusan.objects.filter(pendaftaran=p).delete()
            p.bukti.all().delete()
            p.asesmen.all().delete()
            p.apl02_elemen.all().delete()
            p.apl02.all().delete()
            p.persyaratan.all().delete()
            p.delete()
        _log(request, "hapus_pendaftaran", label)
        messages.success(request, f"Pendaftaran {label} berhasil dihapus (token terkait otomatis tersedia kembali).")
        return redirect("staf_beranda")
    return redirect("pendaftaran_detail", pk=pk)


@peran_wajib("admin")
def admin_asesi_ubah(request, pk):
    prof = get_object_or_404(ProfilAsesi, pk=pk)
    p_id = request.GET.get("p")
    kembali = reverse("pendaftaran_detail", args=[p_id]) if p_id and p_id.isdigit() else reverse("asesi_kelola")
    form = ProfilForm(request.POST or None, instance=prof)
    form.fields["setuju"].required = False
    form.fields["setuju"].initial = True
    if request.method == "POST" and form.is_valid():
        obj = form.save()
        _log(request, "ubah_profil_asesi", obj.nama_lengkap)
        messages.success(request, f"Profil asesi {obj.nama_lengkap} diperbarui.")
        return redirect(kembali)
    return render(request, "lsp/form.html", {"form": form, "judul": f"Ubah Data Asesi — {prof.nama_lengkap}", "kembali": kembali})


@peran_wajib("admin")
def asesi_kelola(request):
    q = (request.GET.get("q") or "").strip()
    qs = (ProfilAsesi.objects.select_related("user")
          .annotate(n_daftar=Count("pendaftaran", distinct=True), n_dok=Count("dokumen", distinct=True))
          .order_by("nama_lengkap"))
    if q:
        qs = qs.filter(
            Q(nama_lengkap__icontains=q)
            | Q(nik__icontains=q)
            | Q(telepon__icontains=q)
            | Q(user__email__icontains=q)
            | Q(user__username__icontains=q)
        )
    return render(request, "lsp/asesi_kelola.html", {"daftar": qs[:300], "q": q, "total": ProfilAsesi.objects.count()})


@peran_wajib("admin")
def asesi_buat_admin(request):
    def save_asesi(form):
        User = get_user_model()
        first, last = _pecah_nama(form.cleaned_data["nama_lengkap"])
        uname = form.cleaned_data["username"]
        email = form.cleaned_data["email"]
        with transaction.atomic():
            u = User.objects.create_user(
                uname, email or "", form.cleaned_data["password"],
                first_name=first, last_name=last,
            )
            u.groups.add(Group.objects.get_or_create(name="asesi")[0])
            _sinkron_email_verified(u, email)
            prof = form.save(commit=False)
            prof.user = u
            prof.save()
        return prof

    return _simpan_form(
        request, AdminAsesiBuatForm, judul="Tambah Data Asesi Baru", kembali="asesi_kelola",
        log_aksi="buat_asesi", msg="Data & akun asesi {obj} berhasil dibuat.", extra_save=save_asesi,
    )


@peran_wajib("admin")
def asesi_hapus_admin(request, pk):
    prof = get_object_or_404(ProfilAsesi.objects.select_related("user"), pk=pk)
    if request.method == "POST":
        if prof.pendaftaran.exists():
            messages.error(request, "Asesi tidak dapat dihapus karena masih memiliki data pendaftaran. Hapus pendaftaran terkait terlebih dahulu.")
            return redirect("asesi_kelola")
        label = prof.nama_lengkap
        with transaction.atomic():
            u = prof.user
            grp = Group.objects.filter(name="asesi").first()
            if grp:
                u.groups.remove(grp)
            prof.dokumen.all().delete()
            prof.delete()
            if not u.is_staff and not u.is_superuser and not hasattr(u, "asesor"):
                if u.aduan.exists():
                    u.is_active = False
                    u.save(update_fields=["is_active"])
                else:
                    EmailAddress.objects.filter(user=u).delete()
                    u.delete()
        _log(request, "hapus_asesi", label)
        messages.success(request, f"Data asesi {label} berhasil dihapus.")
    return redirect("asesi_kelola")


@peran_wajib("admin")
def jadwal_hapus(request, pk):
    j = get_object_or_404(Jadwal, pk=pk)
    if request.method == "POST":
        if j.pendaftaran.exists():
            messages.error(request, "Jadwal tidak dapat dihapus karena masih memiliki pendaftar. Hapus pendaftaran terkait terlebih dahulu atau ubah status ke Selesai.")
            return redirect("jadwal_dasbor", pk=j.pk)
        return _hapus_aman(request, j, kembali="jadwal_daftar", log_aksi="hapus_jadwal",
                           msg_ok="Jadwal {obj} beserta tokennya berhasil dihapus.")
    return redirect("jadwal_dasbor", pk=j.pk)


@peran_wajib("admin")
def jadwal_token_hapus(request, pk, tok_pk):
    j = get_object_or_404(Jadwal, pk=pk)
    tok = get_object_or_404(TokenPendaftaran, pk=tok_pk, jadwal=j)
    if request.method == "POST":
        if tok.pendaftaran_id is not None:
            messages.error(request, "Token yang sudah digunakan tidak dapat dihapus.")
        else:
            kode = tok.kode
            tok.delete()
            _log(request, "hapus_token", f"{kode} (jadwal #{j.pk})")
            messages.success(request, f"Token {kode} berhasil dihapus.")
    return redirect("jadwal_dasbor", pk=j.pk)


@peran_wajib("admin")
def tuk_daftar(request):
    tuks = TUK.objects.annotate(n_jadwal=Count("jadwal")).order_by("nama")
    return render(request, "lsp/tuk_daftar.html", {"tuks": tuks})


@peran_wajib("admin")
def tuk_buat(request):
    return _simpan_form(request, TUKForm, judul="Tambah TUK", kembali="tuk_daftar",
                        log_aksi="buat_tuk", msg="TUK {obj} berhasil ditambahkan.")


@peran_wajib("admin")
def tuk_ubah(request, pk):
    t = get_object_or_404(TUK, pk=pk)
    return _simpan_form(request, TUKForm, instance=t, judul=f"Ubah TUK — {t.nama}",
                        kembali="tuk_daftar", log_aksi="ubah_tuk", msg="TUK {obj} diperbarui.")


@peran_wajib("admin")
def tuk_hapus(request, pk):
    t = get_object_or_404(TUK, pk=pk)
    return _hapus_aman(request, t, kembali="tuk_daftar", log_aksi="hapus_tuk",
                       msg_ok="TUK {obj} berhasil dihapus.",
                       msg_gagal="TUK tidak dapat dihapus karena masih digunakan pada Jadwal UJK.")


@peran_wajib("admin")
def skema_buat(request):
    return _simpan_form(request, SkemaForm, judul="Tambah Skema Sertifikasi", kembali="kelola_muk",
                        log_aksi="buat_skema", msg="Skema {obj} berhasil ditambahkan.")


@peran_wajib("admin")
def skema_ubah(request, pk):
    sk = get_object_or_404(Skema, pk=pk)
    return _simpan_form(request, SkemaForm, instance=sk, judul=f"Ubah Skema — {sk.nama}",
                        kembali="kelola_muk", log_aksi="ubah_skema", msg="Skema {obj} diperbarui.")


@peran_wajib("admin")
def skema_hapus(request, pk):
    sk = get_object_or_404(Skema, pk=pk)
    return _hapus_aman(request, sk, kembali="kelola_muk", log_aksi="hapus_skema",
                       msg_ok="Skema {obj} berhasil dihapus.",
                       msg_gagal="Skema tidak dapat dihapus karena sudah dipakai pada Jadwal UJK. Nonaktifkan saja lewat menu Ubah.")


@peran_wajib("admin")
def unit_buat(request, skema_pk):
    sk = get_object_or_404(Skema, pk=skema_pk)
    nxt = (sk.unit.count() or 0) + 1

    def save_u(form):
        u = form.save(commit=False)
        u.skema = sk
        u.save()
        return u

    return _simpan_form(request, UnitForm, judul=f"Tambah Unit Kompetensi — {sk.nama}",
                        kembali=reverse("lihat_muk", args=[sk.pk]), log_aksi="buat_unit",
                        msg="Unit {obj} ditambahkan.", extra_save=save_u, initial={"urutan": nxt})


@peran_wajib("admin")
def unit_ubah(request, pk):
    u = get_object_or_404(Unit, pk=pk)
    return _simpan_form(request, UnitForm, instance=u, judul=f"Ubah Unit — {u.kode}",
                        kembali=reverse("lihat_muk", args=[u.skema_id]), log_aksi="ubah_unit", msg="Unit {obj} diperbarui.")


@peran_wajib("admin")
def unit_hapus(request, pk):
    u = get_object_or_404(Unit, pk=pk)
    return _hapus_aman(request, u, kembali=reverse("lihat_muk", args=[u.skema_id]), log_aksi="hapus_unit",
                       msg_ok="Unit {obj} dihapus.",
                       msg_gagal="Unit tidak dapat dihapus karena sudah memiliki data asesmen asesi.")


@peran_wajib("admin")
def elemen_buat(request, unit_pk):
    u = get_object_or_404(Unit, pk=unit_pk)
    nxt = (u.elemen.count() or 0) + 1

    def save_e(form):
        e = form.save(commit=False)
        e.unit = u
        e.save()
        return e

    return _simpan_form(request, ElemenForm, judul=f"Tambah Elemen — {u.kode}",
                        info=u.judul, kembali=reverse("lihat_muk", args=[u.skema_id]), log_aksi="buat_elemen",
                        msg="Elemen {obj} ditambahkan.", extra_save=save_e, initial={"urutan": nxt})


@peran_wajib("admin")
def elemen_ubah(request, pk):
    e = get_object_or_404(Elemen.objects.select_related("unit"), pk=pk)
    return _simpan_form(request, ElemenForm, instance=e, judul=f"Ubah Elemen — {e.unit.kode}",
                        kembali=reverse("lihat_muk", args=[e.unit.skema_id]), log_aksi="ubah_elemen", msg="Elemen diperbarui.")


@peran_wajib("admin")
def elemen_hapus(request, pk):
    e = get_object_or_404(Elemen.objects.select_related("unit"), pk=pk)
    return _hapus_aman(request, e, kembali=reverse("lihat_muk", args=[e.unit.skema_id]), log_aksi="hapus_elemen",
                       msg_ok="Elemen {obj} dihapus.")


@peran_wajib("admin")
def syarat_buat(request, skema_pk):
    sk = get_object_or_404(Skema, pk=skema_pk)
    nxt = (sk.persyaratan.count() or 0) + 1

    def save_s(form):
        s = form.save(commit=False)
        s.skema = sk
        s.save()
        return s

    return _simpan_form(request, PersyaratanForm, judul=f"Tambah Persyaratan — {sk.nama}",
                        kembali=reverse("lihat_muk", args=[sk.pk]), log_aksi="buat_syarat",
                        msg="Persyaratan ditambahkan.", extra_save=save_s, initial={"urutan": nxt})


@peran_wajib("admin")
def syarat_ubah(request, pk):
    s = get_object_or_404(Persyaratan, pk=pk)
    return _simpan_form(request, PersyaratanForm, instance=s, judul=f"Ubah Persyaratan — {s.skema.nama}",
                        kembali=reverse("lihat_muk", args=[s.skema_id]), log_aksi="ubah_syarat", msg="Persyaratan diperbarui.")


@peran_wajib("admin")
def syarat_hapus(request, pk):
    s = get_object_or_404(Persyaratan, pk=pk)
    return _hapus_aman(request, s, kembali=reverse("lihat_muk", args=[s.skema_id]), log_aksi="hapus_syarat",
                       msg_ok="Persyaratan dihapus.")


def _pecah_nama(nama_lengkap):
    nama = " ".join((nama_lengkap or "").split())
    parts = nama.split(None, 1)
    return (parts[0][:150] if parts else ""), (parts[1][:150] if len(parts) > 1 else "")


def _sinkron_email_verified(user, email):
    EmailAddress.objects.filter(user=user).delete()
    if email:
        EmailAddress.objects.create(user=user, email=email, verified=True, primary=True)


def _simpan_asesor_form(form, prof=None):
    User = get_user_model()
    first, last = _pecah_nama(form.cleaned_data["nama_lengkap"])
    email = form.cleaned_data["email"]
    with transaction.atomic():
        if prof is None:
            uname = f"asesor-{secrets.token_hex(4)}"
            u = User.objects.create_user(uname, email or "", None, first_name=first, last_name=last)
            u.set_unusable_password()
            u.save(update_fields=["password"])
            u.groups.add(Group.objects.get_or_create(name="asesor")[0])
            prof = ProfilAsesor.objects.create(
                user=u,
                no_met=form.cleaned_data["no_met"],
                berlaku_sampai=form.cleaned_data["berlaku_sampai"],
            )
        else:
            u = prof.user
            u.first_name, u.last_name, u.email = first, last, email
            u.save(update_fields=["first_name", "last_name", "email"])
            prof.no_met = form.cleaned_data["no_met"]
            prof.berlaku_sampai = form.cleaned_data["berlaku_sampai"]
            prof.save()
        _sinkron_email_verified(u, email)
        prof.skema.set(form.cleaned_data["skema"])
    return prof


def _simpan_staf_form(form, u=None):
    User = get_user_model()
    first, last = _pecah_nama(form.cleaned_data["nama_lengkap"])
    uname = form.cleaned_data["username"]
    email = form.cleaned_data["email"]
    peran = form.cleaned_data["peran"]
    pw = form.cleaned_data.get("password") or ""
    aktif = bool(form.cleaned_data.get("aktif", True))
    no_reg = (form.cleaned_data.get("no_reg") or "").strip()
    is_admin = peran == "admin"
    with transaction.atomic():
        if u is None:
            u = User.objects.create_user(
                uname, email or "", pw,
                first_name=first, last_name=last,
                is_staff=is_admin, is_superuser=is_admin, is_active=aktif,
            )
        else:
            u.username, u.email = uname, email
            u.first_name, u.last_name = first, last
            u.is_staff, u.is_superuser, u.is_active = is_admin, is_admin, aktif
            if pw:
                u.set_password(pw)
            u.save()
        staf_grps = Group.objects.filter(name__in=("admin", "manajer", "pimpinan"))
        u.groups.remove(*staf_grps)
        u.groups.add(Group.objects.get_or_create(name=peran)[0])
        _sinkron_email_verified(u, email)
        if no_reg:
            Petugas.objects.update_or_create(user=u, defaults={"no_reg": no_reg})
        elif hasattr(u, "petugas"):
            u.petugas.delete()
    return u


@peran_wajib("admin")
def staf_akun(request):
    User = get_user_model()
    daftar = (User.objects.filter(groups__name__in=("admin", "manajer", "pimpinan"))
              .distinct().select_related("petugas").prefetch_related("groups")
              .order_by("username"))
    baris = []
    for u in daftar:
        peran_u = u.groups.filter(name__in=("admin", "manajer", "pimpinan")).values_list("name", flat=True).first() or "staf"
        baris.append((u, peran_u))
    return render(request, "lsp/staf_akun.html", {"baris": baris})


@peran_wajib("admin")
def staf_akun_buat(request):
    return _simpan_form(
        request, StafAkunForm, judul="Tambah Akun Staf LSP", kembali="staf_akun",
        log_aksi="buat_staf", msg="Akun staf {obj} berhasil dibuat.",
        extra_save=lambda form: _simpan_staf_form(form, None),
    )


@peran_wajib("admin")
def staf_akun_ubah(request, pk):
    User = get_user_model()
    u = get_object_or_404(User, pk=pk, groups__name__in=("admin", "manajer", "pimpinan"))
    return _simpan_form(
        request, StafAkunForm, judul=f"Ubah Akun Staf — {u.username}", kembali="staf_akun",
        log_aksi="ubah_staf", msg="Akun staf {obj} diperbarui.",
        extra_save=lambda form: _simpan_staf_form(form, u), user_obj=u,
    )


@peran_wajib("admin")
def staf_akun_hapus(request, pk):
    User = get_user_model()
    u = get_object_or_404(User, pk=pk, groups__name__in=("admin", "manajer", "pimpinan"))
    if request.method == "POST":
        if u.pk == request.user.pk:
            messages.error(request, "Tidak dapat menghapus akun Anda sendiri yang sedang login.")
            return redirect("staf_akun")
        if u.groups.filter(name="admin").exists() and User.objects.filter(groups__name="admin", is_active=True).exclude(pk=u.pk).count() == 0:
            messages.error(request, "Minimal harus ada satu akun Admin LSP yang aktif.")
            return redirect("staf_akun")
        label = u.username
        with transaction.atomic():
            staf_grps = Group.objects.filter(name__in=("admin", "manajer", "pimpinan"))
            u.groups.remove(*staf_grps)
            if not hasattr(u, "asesi") and not hasattr(u, "asesor") and not u.aduan.exists():
                EmailAddress.objects.filter(user=u).delete()
                u.delete()
            else:
                u.is_staff = False
                u.is_superuser = False
                u.save(update_fields=["is_staff", "is_superuser"])
        _log(request, "hapus_staf", label)
        messages.success(request, f"Akun staf {label} berhasil dihapus dari daftar staf.")
    return redirect("staf_akun")


@peran_wajib("admin")
def asesor_buat(request):
    return _simpan_form(
        request, AsesorForm, judul="Tambah Asesor Kompetensi", kembali="asesor_akun",
        log_aksi="buat_asesor", msg="Asesor {obj} berhasil ditambahkan.",
        extra_save=lambda form: _simpan_asesor_form(form, None),
    )


@peran_wajib("admin")
def asesor_ubah(request, pk):
    prof = get_object_or_404(ProfilAsesor.objects.select_related("user"), pk=pk)
    return _simpan_form(
        request, AsesorForm, judul=f"Ubah Data Asesor — {prof}", kembali="asesor_akun",
        log_aksi="ubah_asesor", msg="Data asesor {obj} diperbarui.",
        extra_save=lambda form: _simpan_asesor_form(form, prof), prof=prof,
    )


@peran_wajib("admin")
def asesor_hapus(request, pk):
    prof = get_object_or_404(ProfilAsesor.objects.select_related("user"), pk=pk)
    if request.method == "POST":
        label = str(prof)
        with transaction.atomic():
            u = prof.user
            grp = Group.objects.filter(name="asesor").first()
            if grp:
                u.groups.remove(grp)
            prof.jadwal.clear()
            prof.delete()
            if not u.is_staff and not u.is_superuser and not hasattr(u, "asesi"):
                u.is_active = False
                u.email = ""
                u.save(update_fields=["is_active", "email"])
                EmailAddress.objects.filter(user=u).delete()
        _log(request, "hapus_asesor", label)
        messages.success(request, f"Asesor {label} berhasil dihapus dari daftar asesor aktif.")
    return redirect("asesor_akun")


@peran_wajib("admin")
def aduan_buat_admin(request):
    def save_a(form):
        a = form.save(commit=False)
        if a.tanggapan and not a.ditangani_oleh_id:
            a.ditangani_oleh = request.user
        a.save()
        return a

    return _simpan_form(request, AdminAduanForm, judul="Tambah Catatan Banding / Keluhan", kembali="aduan",
                        log_aksi="buat_aduan", msg="Catatan banding/keluhan berhasil ditambahkan.", extra_save=save_a)


@peran_wajib("admin")
def aduan_hapus(request, pk):
    a = get_object_or_404(Aduan, pk=pk)
    return _hapus_aman(request, a, kembali="aduan", log_aksi="hapus_aduan",
                       msg_ok="Data banding/keluhan berhasil dihapus.")


# ------------------------------------------------------------------ API publik untuk website LSP
from django.http import JsonResponse  # noqa: E402


def _public_json(payload, max_age=120):
    resp = JsonResponse(payload)
    resp["Cache-Control"] = "no-store" if max_age <= 0 else f"public, max-age={max_age}"
    resp["Access-Control-Allow-Origin"] = "https://lsp.bpvpbelitung.my.id"
    return resp


def api_jadwal(request):
    """Jadwal UJK yang dibuka & ditandai publik (tanpa data pribadi). Dipakai halaman Jadwal website LSP."""
    hari_ini = timezone.localdate()
    qs = (Jadwal.objects.filter(status="buka", publik=True, selesai__gte=hari_ini)
          .select_related("skema", "tuk").order_by("mulai"))
    data = []
    for j in qs:
        sisa = max(j.kuota - j.terisi, 0)
        data.append({
            "id": j.pk,
            "skema": j.skema.nama,
            "jenis_skema": j.skema.jenis,
            "nomor_skema": j.skema.nomor,
            "mulai": j.mulai.isoformat(),
            "selesai": j.selesai.isoformat(),
            "tuk": str(j.tuk) if j.tuk else "",
            "tuk_jenis": j.tuk.get_jenis_display() if j.tuk else "",
            "tuk_alamat": j.tuk.alamat if j.tuk else "",
            "kuota": j.kuota,
            "sisa": sisa,
            "catatan": j.catatan,
            "url_daftar": request.build_absolute_uri(reverse("asesi_daftar", args=[j.pk])),
        })
    return _public_json({"diperbarui": timezone.localtime().isoformat(timespec="seconds"), "jadwal": data}, max_age=120)


def api_skema(request):
    """Daftar skema aktif beserta unit kompetensi, jumlah elemen, dan persyaratan dasar/administratif."""
    q_id = (request.GET.get("id") or "").strip()
    q_nama = (request.GET.get("nama") or "").strip()
    with_elemen = request.GET.get("detail") == "1" or bool(q_id) or bool(q_nama)

    qs = Skema.objects.filter(aktif=True).prefetch_related("unit__elemen", "persyaratan").order_by("urutan", "nama")
    if q_id.isdigit():
        qs = qs.filter(pk=int(q_id))
    elif q_nama:
        qs = qs.filter(nama__iexact=q_nama)

    items = []
    for s in qs:
        units = []
        for u in s.unit.all():
            u_item = {
                "kode": u.kode,
                "judul": u.judul,
                "standar": u.standar,
                "elemen_count": u.elemen.count(),
            }
            if with_elemen:
                u_item["elemen"] = [
                    {
                        "judul": e.judul,
                        "kuk": [k.strip() for k in (e.kuk or "").splitlines() if k.strip()],
                    }
                    for e in u.elemen.all()
                ]
            units.append(u_item)

        syarat_dasar = [p.teks for p in s.persyaratan.all() if p.jenis == "dasar"]
        syarat_admin = [p.teks for p in s.persyaratan.all() if p.jenis == "administratif"]
        items.append({
            "id": s.pk,
            "nama": s.nama,
            "jenis": s.jenis,
            "nomor": s.nomor,
            "dasar": s.dasar,
            "unit_count": len(units),
            "persyaratan_dasar": syarat_dasar,
            "persyaratan_admin": syarat_admin,
            "unit": units,
        })

    return _public_json({"diperbarui": timezone.localtime().isoformat(timespec="seconds"), "skema": items}, max_age=300)


def api_sertifikat(request):
    """Verifikasi keaslian sertifikat kompetensi terbitan LSP P2 BPVP Belitung tanpa data pribadi (NIK/kontak)."""
    q = (request.GET.get("q") or "").strip()
    base_qs = (
        Keputusan.objects.filter(hasil="kompeten")
        .exclude(no_sertifikat="")
        .select_related("pendaftaran__asesi", "pendaftaran__jadwal__skema", "pendaftaran__jadwal__tuk")
        .order_by("-tanggal", "-pk")
    )
    total_terbit = base_qs.count()

    if len(q) < 3:
        return _public_json({
            "query": q,
            "total_terbit": total_terbit,
            "hasil": [],
            "pesan": "Masukkan minimal 3 karakter nomor sertifikat atau nama pemegang sertifikat.",
        }, max_age=0)

    matches = base_qs.filter(
        Q(no_sertifikat__icontains=q) | Q(pendaftaran__asesi__nama_lengkap__icontains=q)
    )[:20]

    hasil = []
    for k in matches:
        p = k.pendaftaran
        hasil.append({
            "no_sertifikat": k.no_sertifikat,
            "nama": p.asesi.nama_lengkap,
            "skema": p.jadwal.skema.nama,
            "jenis_skema": p.jadwal.skema.jenis,
            "nomor_skema": p.jadwal.skema.nomor,
            "tanggal_keputusan": k.tanggal.isoformat(),
            "tuk": str(p.jadwal.tuk) if p.jadwal.tuk else "",
            "status": "Terdaftar / Kompeten",
        })

    return _public_json({
        "query": q,
        "total_terbit": total_terbit,
        "hasil": hasil,
        "pesan": "" if hasil else "Data sertifikat tidak ditemukan pada sistem portal.",
    }, max_age=0)


def api_statistik(request):
    """Ringkasan statistik sertifikasi & kelengkapan ruang lingkup LSP P2 BPVP Belitung."""
    hari_ini = timezone.localdate()
    by_jenis = dict(
        Skema.objects.filter(aktif=True)
        .values_list("jenis")
        .annotate(jml=Count("id"))
    )
    return _public_json({
        "diperbarui": timezone.localtime().isoformat(timespec="seconds"),
        "skema_unik_aktif": Skema.objects.filter(aktif=True).count(),
        "skema_sk_total": 52,
        "unit_aktif": Unit.objects.filter(skema__aktif=True).count(),
        "elemen_aktif": Elemen.objects.filter(unit__skema__aktif=True).count(),
        "persyaratan_aktif": Persyaratan.objects.filter(skema__aktif=True).count(),
        "asesor_aktif": ProfilAsesor.objects.count(),
        "tuk_terdaftar": TUK.objects.count(),
        "jadwal_buka": Jadwal.objects.filter(status="buka", publik=True, selesai__gte=hari_ini).count(),
        "pendaftaran_portal": Pendaftaran.objects.count(),
        "kompeten_portal": Keputusan.objects.filter(hasil="kompeten").count(),
        "sertifikat_terbit": Keputusan.objects.filter(hasil="kompeten").exclude(no_sertifikat="").count(),
        "by_jenis": by_jenis,
        "baseline_2025": {"pelaksanaan": 35, "asesi": 549, "kompeten": 492},
    }, max_age=120)


import io  # noqa: E402
import zipfile  # noqa: E402
from django.http import HttpResponse  # noqa: E402
from django.template.loader import render_to_string  # noqa: E402
from django.utils.text import slugify  # noqa: E402


def _jadwal_boleh_asesor_atau_staf(user, j):
    peran = peran_user(user)
    if peran in STAF:
        return True
    if peran == "asesor":
        prof = getattr(user, "asesor", None)
        return prof is not None and j.asesor.filter(pk=prof.pk).exists()
    return False


def _jadwal_dok_konteks(j, no_surat_override=""):
    peserta = list(
        j.pendaftaran.exclude(status__in=("draft", "batal", "ditolak"))
        .select_related("asesi__user", "asesor__user", "keputusan")
        .order_by("asesi__nama_lengkap")
    )
    n_k = sum(1 for p in peserta if (getattr(p, "keputusan", None) and p.keputusan.hasil == "kompeten") or p.rekomendasi_akhir == "K")
    n_bk = sum(1 for p in peserta if (getattr(p, "keputusan", None) and p.keputusan.hasil == "belum_kompeten") or p.rekomendasi_akhir == "BK")
    return {
        "j": j,
        "sk": j.skema,
        "tuk": j.tuk,
        "asesor_list": list(j.asesor.select_related("user")),
        "peserta": peserta,
        "n_k": n_k,
        "n_bk": n_bk,
        "no_surat": no_surat_override or j.surat_tugas_nomor or f"ST/{j.pk:03d}/LSP-BPVP-BLTG/{j.mulai:%m/%Y}",
    }


@login_required
def jadwal_ak05(request, pk):
    """Form pengisian FR.AK.05 (Laporan Asesmen) & Nomor Surat Tugas Asesor per Jadwal."""
    j = get_object_or_404(Jadwal.objects.select_related("skema", "tuk", "ak05_asesor__user"), pk=pk)
    if not _jadwal_boleh_asesor_atau_staf(request.user, j):
        raise PermissionDenied
    peran = peran_user(request.user)
    boleh_ubah = peran in ("admin", "manajer", "asesor")
    form = AK05Form(request.POST or None, instance=j) if boleh_ubah else None
    if request.method == "POST" and form and form.is_valid():
        obj = form.save(commit=False)
        obj.ak05_dibuat = timezone.now()
        if getattr(request.user, "asesor", None):
            obj.ak05_asesor = request.user.asesor
        obj.save()
        _log(request, "simpan_ak05", f"jadwal #{j.pk}")
        messages.success(request, "Laporan asesmen (FR.AK.05) berhasil disimpan.")
        return redirect("jadwal_ak05", pk=j.pk)
    return render(request, "lsp/jadwal_ak05.html", {
        "form": form,
        "peran": peran,
        **_jadwal_dok_konteks(j),
    })


@login_required
def jadwal_cetak(request, pk, form):
    """Cetak dokumen tingkat jadwal: FR.AK.05, Daftar Hadir, atau Surat Tugas Asesor."""
    if form not in ("ak05", "hadir", "surat-tugas"):
        raise Http404
    j = get_object_or_404(Jadwal.objects.select_related("skema", "tuk", "ak05_asesor__user"), pk=pk)
    if not _jadwal_boleh_asesor_atau_staf(request.user, j):
        raise PermissionDenied
    _log(request, f"cetak_jadwal_{form}", f"jadwal #{j.pk}")
    tpl_map = {
        "ak05": "lsp/cetak_ak05.html",
        "hadir": "lsp/cetak_hadir.html",
        "surat-tugas": "lsp/cetak_surat_tugas.html",
    }
    no_surat = (request.GET.get("no_surat") or "").strip()
    return render(request, tpl_map[form], _jadwal_dok_konteks(j, no_surat_override=no_surat))


@peran_wajib("admin", "manajer")
def jadwal_arsip_zip(request, pk):
    """Ekspor arsip ZIP lengkap untuk satu jadwal UJK (CSV, dokumen jadwal, MUK peserta & lampiran)."""
    j = get_object_or_404(Jadwal.objects.select_related("skema", "tuk", "ak05_asesor__user"), pk=pk)
    _log(request, "ekspor_arsip_zip", f"jadwal #{j.pk}")
    buf = io.BytesIO()
    dok_ctx = _jadwal_dok_konteks(j)

    with zipfile.ZipFile(buf, "w", zipfile.ZIP_DEFLATED) as zf:
        # 0. CSV Rekap
        csv_io = io.StringIO()
        csv_io.write("\ufeff")
        w = csv.writer(csv_io, delimiter=";")
        w.writerow(["No", "No Peserta", "Nama", "Email", "Telepon", "Status", "Asesor", "Rekomendasi Akhir", "Keputusan", "No Sertifikat"])
        for i, p in enumerate(dok_ctx["peserta"], 1):
            kep = getattr(p, "keputusan", None)
            w.writerow([
                i, f"UJK-{j.pk:03d}-{p.pk:04d}", p.asesi.nama_lengkap, p.asesi.user.email,
                p.asesi.telepon, p.get_status_display(), str(p.asesor or ""),
                p.get_rekomendasi_akhir_display() if p.rekomendasi_akhir else "",
                kep.get_hasil_display() if kep else "",
                kep.no_sertifikat if kep else "",
            ])
        zf.writestr("00-rekap-peserta.csv", csv_io.getvalue().encode("utf-8"))

        # 1-3. Dokumen jadwal
        for arc_name, tpl_name in (
            ("01-daftar-hadir.html", "lsp/cetak_hadir.html"),
            ("02-surat-tugas-asesor.html", "lsp/cetak_surat_tugas.html"),
            ("03-FR-AK-05-laporan-asesmen.html", "lsp/cetak_ak05.html"),
        ):
            zf.writestr(arc_name, render_to_string(tpl_name, dok_ctx, request=request).encode("utf-8"))

        # 4. Berkas per peserta
        for i, p in enumerate(dok_ctx["peserta"], 1):
            folder = f"peserta/{i:02d}-{slugify(p.asesi.nama_lengkap) or p.pk}"
            ctx_p = _cetak_konteks_pendaftaran(p, request.user)
            for form_code, fname in (
                ("apl01", "FR-APL-01.html"),
                ("apl02", "FR-APL-02.html"),
                ("ak01", "FR-AK-01.html"),
                ("ak02", "FR-AK-02.html"),
                ("ak03", "FR-AK-03.html"),
                ("kartu", "kartu-peserta.html"),
            ):
                zf.writestr(f"{folder}/{fname}", render_to_string(f"lsp/cetak_{form_code}.html", ctx_p, request=request).encode("utf-8"))
            for dok in p.asesi.dokumen.exclude(status="tolak"):
                try:
                    with dok.berkas.open("rb") as fh:
                        zf.writestr(f"{folder}/dokumen/{dok.jenis}-{dok.nama_asli}", fh.read())
                except Exception:
                    pass
            for bk in p.bukti.all():
                try:
                    with bk.berkas.open("rb") as fh:
                        zf.writestr(f"{folder}/bukti/{bk.pk}-{bk.nama_asli}", fh.read())
                except Exception:
                    pass

    resp = HttpResponse(buf.getvalue(), content_type="application/zip")
    resp["Content-Disposition"] = f'attachment; filename="arsip-jadwal-{j.pk}-{j.mulai:%Y%m%d}.zip"'
    return resp
