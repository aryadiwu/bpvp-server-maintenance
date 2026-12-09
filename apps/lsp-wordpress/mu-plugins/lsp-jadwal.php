<?php
/**
 * Plugin Name: LSP — Jadwal UJK dari Portal
 * Description: Shortcode [lsp_jadwal] (opsional batas="3") menampilkan jadwal uji kompetensi yang dibuka di Portal
 *              Sertifikasi (portal.lsp.bpvpbelitung.my.id/api/jadwal.json). Disimpan sementara 2 menit.
 */
if (!defined('ABSPATH')) {
    exit;
}

function lsp_jadwal_data() {
    $cache = get_transient('lsp_jadwal_api');
    if ($cache !== false) {
        return $cache;
    }
    $r = wp_remote_get('https://portal.lsp.bpvpbelitung.my.id/api/jadwal.json', ['timeout' => 8]);
    if (is_wp_error($r) || wp_remote_retrieve_response_code($r) !== 200) {
        $lama = get_option('lsp_jadwal_api_terakhir');
        return is_array($lama) ? $lama : null;
    }
    $d = json_decode(wp_remote_retrieve_body($r), true);
    if (!is_array($d) || !isset($d['jadwal'])) {
        return null;
    }
    set_transient('lsp_jadwal_api', $d, 120);
    update_option('lsp_jadwal_api_terakhir', $d, false);
    return $d;
}

function lsp_tanggal($iso) {
    $bln = ['', 'Januari', 'Februari', 'Maret', 'April', 'Mei', 'Juni', 'Juli', 'Agustus', 'September', 'Oktober', 'November', 'Desember'];
    $t = explode('-', (string) $iso);
    return count($t) === 3 ? intval($t[2]) . ' ' . $bln[intval($t[1])] . ' ' . $t[0] : esc_html($iso);
}

add_shortcode('lsp_jadwal', function ($atts) {
    $a = shortcode_atts(['batas' => 0], $atts);
    $d = lsp_jadwal_data();
    $portal = 'https://portal.lsp.bpvpbelitung.my.id';
    ob_start();
    echo '<div class="lsp-jadwal">';
    if ($d === null) {
        echo '<div class="lsp-jadwal-kosong-box"><div class="lsp-jadwal-kosong-txt"><strong>Jadwal belum dapat dimuat otomatis.</strong><p>Silakan buka langsung Portal Sertifikasi LSP untuk melihat status pembukaan pendaftaran uji kompetensi terbaru.</p></div><div class="lsp-jadwal-kosong-aksi"><a class="lsp-jadwal-btn-utama" href="' . esc_url($portal) . '">Buka Portal Sertifikasi</a></div></div>';
    } elseif (empty($d['jadwal'])) {
        echo '<div class="lsp-jadwal-kosong-box"><div class="lsp-jadwal-kosong-txt"><strong>Belum Ada Batch Pendaftaran yang Sedang Dibuka</strong><p>Jadwal uji kompetensi berikutnya akan muncul di halaman ini secara otomatis setelah ditetapkan dari Portal (pendaftaran menggunakan Kode Token dari Admin LSP). Sambil menunggu, Anda dapat meninjau persyaratan 52 skema atau membuat akun asesi terlebih dahulu.</p></div><div class="lsp-jadwal-kosong-aksi"><a class="lsp-jadwal-btn-utama" href="/skema-sertifikasi/">Lihat 52 Skema</a><a class="lsp-jadwal-btn-sekunder" href="' . esc_url($portal . '/akun/signup/') . '">Buat Akun Asesi</a></div></div>';
    } else {
        $list = $d['jadwal'];
        if (intval($a['batas']) > 0) {
            $list = array_slice($list, 0, intval($a['batas']));
        }
        foreach ($list as $j) {
            $tgl = lsp_tanggal($j['mulai']);
            if ($j['selesai'] !== $j['mulai']) {
                $tgl .= ' – ' . lsp_tanggal($j['selesai']);
            }
            $penuh = intval($j['sisa']) <= 0;
            echo '<div class="lsp-jadwal-kartu">';
            echo '<div class="lsp-jadwal-badges">';
            echo '<span class="lsp-jadwal-tgl">' . esc_html($tgl) . '</span>';
            if (!empty($j['jenis_skema'])) {
                echo '<span class="lsp-jadwal-pill">' . esc_html($j['jenis_skema']) . '</span>';
            }
            echo '<span class="lsp-jadwal-pill-token">Wajib Kode Token Admin LSP</span>';
            echo '</div>';
            echo '<div class="lsp-jadwal-skema">' . esc_html($j['skema']) . '</div>';
            $info = [];
            if (!empty($j['nomor_skema'])) {
                $info[] = 'No. skema ' . esc_html($j['nomor_skema']);
            }
            $tuk_lbl = $j['tuk'] ?: 'akan diumumkan';
            if (!empty($j['tuk_jenis'])) {
                $tuk_lbl .= ' (' . $j['tuk_jenis'] . ')';
            }
            $info[] = 'TUK: ' . esc_html($tuk_lbl);
            $info[] = $penuh ? '<b>Kuota penuh</b>' : 'Sisa kuota <b>' . intval($j['sisa']) . '</b> dari ' . intval($j['kuota']);
            echo '<div class="lsp-jadwal-info">' . implode(' · ', $info) . '</div>';
            if (!empty($j['catatan'])) {
                echo '<div class="lsp-jadwal-note">' . esc_html($j['catatan']) . '</div>';
            }
            if (!$penuh) {
                echo '<a class="lsp-jadwal-daftar" data-lsp-daftar href="' . esc_url($j['url_daftar']) . '">Daftar</a>';
            }
            echo '</div>';
        }
    }
    echo '</div>';
    return ob_get_clean();
});

