<?php
/**
 * Plugin Name: LSP — Pencarian Asesor Kompetensi
 * Description: Styling dan filter pencarian pada halaman daftar Asesor Kompetensi.
 */
if (!defined('ABSPATH')) {
    exit;
}

add_action('wp_head', function () {
    if (!is_page('asesor')) {
        return;
    }
    ?>
<style>
.lsp-asesor-controls{display:flex;gap:12px;flex-wrap:wrap;align-items:center;background:#EEF3F6;border:1px solid #D5E0E8;border-radius:10px;padding:14px 16px;margin:18px 0}
#lsp-asesor-search{flex:1 1 280px;padding:10px 14px;border:1px solid #B8C7D4;border-radius:8px;font-size:15px;background:#fff}
#lsp-asesor-search:focus{outline:2px solid #2C4C63;border-color:#2C4C63}
.lsp-asesor-count{font-size:13px;font-weight:600;color:#2C4C63;margin-left:auto}
#lsp-asesor-empty{background:#FFF7E0;border-radius:8px;padding:14px 16px;margin:14px 0;font-weight:500}
@media (max-width:640px){.lsp-asesor-count{margin-left:0;width:100%}}
</style>
    <?php
});

add_action('wp_footer', function () {
    if (!is_page('asesor')) {
        return;
    }
    ?>
<script>
(function () {
  var inp = document.getElementById('lsp-asesor-search');
  var countEl = document.getElementById('lsp-asesor-count');
  var emptyEl = document.getElementById('lsp-asesor-empty');
  var rows = Array.prototype.slice.call(document.querySelectorAll('.lsp-asesor-row'));
  if (!inp || !rows.length) return;
  inp.addEventListener('input', function () {
    var q = inp.value.trim().toLowerCase();
    var shown = 0;
    rows.forEach(function (r) {
      var match = (!q || (r.getAttribute('data-search') || '').indexOf(q) !== -1);
      r.hidden = !match;
      if (match) shown++;
    });
    if (countEl) countEl.textContent = 'Menampilkan ' + shown + ' dari ' + rows.length + ' asesor';
    if (emptyEl) emptyEl.hidden = shown > 0;
  });
})();
</script>
    <?php
});
