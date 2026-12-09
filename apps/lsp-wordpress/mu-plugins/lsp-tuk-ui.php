<?php
/**
 * Plugin Name: LSP — Pencarian TUK per Kabupaten/Kota + Peta Lokasi
 * Description: Filter Kabupaten/Kota Provinsi Kepulauan Bangka Belitung, pencarian TUK, dan modal Google Maps lazy-load untuk lokasi TUK.
 */
if (!defined('ABSPATH')) {
    exit;
}

add_action('wp_head', function () {
    if (!is_page('tempat-uji-kompetensi')) {
        return;
    }
    ?>
<style>
.lsp-tuk-controls{background:#EEF3F6;border:1px solid #D5E0E8;border-radius:10px;padding:16px;margin:18px 0;display:grid;grid-template-columns:1fr 1fr;gap:12px 14px}
.lsp-tuk-field{display:flex;flex-direction:column;gap:6px}
.lsp-tuk-field label{font-size:13px;font-weight:700;color:#2C4C63}
#lsp-tuk-kab,#lsp-tuk-search{padding:10px 12px;border:1px solid #B8C7D4;border-radius:8px;font-size:15px;background:#fff;color:#1D2327;width:100%}
#lsp-tuk-kab:focus,#lsp-tuk-search:focus{outline:2px solid #2C4C63;border-color:#2C4C63}
.lsp-tuk-chips{grid-column:1 / -1;display:flex;flex-wrap:wrap;gap:8px;padding-top:4px}
.lsp-tuk-chip{background:#fff;border:1px solid #B8C7D4;color:#2C4C63;border-radius:999px;padding:6px 13px;font-size:13px;font-weight:600;cursor:pointer;transition:all .15s ease}
.lsp-tuk-chip:hover{border-color:#2C4C63;background:#F7FAFC}
.lsp-tuk-chip.is-active{background:#2C4C63;border-color:#2C4C63;color:#fff}
.lsp-tuk-notice{border-radius:10px;padding:14px 18px;margin:14px 0;font-size:15px}
.lsp-tuk-notice-info{background:#EEF3F6;border:1px solid #D5E0E8;color:#1F3A4D}
.lsp-tuk-notice-warn{background:#FFF7E0;border:1px solid #EBD89E;color:#4E3A06}
.lsp-tuk-count{font-size:13px;font-weight:600;color:#2C4C63;margin:8px 0 6px}
.lsp-tuk-map-btn{
  display:inline-block;margin-top:6px;padding:4px 10px;border-radius:999px;
  border:1px solid #163B57;background:rgba(22,59,87,0.08);color:#163B57;
  font-size:12px;font-weight:700;cursor:pointer;
}
.lsp-tuk-map-btn:hover{background:#163B57;color:#fff}
@media (max-width:680px){.lsp-tuk-controls{grid-template-columns:1fr}}
</style>
    <?php
});

add_action('wp_footer', function () {
    if (!is_page('tempat-uji-kompetensi')) {
        return;
    }
    ?>
<div id="lsp-tuk-map-modal" class="lsp-modal-backdrop" hidden role="dialog" aria-modal="true" aria-labelledby="lsp-tuk-map-title">
  <div class="lsp-modal-glass">
    <div class="lsp-modal-head">
      <div>
        <h3 id="lsp-tuk-map-title">Peta Lokasi TUK</h3>
        <p id="lsp-tuk-map-sub" style="margin:4px 0 0;font-size:13.5px;color:#2D475C">BPVP Belitung, Desa Keciput, Kec. Sijuk, Kabupaten Belitung</p>
      </div>
      <button type="button" class="lsp-modal-close" id="lsp-tuk-map-close" aria-label="Tutup">&times;</button>
    </div>
    <div style="border-radius:14px;overflow:hidden;border:1px solid rgba(22,59,87,0.18);background:#eef3f6">
      <iframe id="lsp-tuk-map-iframe" title="Peta Lokasi TUK BPVP Belitung" width="100%" height="360" style="border:0;display:block" loading="lazy" referrerpolicy="no-referrer-when-downgrade" src=""></iframe>
    </div>
    <div style="margin-top:12px;display:flex;justify-content:space-between;align-items:center;flex-wrap:wrap;gap:10px">
      <span style="font-size:13px;color:#2D475C">Komplek Balai Pelatihan Vokasi dan Produktivitas (BPVP) Belitung</span>
      <a class="lsp-btn-primary" href="https://maps.google.com/?q=BPVP+Belitung,+Desa+Keciput,+Sijuk,+Belitung" target="_blank" rel="noopener">Buka di Google Maps →</a>
    </div>
  </div>
</div>
<script>
(function () {
  var sel = document.getElementById('lsp-tuk-kab');
  var inp = document.getElementById('lsp-tuk-search');
  var chips = Array.prototype.slice.call(document.querySelectorAll('.lsp-tuk-chip'));
  var promptEl = document.getElementById('lsp-tuk-prompt');
  var countEl = document.getElementById('lsp-tuk-count');
  var emptyEl = document.getElementById('lsp-tuk-empty');
  var wrapEl = document.getElementById('lsp-tuk-table-wrap');
  var rows = Array.prototype.slice.call(document.querySelectorAll('.lsp-tuk-row'));
  if (!sel || !inp || !wrapEl || !rows.length) return;

  // Inject "Lihat Peta" button in each TUK row
  rows.forEach(function (r) {
    var cells = r.querySelectorAll('td');
    if (cells.length >= 4 && !cells[3].querySelector('.lsp-tuk-map-btn')) {
      var name = cells[1] ? cells[1].textContent.trim() : 'TUK BPVP Belitung';
      var btn = document.createElement('button');
      btn.type = 'button';
      btn.className = 'lsp-tuk-map-btn';
      btn.textContent = 'Lihat Peta Lokasi';
      btn.setAttribute('data-tuk-name', name);
      cells[3].appendChild(document.createElement('br'));
      cells[3].appendChild(btn);
    }
  });

  var mapModal = document.getElementById('lsp-tuk-map-modal');
  var mapTitle = document.getElementById('lsp-tuk-map-title');
  var mapIframe = document.getElementById('lsp-tuk-map-iframe');
  var mapClose = document.getElementById('lsp-tuk-map-close');
  var mapSrc = 'https://maps.google.com/maps?q=BPVP+Belitung+Sijuk+Belitung&t=&z=15&ie=UTF8&iwloc=&output=embed';

  document.addEventListener('click', function (e) {
    var b = e.target.closest('.lsp-tuk-map-btn');
    if (b && mapModal) {
      mapTitle.textContent = b.getAttribute('data-tuk-name') || 'Lokasi TUK';
      if (mapIframe && mapIframe.getAttribute('src') !== mapSrc) {
        mapIframe.setAttribute('src', mapSrc);
      }
      mapModal.hidden = false;
    }
  });
  if (mapClose) mapClose.addEventListener('click', function(){ mapModal.hidden = true; });
  if (mapModal) mapModal.addEventListener('click', function(e){ if (e.target === mapModal) mapModal.hidden = true; });
  document.addEventListener('keydown', function(e){ if (mapModal && !mapModal.hidden && e.key === 'Escape') mapModal.hidden = true; });

  function applyFilter() {
    var kab = sel.value.trim();
    var q = inp.value.trim().toLowerCase();

    chips.forEach(function (c) {
      c.classList.toggle('is-active', c.getAttribute('data-kab') === kab);
    });

    if (!kab && !q) {
      wrapEl.hidden = true;
      countEl.hidden = true;
      emptyEl.hidden = true;
      promptEl.hidden = false;
      return;
    }

    promptEl.hidden = true;
    var shown = 0;
    rows.forEach(function (r) {
      var rk = r.getAttribute('data-kab') || '';
      var rs = r.getAttribute('data-search') || '';
      var ok = (!kab || rk === kab) && (!q || rs.indexOf(q) !== -1);
      r.hidden = !ok;
      if (ok) shown++;
    });

    if (shown > 0) {
      wrapEl.hidden = false;
      emptyEl.hidden = true;
      countEl.hidden = false;
      countEl.textContent = 'Menampilkan ' + shown + ' TUK' + (kab ? ' di ' + kab : '');
    } else {
      wrapEl.hidden = true;
      countEl.hidden = true;
      emptyEl.hidden = false;
      emptyEl.textContent = kab
        ? 'Belum ada TUK terverifikasi di ' + kab + '. Saat ini seluruh 7 TUK Sewaktu LSP P2 BPVP Belitung berlokasi di Kabupaten Belitung (lingkungan BPVP Belitung, Kec. Sijuk).'
        : 'Tidak ditemukan TUK yang cocok dengan kata kunci pencarian.';
    }
  }

  sel.addEventListener('change', applyFilter);
  inp.addEventListener('input', applyFilter);
  chips.forEach(function (c) {
    c.addEventListener('click', function () {
      var target = c.getAttribute('data-kab') || '';
      sel.value = (sel.value === target) ? '' : target;
      applyFilter();
    });
  });

  applyFilter();
})();
</script>
    <?php
});
