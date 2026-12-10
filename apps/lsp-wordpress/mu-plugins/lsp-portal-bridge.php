<?php
/**
 * Plugin Name: LSP — Portal Bridge, Verifikasi Sertifikat, Unduhan, Statistik & FAQ
 * Description: Integrasi data Portal Sertifikasi (API JSON + proxy AJAX) serta shortcode [lsp_verifikasi_sertifikat], [lsp_statistik_portal], [lsp_pusat_unduhan], dan [lsp_faq].
 */
if (!defined('ABSPATH')) {
    exit;
}

define('LSP_PORTAL_BASE', 'https://portal.lsp.bpvpbelitung.my.id');

function lsp_portal_fetch($path, $transient_key = '', $ttl = 120) {
    if ($transient_key && $ttl > 0) {
        $cached = get_transient($transient_key);
        if ($cached !== false) {
            return $cached;
        }
    }
    $url = LSP_PORTAL_BASE . $path;
    $resp = wp_remote_get($url, ['timeout' => 8]);
    if (is_wp_error($resp) || wp_remote_retrieve_response_code($resp) !== 200) {
        if ($transient_key) {
            $fallback = get_option($transient_key . '_last');
            return is_array($fallback) ? $fallback : null;
        }
        return null;
    }
    $data = json_decode(wp_remote_retrieve_body($resp), true);
    if (!is_array($data)) {
        return null;
    }
    if ($transient_key && $ttl > 0) {
        set_transient($transient_key, $data, $ttl);
        update_option($transient_key . '_last', $data, false);
    }
    return $data;
}

function lsp_skema_norm_variants($title) {
    $t = html_entity_decode(trim((string) $title), ENT_QUOTES, 'UTF-8');
    $t = preg_replace('/^\d+\.\s*/u', '', $t);
    $t = preg_replace('/^Skema\s+Sertifikasi\s+/iu', '', $t);
    $v1 = mb_strtolower(trim($t), 'UTF-8');
    $t2 = preg_replace('/^(Okupasi|Klaster|KKNI)\s+/iu', '', $t);
    $t2 = preg_replace('/^Nasional\s+(Okupasi|Klaster|KKNI)\s+/iu', '', $t2);
    $v2 = mb_strtolower(trim($t2), 'UTF-8');
    return array_values(array_unique(array_filter([$v1, $v2])));
}

add_action('wp_ajax_lsp_cek_sertifikat', 'lsp_ajax_cek_sertifikat');
add_action('wp_ajax_nopriv_lsp_cek_sertifikat', 'lsp_ajax_cek_sertifikat');
function lsp_ajax_cek_sertifikat() {
    $q = isset($_GET['q']) ? sanitize_text_field(wp_unslash($_GET['q'])) : '';
    $q = trim($q);
    if (mb_strlen($q, 'UTF-8') < 3) {
        wp_send_json_success([
            'query' => $q,
            'total_terbit' => 0,
            'hasil' => [],
            'pesan' => 'Masukkan minimal 3 karakter nomor sertifikat atau nama pemegang sertifikat.',
        ]);
    }
    $data = lsp_portal_fetch('/api/sertifikat.json?q=' . rawurlencode($q), '', 0);
    if (!$data) {
        wp_send_json_error(['pesan' => 'Portal sertifikasi sedang tidak dapat dihubungi. Silakan coba beberapa saat lagi atau hubungi sekretariat.'], 503);
    }
    wp_send_json_success($data);
}

add_action('wp_ajax_lsp_skema_detail', 'lsp_ajax_skema_detail');
add_action('wp_ajax_nopriv_lsp_skema_detail', 'lsp_ajax_skema_detail');
function lsp_ajax_skema_detail() {
    $nama = isset($_GET['nama']) ? sanitize_text_field(wp_unslash($_GET['nama'])) : '';
    $list = lsp_portal_fetch('/api/skema.json', 'lsp_skema_list_api', 300);
    if (!$list || empty($list['skema'])) {
        wp_send_json_error(['pesan' => 'Data detail skema dari Portal belum tersedia saat ini.'], 503);
    }
    $targets = lsp_skema_norm_variants($nama);
    $matched_id = 0;
    foreach ($list['skema'] as $s) {
        $cand = mb_strtolower(trim($s['nama']), 'UTF-8');
        if (in_array($cand, $targets, true)) {
            $matched_id = intval($s['id']);
            break;
        }
    }
    if (!$matched_id) {
        foreach ($list['skema'] as $s) {
            $cand = mb_strtolower(trim($s['nama']), 'UTF-8');
            foreach ($targets as $t) {
                if ($t !== '' && (strpos($cand, $t) !== false || strpos($t, $cand) !== false)) {
                    $matched_id = intval($s['id']);
                    break 2;
                }
            }
        }
    }
    if (!$matched_id) {
        wp_send_json_error(['pesan' => 'Rincian MUK untuk skema ini belum ditautkan di Portal.'], 404);
    }
    $detail = lsp_portal_fetch('/api/skema.json?id=' . $matched_id . '&detail=1', 'lsp_skema_det_' . $matched_id, 600);
    if (!$detail || empty($detail['skema'][0])) {
        wp_send_json_error(['pesan' => 'Gagal memuat detail MUK skema dari Portal.'], 503);
    }
    wp_send_json_success($detail['skema'][0]);
}

