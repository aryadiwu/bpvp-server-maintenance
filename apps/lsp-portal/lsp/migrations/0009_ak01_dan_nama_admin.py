from django.db import migrations, models
import django.db.models.deletion


class Migration(migrations.Migration):

    dependencies = [
        ("lsp", "0008_token_pendaftaran"),
    ]

    operations = [
        migrations.AddField(
            model_name="pendaftaran",
            name="nama_admin_apl01",
            field=models.CharField(blank=True, max_length=150, verbose_name="Nama Admin LSP (tampil di PDF FR.APL.01)"),
        ),
        migrations.AddField(
            model_name="pendaftaran",
            name="no_reg_admin_apl01",
            field=models.CharField(blank=True, max_length=60, verbose_name="No. Reg Admin LSP (opsional)"),
        ),
        migrations.AddField(
            model_name="pendaftaran",
            name="ak01_bukti",
            field=models.JSONField(blank=True, default=list, verbose_name="Bukti yang akan dikumpulkan (FR.AK.01)"),
        ),
        migrations.AddField(
            model_name="pendaftaran",
            name="ak01_bukti_lain",
            field=models.CharField(blank=True, max_length=200, verbose_name="Bukti lainnya (FR.AK.01)"),
        ),
        migrations.AddField(
            model_name="pendaftaran",
            name="ak01_tanggal",
            field=models.DateField(blank=True, null=True, verbose_name="Tanggal pelaksanaan asesmen (FR.AK.01)"),
        ),
        migrations.AddField(
            model_name="pendaftaran",
            name="ak01_waktu",
            field=models.CharField(blank=True, max_length=60, verbose_name="Waktu pelaksanaan (FR.AK.01)"),
        ),
        migrations.AddField(
            model_name="pendaftaran",
            name="ak01_tuk",
            field=models.ForeignKey(blank=True, null=True, on_delete=django.db.models.deletion.SET_NULL, related_name="ak01", to="lsp.tuk", verbose_name="TUK pelaksanaan (FR.AK.01)"),
        ),
        migrations.AddField(
            model_name="pendaftaran",
            name="ak01_asesor_setuju",
            field=models.BooleanField(default=False, verbose_name="Pernyataan kerahasiaan Asesor (FR.AK.01)"),
        ),
        migrations.AddField(
            model_name="pendaftaran",
            name="ak01_tgl_asesor",
            field=models.DateTimeField(blank=True, null=True, verbose_name="Tanggal persetujuan Asesor (FR.AK.01)"),
        ),
        migrations.AddField(
            model_name="pendaftaran",
            name="ak01_asesi_banding",
            field=models.BooleanField(default=False, verbose_name="Asesi mendapat penjelasan hak & prosedur banding (FR.AK.01)"),
        ),
        migrations.AddField(
            model_name="pendaftaran",
            name="ak01_asesi_setuju",
            field=models.BooleanField(default=False, verbose_name="Persetujuan asesmen & kerahasiaan Asesi (FR.AK.01)"),
        ),
        migrations.AddField(
            model_name="pendaftaran",
            name="ak01_tgl_asesi",
            field=models.DateTimeField(blank=True, null=True, verbose_name="Tanggal persetujuan Asesi (FR.AK.01)"),
        ),
    ]
