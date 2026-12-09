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
.lsp-modal-latar{position:absolute;inset:0;background:rgba(15,30,40,.6)}
.lsp-modal-kotak{position:relative;width:420px;max-width:calc(100vw - 32px);height:520px;max-height:calc(100vh - 40px);
  background:#fff;border-radius:12px;overflow:hidden;box-shadow:0 20px 50px rgba(0,0,0,.35)}
.lsp-modal-kotak iframe{width:100%;height:100%;border:0}
.lsp-modal-tutup{position:absolute;top:6px;right:10px;z-index:2;background:none;border:0;font-size:28px;line-height:1;color:#5b6b78;cursor:pointer}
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
    if (daftar) { e.preventDefault(); buka('daftar', daftar[1]); return; }
    if (/\/akun\/(login|signup)\/?$|^https:\/\/portal\.lsp\.bpvpbelitung\.my\.id\/?$/.test(href)) {
      e.preventDefault(); buka(/signup/.test(href) ? 'daftar' : 'masuk');
    }
  });
  document.addEventListener('keydown', function (e) { if (e.key === 'Escape' && !modal.hidden) tutup(); });
})();
</script>
    <?php
});