add_shortcode('lsp_verifikasi_sertifikat', function () {
    $stat = lsp_portal_fetch('/api/statistik.json', 'lsp_stat_api', 120);
    $total_terbit = is_array($stat) ? intval($stat['sertifikat_terbit'] ?? 0) : 0;
    $ajax_url = admin_url('admin-ajax.php');
    ob_start();
    ?>
<div class="lsp-verify-wrap">
  <div class="lsp-glass-panel">
    <div class="lsp-verify-head">
      <div>
        <h3>Pencarian Keaslian Sertifikat Kompetensi</h3>
        <p class="lsp-muted-p">Masukkan Nomor Sertifikat / Nomor Registrasi BNSP atau Nama Pemegang Sertifikat (minimal 3 karakter) untuk memverifikasi status kompetensi resmi terbitan LSP P2 BPVP Belitung.</p>
      </div>
      <span class="lsp-pill-info">Tercatat di Portal: <strong><?php echo number_format($total_terbit, 0, ',', '.'); ?></strong> sertifikat</span>
    </div>
    <form id="lsp-verify-form" class="lsp-verify-form" action="javascript:void(0);">
      <input type="search" id="lsp-verify-q" minlength="3" required placeholder="Contoh: BNSP-2026-... atau Nama Lengkap Pemegang Sertifikat" aria-label="Nomor sertifikat atau nama pemegang sertifikat">
      <button type="submit" class="lsp-btn-primary" id="lsp-verify-btn">Verifikasi Sekarang</button>
    </form>
    <div id="lsp-verify-status" class="lsp-verify-status" aria-live="polite"></div>
    <div id="lsp-verify-results" class="lsp-verify-results"></div>
  </div>
  <div class="lsp-glass-notice">
    <strong>Catatan Verifikasi Sertifikat Lama / Arsip:</strong> Sertifikat kompetensi yang diterbitkan sebelum migrasi sistem Portal daring (mis. tahun 2023–2025) dapat diverifikasi langsung melalui Sekretariat LSP P2 BPVP Belitung di telepon <a href="tel:+627199305160">(0719) 9305160</a> atau email <a href="mailto:lspp2bpvpbelitung@gmail.com">lspp2bpvpbelitung@gmail.com</a> dengan melampirkan nomor registrasi sertifikat. Demi perlindungan data pribadi, layanan verifikasi publik tidak menampilkan NIK maupun kontak pemegang sertifikat.
  </div>
</div>
<script>
(function(){
  var form = document.getElementById('lsp-verify-form');
  var inp = document.getElementById('lsp-verify-q');
  var btn = document.getElementById('lsp-verify-btn');
  var statusEl = document.getElementById('lsp-verify-status');
  var resEl = document.getElementById('lsp-verify-results');
  if (!form || !inp) return;

  function esc(s) {
    return String(s || '').replace(/[&<>"']/g, function(c){
      return {'&':'&amp;','<':'&lt;','>':'&gt;','"':'&quot;',"'":'&#39;'}[c];
    });
  }

  form.addEventListener('submit', function(e){
    e.preventDefault();
    var q = inp.value.trim();
    resEl.innerHTML = '';
    if (q.length < 3) {
      statusEl.innerHTML = '<div class="lsp-alert-warn">Masukkan minimal 3 karakter nomor sertifikat atau nama.</div>';
      return;
    }
    btn.disabled = true;
    btn.textContent = 'Memeriksa...';
    statusEl.innerHTML = '<div class="lsp-alert-info">Memeriksa basis data Portal Sertifikasi LSP P2 BPVP Belitung...</div>';
    fetch('<?php echo esc_url($ajax_url); ?>?action=lsp_cek_sertifikat&q=' + encodeURIComponent(q))
      .then(function(r){ return r.json(); })
      .then(function(payload){
        if (!payload || !payload.success) {
          var msg = (payload && payload.data && payload.data.pesan) ? payload.data.pesan : 'Terjadi kendala saat memeriksa sertifikat.';
          statusEl.innerHTML = '<div class="lsp-alert-warn">' + esc(msg) + '</div>';
          return;
        }
        var d = payload.data;
        if (!d.hasil || !d.hasil.length) {
          var extra = (d.total_terbit === 0)
            ? ' Saat ini belum ada sertifikat yang diterbitkan melalui Portal daring baru; untuk verifikasi sertifikat terbitan 2023–2025 silakan hubungi Sekretariat LSP.'
            : ' Pastikan penulisan nomor sertifikat atau nama lengkap sudah sesuai.';
          statusEl.innerHTML = '<div class="lsp-alert-warn"><strong>Tidak ditemukan.</strong> ' + esc(d.pesan || 'Data sertifikat tidak ditemukan.') + extra + '</div>';
          return;
        }
        statusEl.innerHTML = '<div class="lsp-alert-ok">Ditemukan <strong>' + d.hasil.length + '</strong> data sertifikat terdaftar.</div>';
        resEl.innerHTML = d.hasil.map(function(item){
          return '<div class="lsp-cert-card">'
            + '<div class="lsp-cert-top"><span class="lsp-cert-badge">' + esc(item.status) + '</span><span class="lsp-cert-date">Terbit: ' + esc(item.tanggal_keputusan) + '</span></div>'
            + '<div class="lsp-cert-name">' + esc(item.nama) + '</div>'
            + '<div class="lsp-cert-meta"><strong>No. Sertifikat:</strong> <code>' + esc(item.no_sertifikat) + '</code></div>'
            + '<div class="lsp-cert-meta"><strong>Skema:</strong> ' + esc(item.skema) + (item.nomor_skema ? ' (' + esc(item.nomor_skema) + ')' : '') + '</div>'
            + (item.tuk ? '<div class="lsp-cert-meta"><strong>TUK:</strong> ' + esc(item.tuk) + '</div>' : '')
            + '</div>';
        }).join('');
      })
      .catch(function(){
        statusEl.innerHTML = '<div class="lsp-alert-warn">Koneksi ke server verifikasi terganggu. Silakan coba kembali.</div>';
      })
      .finally(function(){
        btn.disabled = false;
        btn.textContent = 'Verifikasi Sekarang';
      });
  });
})();
</script>
    <?php
    return ob_get_clean();
});