add_action('wp_head', function () { ?>
<style>
.lsp-jadwal{display:grid;gap:14px;margin:8px 0 20px}
.lsp-jadwal-kartu{
  position:relative;
  background:var(--lsp-glass,rgba(255,255,255,0.68));
  backdrop-filter:blur(16px) saturate(185%);-webkit-backdrop-filter:blur(16px) saturate(185%);
  border:1.5px solid var(--lsp-glass-border,rgba(255,255,255,0.85));
  border-left:5px solid #163B57;
  border-radius:18px;
  padding:16px 132px 16px 20px;
  box-shadow:var(--lsp-glass-shadow,0 10px 28px rgba(10,34,56,0.12));
}
.lsp-jadwal-badges{display:flex;flex-wrap:wrap;align-items:center;gap:8px;margin-bottom:4px}
.lsp-jadwal-tgl{font-size:.82rem;font-weight:700;color:#8a6d00;text-transform:uppercase;letter-spacing:.03em}
.lsp-jadwal-pill{font-size:11.5px;font-weight:700;padding:2px 9px;border-radius:999px;background:rgba(22,59,87,0.12);color:#163B57}
.lsp-jadwal-pill-token{font-size:11.5px;font-weight:700;padding:2px 9px;border-radius:999px;background:rgba(242,183,5,0.22);color:#6e4f00}
.lsp-jadwal-skema{font-size:1.1rem;font-weight:800;color:#163B57;margin:2px 0}
.lsp-jadwal-info{font-size:.9rem;color:#2D475C}
.lsp-jadwal-note{font-size:.84rem;color:#475569;margin-top:4px}
.lsp-jadwal-daftar{
  position:absolute;right:18px;top:50%;transform:translateY(-50%);
  background:#F2B705;color:#1a1a1a!important;
  font-weight:700;padding:10px 22px;border-radius:999px;text-decoration:none!important;
  box-shadow:0 8px 18px rgba(242,183,5,0.28);
}
.lsp-jadwal-daftar:hover{background:#d9a404}
.lsp-jadwal-kosong-box{
  display:flex;flex-wrap:wrap;gap:16px;align-items:center;justify-content:space-between;
  background:rgba(255,247,224,0.78);
  backdrop-filter:blur(14px) saturate(170%);-webkit-backdrop-filter:blur(14px) saturate(170%);
  border:1.5px solid rgba(242,183,5,0.65);border-left:5px solid #F2B705;
  padding:18px 22px;border-radius:18px;
}
.lsp-jadwal-kosong-txt{flex:1 1 360px}
.lsp-jadwal-kosong-txt strong{display:block;color:#163B57;font-size:16px;margin-bottom:4px}
.lsp-jadwal-kosong-txt p{margin:0;font-size:14.5px;color:#2D475C}
.lsp-jadwal-kosong-aksi{display:flex;flex-wrap:wrap;gap:10px}
.lsp-jadwal-btn-utama{background:#163B57;color:#fff!important;font-weight:700;padding:10px 18px;border-radius:999px;text-decoration:none!important;font-size:14px}
.lsp-jadwal-btn-utama:hover{background:#0A2132}
.lsp-jadwal-btn-sekunder{background:rgba(255,255,255,0.75);color:#163B57!important;border:1.5px solid #163B57;font-weight:700;padding:9px 17px;border-radius:999px;text-decoration:none!important;font-size:14px}
.lsp-jadwal-btn-sekunder:hover{background:#163B57;color:#fff!important}
@media (max-width:600px){.lsp-jadwal-kartu{padding:16px}.lsp-jadwal-daftar{position:static;transform:none;display:inline-block;margin-top:10px}}
</style>
<?php }, 32);
