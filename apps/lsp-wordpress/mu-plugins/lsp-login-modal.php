<?php
/**
 * Plugin Name: LSP — Pop-up Masuk/Daftar Portal Sertifikasi
 * Description: Tombol "Masuk / Daftar" dan tautan ke portal membuka pop-up login (iframe portal). Setelah berhasil,
 *              halaman dialihkan ke Portal Sertifikasi.
 */
add_action('wp_footer', function () {
    $portal = 'https://portal.lsp.bpvpbelitung.my.id';
    ?>
<div id="lsp-modal" role="dialog" aria-modal="true" aria-label="Masuk atau daftar" hidden>
  <div class="lsp-modal-latar" data-tutup></div>
  <div class="lsp-modal-kotak">
    <button type="button" class="lsp-modal-tutup" aria-label="Tutup" data-tutup>&times;</button>
    <iframe id="lsp-modal-iframe" title="Masuk ke Portal Sertifikasi" src="about:blank"></iframe>
  </div>
</div>
<style>
#lsp-modal{position:fixed;inset:0;z-index:99999;display:flex;align-items:center;justify-content:center}
#lsp-modal[hidden]{display:none}
.lsp-modal-latar{position:absolute;inset:0;background:rgba(10,33,50,.65);backdrop-filter:blur(4px);-webkit-backdrop-filter:blur(4px)}
.lsp-modal-kotak{position:relative;width:450px;max-width:calc(100vw - 28px);height:620px;max-height:calc(100vh - 28px);
  background:transparent;border-radius:18px;overflow:hidden;box-shadow:0 24px 60px rgba(10,33,50,.42)}
.lsp-modal-kotak iframe{width:100%;height:100%;border:0}
.lsp-modal-tutup{position:absolute;top:10px;right:10px;z-index:2;width:30px;height:30px;display:flex;align-items:center;justify-content:center;
  background:rgba(255,255,255,.82);border:1px solid rgba(22,59,87,.16);border-radius:999px;font-size:20px;line-height:1;color:#163B57;cursor:pointer}
.lsp-modal-tutup:hover{background:#fff}
@media (max-width:560px){.lsp-modal-kotak{width:100vw;max-width:100vw;height:100vh;max-height:100vh;border-radius:0}}
</style>
<script>
(function () {
  var PORTAL = <?php echo json_encode($portal); ?>;
  var modal = document.getElementById('lsp-modal'), frame = document.getElementById('lsp-modal-iframe');
  function buka(mode, tujuan) {
    frame.src = PORTAL + '/akun/popup/?mode=' + (mode || 'masuk') + (tujuan ? '&next=' + encodeURIComponent(tujuan) : '');
    modal.hidden = false; document.body.style.overflow = 'hidden';
  }
  function tutup() { modal.hidden = true; frame.src = 'about:blank'; document.body.style.overflow = ''; }
  document.addEventListener('click', function (e) {
    if (e.target.closest('[data-tutup]')) { tutup(); return; }
    var a = e.target.closest('a[href^="' + PORTAL + '"]');
    if (!a) return;
    var href = a.getAttribute('href');
    var daftar = href.match(/^https:\/\/portal\.lsp\.bpvpbelitung\.my\.id(\/asesi\/daftar\/\d+\/)$/);
    if (daftar) { e.preventDefault(); buka('daftar_hp', daftar[1]); return; }
    if (/\/akun\/hp\/daftar\/?$/.test(href) || /\/akun\/signup\/?$/.test(href)) {
      e.preventDefault(); buka('daftar_hp'); return;
    }
    if (/\/akun\/hp\/masuk\/?$/.test(href)) {
      e.preventDefault(); buka('masuk_otp'); return;
    }
    if (/\/akun\/hp\/reset\/?$/.test(href)) {
      e.preventDefault(); buka('reset_hp'); return;
    }
    if (/\/akun\/login\/?$|^https:\/\/portal\.lsp\.bpvpbelitung\.my\.id\/?$/.test(href)) {
      e.preventDefault(); buka('masuk');
    }
  });
  document.addEventListener('keydown', function (e) { if (e.key === 'Escape' && !modal.hidden) tutup(); });
})();
</script>
    <?php
});