add_shortcode('lsp_statistik_portal', function () {
    $d = lsp_portal_fetch('/api/statistik.json', 'lsp_stat_api', 120);
    $skema_sk = $d ? intval($d['skema_sk_total'] ?? 52) : 52;
    $skema_unik = $d ? intval($d['skema_unik_aktif'] ?? 48) : 48;
    $unit = $d ? intval($d['unit_aktif'] ?? 366) : 366;
    $elemen = $d ? intval($d['elemen_aktif'] ?? 1083) : 1083;
    $syarat = $d ? intval($d['persyaratan_aktif'] ?? 188) : 188;
    $asesor = $d ? intval($d['asesor_aktif'] ?? 41) : 41;
    $jadwal_buka = $d ? intval($d['jadwal_buka'] ?? 0) : 0;
    $sertifikat_portal = $d ? intval($d['sertifikat_terbit'] ?? 0) : 0;
    $base_uji = $d && isset($d['baseline_2025']['pelaksanaan']) ? intval($d['baseline_2025']['pelaksanaan']) : 35;
    $base_asesi = $d && isset($d['baseline_2025']['asesi']) ? intval($d['baseline_2025']['asesi']) : 549;
    $base_komp = $d && isset($d['baseline_2025']['kompeten']) ? intval($d['baseline_2025']['kompeten']) : 492;
    $persen = $base_asesi > 0 ? round(($base_komp / $base_asesi) * 100, 1) : 0;

    ob_start();
    ?>
<div class="lsp-stat-section">
  <h3 class="lsp-subhead">Kapasitas Ruang Lingkup &amp; Perangkat Asesmen (Sinkron Portal)</h3>
  <div class="lsp-stat-strip">
    <div class="lsp-stat-box"><span class="lsp-stat-num"><?php echo $skema_sk; ?></span><span class="lsp-stat-lbl">Nomor Skema SK (<?php echo $skema_unik; ?> Unik)</span></div>
    <div class="lsp-stat-box"><span class="lsp-stat-num"><?php echo number_format($unit, 0, ',', '.'); ?></span><span class="lsp-stat-lbl">Unit Kompetensi Aktif</span></div>
    <div class="lsp-stat-box"><span class="lsp-stat-num"><?php echo number_format($elemen, 0, ',', '.'); ?></span><span class="lsp-stat-lbl">Elemen MUK Terstruktur</span></div>
    <div class="lsp-stat-box"><span class="lsp-stat-num"><?php echo number_format($syarat, 0, ',', '.'); ?></span><span class="lsp-stat-lbl">Butir Persyaratan Dasar</span></div>
    <div class="lsp-stat-box"><span class="lsp-stat-num"><?php echo $asesor; ?></span><span class="lsp-stat-lbl">Asesor Terdaftar di Portal</span></div>
    <div class="lsp-stat-box"><span class="lsp-stat-num">7</span><span class="lsp-stat-lbl">TUK Sewaktu Kab. Belitung</span></div>
  </div>
  <h3 class="lsp-subhead" style="margin-top:22px">Rekapitulasi Capaian Uji Kompetensi &amp; Status Portal Live</h3>
  <div class="lsp-stat-strip">
    <div class="lsp-stat-box"><span class="lsp-stat-num"><?php echo $base_uji; ?></span><span class="lsp-stat-lbl">Pelaksanaan Uji (2025)</span></div>
    <div class="lsp-stat-box"><span class="lsp-stat-num"><?php echo $base_asesi; ?></span><span class="lsp-stat-lbl">Asesi Mengikuti Uji (2025)</span></div>
    <div class="lsp-stat-box"><span class="lsp-stat-num"><?php echo $base_komp; ?></span><span class="lsp-stat-lbl">Asesi Kompeten (<?php echo $persen; ?>%)</span></div>
    <div class="lsp-stat-box"><span class="lsp-stat-num"><?php echo $jadwal_buka; ?></span><span class="lsp-stat-lbl">Batch Jadwal Terbuka Kini</span></div>
    <div class="lsp-stat-box"><span class="lsp-stat-num"><?php echo $sertifikat_portal; ?></span><span class="lsp-stat-lbl">Sertifikat Tercatat Portal</span></div>
  </div>
</div>
    <?php
    return ob_get_clean();
});

add_shortcode('lsp_pusat_unduhan', function () {
    $docs = [
        [
            'judul' => 'Panduan Pendaftaran Asesi & Alur Portal (Token, APL.01, APL.02, AK.01)',
            'kategori' => 'Panduan Peserta',
            'desc' => 'Langkah lengkap registrasi akun di Portal Sertifikasi, penggunaan Kode Token dari Admin LSP, kelengkapan dokumen wajib, serta pengisian 3 formulir awal.',
            'file' => 'Panduan-Pendaftaran-Asesi-LSP-P2-BPVP-Belitung.pdf',
        ],
        [
            'judul' => 'Ringkasan 52 Skema Sertifikasi Aktif (KEP. 4078/BNSP/XI/2026)',
            'kategori' => 'Ruang Lingkup',
            'desc' => 'Daftar lengkap 52 nomor skema sertifikasi kompetensi (Okupasi, Klaster, KKNI) beserta jumlah unit kompetensi berdasarkan SK BNSP terbaru.',
            'file' => 'Ringkasan-52-Skema-Sertifikasi-KEP-4078-BNSP-XI-2026.pdf',
        ],
        [
            'judul' => 'Prosedur Banding, Keluhan & Perlindungan Ketidakberpihakan',
            'kategori' => 'Penjaminan Mutu',
            'desc' => 'Tata cara pengajuan banding atas keputusan sertifikasi dan penyampaian keluhan layanan secara objektif, rahasia, dan bebas benturan kepentingan.',
            'file' => 'Prosedur-Banding-dan-Keluhan-LSP-P2-BPVP-Belitung.pdf',
        ],
        [
            'judul' => 'Ketentuan Penggunaan Sertifikat Kompetensi & Logo BNSP',
            'kategori' => 'Kepatuhan Pemegang Sertifikat',
            'desc' => 'Hak, kewajiban, larangan penyalahgunaan, serta ketentuan pembekuan dan pencabutan sertifikat kompetensi kerja.',
            'file' => 'Ketentuan-Penggunaan-Sertifikat-LSP-P2-BPVP-Belitung.pdf',
        ],
    ];
    $base_dir = WP_CONTENT_DIR . '/uploads/lsp-dokumen/';
    $base_url = content_url('/uploads/lsp-dokumen/');
    ob_start();
    echo '<div class="lsp-dl-grid">';
    foreach ($docs as $doc) {
        $fpath = $base_dir . $doc['file'];
        $exists = file_exists($fpath);
        $size_kb = $exists ? max(1, round(filesize($fpath) / 1024)) . ' KB' : 'PDF';
        $url = $base_url . $doc['file'];
        echo '<article class="lsp-card lsp-dl-card">';
        echo '<div class="lsp-dl-top"><span class="lsp-pill-info">' . esc_html($doc['kategori']) . '</span><span class="lsp-dl-size">PDF · ' . esc_html($size_kb) . '</span></div>';
        echo '<h3>' . esc_html($doc['judul']) . '</h3>';
        echo '<p>' . esc_html($doc['desc']) . '</p>';
        echo '<div class="lsp-dl-actions">';
        if ($exists) {
            echo '<a class="lsp-btn-primary" href="' . esc_url($url) . '" target="_blank" rel="noopener">Lihat / Unduh PDF</a>';
        } else {
            echo '<span class="lsp-muted-p">Dokumen sedang disiapkan.</span>';
        }
        echo '</div></article>';
    }
    echo '</div>';
    return ob_get_clean();
});

add_shortcode('lsp_faq', function () {
    $faqs = [
        [
            'kat' => 'Pendaftaran & Token',
            'q' => 'Siapa saja yang dapat mengikuti sertifikasi di LSP P2 BPVP Belitung?',
            'a' => 'Sebagai Lembaga Sertifikasi Profesi Pihak Kedua (LSP P2), layanan sertifikasi diselenggarakan bagi peserta/alumni pelatihan berbasis kompetensi BPVP Belitung serta lembaga pelatihan/jejaring kerja sesuai ruang lingkup dan ketentuan program yang berlaku.',
        ],
        [
            'kat' => 'Pendaftaran & Token',
            'q' => 'Apakah saya bisa mendaftar dan masuk Portal memakai No. HP (tanpa Google/Email)?',
            'a' => 'Bisa. Pada halaman atau pop-up Masuk/Daftar Portal Sertifikasi, Anda dapat memilih Google, Email, atau No. HP. Pendaftaran memakai No. HP mengirimkan kode OTP 6 digit via WhatsApp ke nomor Anda untuk verifikasi secara gratis, lalu Anda dapat masuk menggunakan No. HP + OTP WhatsApp maupun No. HP + Kata Sandi, serta mereset kata sandi via OTP WhatsApp.',
        ],
        [
            'kat' => 'Pendaftaran & Token',
            'q' => 'Bagaimana cara mendapatkan Kode Token Pendaftaran?',
            'a' => 'Setiap jadwal uji kompetensi memiliki Kode Token unik sekali pakai yang dikelola oleh Admin LSP. Token dibagikan kepada peserta batch terkait oleh instruktur/Admin LSP sebelum masa pendaftaran daring dibuka, atau dapat dikonfirmasi melalui Sekretariat LSP di (0719) 9305160.',
        ],
        [
            'kat' => 'Pendaftaran & Token',
            'q' => 'Apakah peserta wajib membayar biaya pendaftaran uji kompetensi?',
            'a' => 'Bagi peserta program Pelatihan Berbasis Kompetensi (PBK) / APBN di BPVP Belitung, penyelenggaraan uji kompetensi mengikuti pembiayaan program resmi sesuai ketentuan yang berlaku. Informasi detail tiap batch disampaikan saat pembukaan jadwal.',
        ],
        [
            'kat' => 'Pendaftaran & Token',
            'q' => 'Dokumen apa saja yang wajib disiapkan sebelum mengisi FR.APL.01?',
            'a' => 'Siapkan pindaian/foto yang jelas untuk KTP, pasfoto terbaru, ijazah terakhir, serta sertifikat atau surat keterangan telah mengikuti pelatihan kompetensi yang sesuai dengan skema yang dipilih.',
        ],
        [
            'kat' => 'Formulir MUK',
            'q' => 'Apa perbedaan FR.APL.01, FR.APL.02, dan FR.AK.01 di Portal?',
            'a' => 'FR.APL.01 adalah formulir permohonan sertifikasi dan kelengkapan administrasi (diverifikasi Admin LSP). FR.APL.02 adalah asesmen mandiri terhadap unit/elemen kompetensi skema (ditinjau Asesor). FR.AK.01 adalah persetujuan jadwal, metode, TUK, dan kerahasiaan asesmen yang disepakati bersama Asesor dan Asesi.',
        ],
        [
            'kat' => 'Uji & Sertifikat',
            'q' => 'Bagaimana pelaksanaan uji kompetensi dan penentuan TUK?',
            'a' => 'Uji kompetensi dilaksanakan secara tatap muka di Tempat Uji Kompetensi (TUK) terverifikasi (seperti Workshop di lingkungan BPVP Belitung, Kec. Sijuk) sesuai jadwal yang disepakati pada FR.AK.01.',
        ],
        [
            'kat' => 'Uji & Sertifikat',
            'q' => 'Bagaimana jika hasil asesmen saya dinyatakan Belum Kompeten (BK)?',
            'a' => 'Asesi yang dinyatakan Belum Kompeten pada unit tertentu berhak mendapatkan umpan balik dari asesor dan dapat mengikuti asesmen ulang sesuai ketentuan/program yang dijadwalkan oleh LSP P2 BPVP Belitung.',
        ],
        [
            'kat' => 'Uji & Sertifikat',
            'q' => 'Bagaimana perusahaan/HRD mengecek keaslian sertifikat kompetensi?',
            'a' => 'Gunakan halaman Verifikasi Sertifikat di website ini dengan memasukkan nomor sertifikat atau nama pemegang sertifikat. Untuk sertifikat terbitan lama sebelum sistem portal daring, silakan konfirmasi ke lspp2bpvpbelitung@gmail.com atau (0719) 9305160.',
        ],
        [
            'kat' => 'Banding & Layanan',
            'q' => 'Bagaimana cara mengajukan banding atas keputusan asesmen atau keluhan layanan?',
            'a' => 'Asesi yang sudah memiliki akun Portal dapat langsung mengirim banding atau keluhan melalui menu Banding/Keluhan (/aduan/) di Portal Sertifikasi. Penanganan dilakukan secara independen oleh personel yang tidak terlibat dalam keputusan yang dibanding.',
        ],
    ];
    ob_start();
    ?>
<div class="lsp-faq-wrap">
  <div class="lsp-glass-panel lsp-faq-controls">
    <input type="search" id="lsp-faq-search" placeholder="Cari pertanyaan (mis. token, APL.01, banding, sertifikat, biaya)..." aria-label="Cari FAQ">
    <div class="lsp-faq-cats" role="group" aria-label="Filter kategori FAQ">
      <button type="button" class="lsp-filter-btn is-active" data-faq-cat="ALL">Semua</button>
      <button type="button" class="lsp-filter-btn" data-faq-cat="Pendaftaran & Token">Pendaftaran &amp; Token</button>
      <button type="button" class="lsp-filter-btn" data-faq-cat="Formulir MUK">Formulir MUK</button>
      <button type="button" class="lsp-filter-btn" data-faq-cat="Uji & Sertifikat">Uji &amp; Sertifikat</button>
      <button type="button" class="lsp-filter-btn" data-faq-cat="Banding & Layanan">Banding &amp; Layanan</button>
    </div>
  </div>
  <div id="lsp-faq-empty" class="lsp-alert-warn" hidden>Tidak ada pertanyaan yang cocok dengan kata kunci tersebut.</div>
  <div class="lsp-faq-list" id="lsp-faq-list">
    <?php foreach ($faqs as $i => $f): ?>
      <details class="lsp-skema-card lsp-faq-item" data-cat="<?php echo esc_attr($f['kat']); ?>" data-search="<?php echo esc_attr(mb_strtolower($f['kat'] . ' ' . $f['q'] . ' ' . $f['a'], 'UTF-8')); ?>"<?php echo $i === 0 ? ' open' : ''; ?>>
        <summary class="lsp-skema-summary">
          <span class="lsp-skema-title"><?php echo esc_html($f['q']); ?></span>
          <span class="lsp-skema-badges"><span class="lsp-badge lsp-badge-okupasi"><?php echo esc_html($f['kat']); ?></span></span>
        </summary>
        <div class="lsp-skema-body"><p style="margin:0"><?php echo esc_html($f['a']); ?></p></div>
      </details>
    <?php endforeach; ?>
  </div>
</div>
<script>
(function(){
  var inp = document.getElementById('lsp-faq-search');
  var btns = Array.prototype.slice.call(document.querySelectorAll('[data-faq-cat]'));
  var items = Array.prototype.slice.call(document.querySelectorAll('.lsp-faq-item'));
  var empty = document.getElementById('lsp-faq-empty');
  if (!items.length) return;
  var activeCat = 'ALL';

  function filterFaq() {
    var q = (inp ? inp.value : '').trim().toLowerCase();
    var shown = 0;
    items.forEach(function(el){
      var okCat = (activeCat === 'ALL' || el.getAttribute('data-cat') === activeCat);
      var okQ = (!q || (el.getAttribute('data-search') || '').indexOf(q) !== -1);
      var match = okCat && okQ;
      el.hidden = !match;
      if (match) { shown++; if (q) el.open = true; }
    });
    if (empty) empty.hidden = shown > 0;
  }

  if (inp) inp.addEventListener('input', filterFaq);
  btns.forEach(function(b){
    b.addEventListener('click', function(){
      activeCat = b.getAttribute('data-faq-cat') || 'ALL';
      btns.forEach(function(x){ x.classList.toggle('is-active', x === b); });
      filterFaq();
    });
  });
})();
</script>
    <?php
    return ob_get_clean();
});

add_action('wp_head', function () {
    ?>
<style>
.lsp-glass-panel{
  background:var(--lsp-glass);
  backdrop-filter:blur(18px) saturate(195%);
  -webkit-backdrop-filter:blur(18px) saturate(195%);
  border:1.5px solid var(--lsp-glass-border);
  border-radius:var(--lsp-radius);
  box-shadow:var(--lsp-glass-shadow);
  padding:22px 24px;
  margin:18px 0;
}
.lsp-glass-notice{
  background:rgba(255,247,224,0.72);
  backdrop-filter:blur(14px) saturate(170%);
  -webkit-backdrop-filter:blur(14px) saturate(170%);
  border:1.5px solid rgba(242,183,5,0.65);
  border-left:5px solid var(--lsp-gold);
  border-radius:16px;
  padding:16px 20px;
  margin:16px 0;
  font-size:14.5px;
  color:var(--lsp-text);
}
.lsp-verify-head{display:flex;justify-content:space-between;align-items:flex-start;gap:14px;flex-wrap:wrap;margin-bottom:14px}
.lsp-verify-head h3{margin:0 0 4px;color:var(--lsp-navy)}
.lsp-muted-p{margin:0;color:var(--lsp-muted);font-size:14.5px}
.lsp-pill-info{display:inline-flex;align-items:center;gap:6px;padding:5px 12px;border-radius:999px;font-size:12.5px;font-weight:700;background:rgba(22,59,87,0.12);color:var(--lsp-navy);border:1px solid rgba(22,59,87,0.22);white-space:nowrap}
.lsp-verify-form{display:flex;gap:10px;flex-wrap:wrap}
.lsp-verify-form input{flex:1 1 280px;padding:12px 15px;border-radius:12px;border:1.5px solid rgba(255,255,255,0.85);background:rgba(255,255,255,0.82);font-size:15px;color:var(--lsp-text)}
.lsp-verify-form input:focus{outline:2px solid var(--lsp-navy);background:#fff}
.lsp-verify-status{margin-top:14px}
.lsp-verify-results{display:grid;grid-template-columns:repeat(auto-fit,minmax(290px,1fr));gap:14px;margin-top:12px}
.lsp-cert-card{
  background:rgba(255,255,255,0.72);
  border:1.5px solid rgba(255,255,255,0.92);
  border-left:5px solid #16a34a;
  border-radius:16px;
  padding:16px 18px;
  box-shadow:0 10px 24px rgba(10,34,56,0.10);
}
.lsp-cert-top{display:flex;justify-content:space-between;align-items:center;gap:8px;margin-bottom:8px}
.lsp-cert-badge{background:#dcfce7;color:#166534;font-weight:700;font-size:12px;padding:3px 10px;border-radius:999px}
.lsp-cert-date{font-size:12.5px;font-weight:600;color:var(--lsp-muted)}
.lsp-cert-name{font-size:17px;font-weight:800;color:var(--lsp-navy);margin-bottom:6px}
.lsp-cert-meta{font-size:13.5px;color:var(--lsp-text);margin:3px 0}
.lsp-alert-info,.lsp-alert-warn,.lsp-alert-ok{padding:12px 16px;border-radius:12px;font-size:14.5px;font-weight:500}
.lsp-alert-info{background:rgba(224,242,254,0.85);color:#0c4a6e;border:1px solid rgba(56,189,248,0.45)}
.lsp-alert-warn{background:rgba(254,243,199,0.88);color:#78350f;border:1px solid rgba(245,158,11,0.45)}
.lsp-alert-ok{background:rgba(220,252,231,0.88);color:#14532d;border:1px solid rgba(34,197,94,0.45)}
.lsp-subhead{font-size:18px;font-weight:700;color:var(--lsp-navy);margin:14px 0 10px}
.lsp-dl-grid{display:grid;grid-template-columns:repeat(auto-fit,minmax(270px,1fr));gap:18px;margin:18px 0 26px}
.lsp-dl-card{display:flex;flex-direction:column;justify-content:space-between;gap:12px}
.lsp-dl-top{display:flex;justify-content:space-between;align-items:center;gap:8px;flex-wrap:wrap}
.lsp-dl-size{font-size:12px;font-weight:700;color:var(--lsp-muted)}
.lsp-dl-card h3{margin:0;font-size:17px;color:var(--lsp-navy);line-height:1.4}
.lsp-dl-card p{margin:0;font-size:14px;color:var(--lsp-muted);flex:1}
.lsp-dl-actions{display:flex;gap:8px;flex-wrap:wrap;padding-top:4px}
.lsp-faq-controls{display:flex;flex-direction:column;gap:12px}
#lsp-faq-search{width:100%;padding:11px 14px;border-radius:12px;border:1.5px solid rgba(255,255,255,0.85);background:rgba(255,255,255,0.82);font-size:15px}
.lsp-faq-cats{display:flex;gap:8px;flex-wrap:wrap}
.lsp-faq-list{display:flex;flex-direction:column;gap:10px;margin:14px 0 26px}
.lsp-modal-backdrop{
  position:fixed;inset:0;z-index:10050;
  background:rgba(8,24,38,0.62);
  backdrop-filter:blur(8px);-webkit-backdrop-filter:blur(8px);
  display:flex;align-items:center;justify-content:center;padding:18px;
}
.lsp-modal-backdrop[hidden]{display:none !important}
.lsp-modal-glass{
  width:min(840px,100%);max-height:88vh;overflow:auto;
  background:linear-gradient(135deg,rgba(244,249,253,0.96),rgba(232,242,250,0.94));
  border:1.5px solid rgba(255,255,255,0.95);
  border-radius:22px;
  box-shadow:0 28px 60px rgba(7,22,36,0.34);
  padding:24px 26px;
  color:var(--lsp-text);
}
.lsp-modal-head{display:flex;justify-content:space-between;align-items:flex-start;gap:12px;border-bottom:1px solid rgba(22,59,87,0.14);padding-bottom:12px;margin-bottom:14px}
.lsp-modal-head h3{margin:0;font-size:20px;color:var(--lsp-navy);line-height:1.35}
.lsp-modal-close{background:rgba(22,59,87,0.1);border:none;border-radius:999px;width:34px;height:34px;font-size:20px;line-height:1;cursor:pointer;color:var(--lsp-navy);flex:0 0 auto}
.lsp-modal-close:hover{background:var(--lsp-navy);color:#fff}
.lsp-modal-section{margin:14px 0}
.lsp-modal-section h4{margin:0 0 8px;font-size:15px;color:var(--lsp-navy);text-transform:uppercase;letter-spacing:.03em}
.lsp-modal-section ul{margin:0;padding-left:20px;font-size:14.5px}
.lsp-modal-section li{margin:4px 0}
.lsp-unit-muk{border:1px solid rgba(22,59,87,0.16);border-radius:12px;background:rgba(255,255,255,0.72);margin-bottom:8px;overflow:hidden}
.lsp-unit-muk summary{padding:10px 14px;cursor:pointer;font-weight:700;font-size:14px;color:var(--lsp-navy)}
.lsp-unit-muk-body{padding:8px 16px 12px;border-top:1px solid rgba(22,59,87,0.1);font-size:13.5px}
</style>
    <?php
}, 35);
