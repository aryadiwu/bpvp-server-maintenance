<?php
/**
 * Plugin Name: LSP — UI Interaktif Skema Sertifikasi + Detail MUK Portal
 * Description: Pencarian/filter interaktif 52 skema sertifikasi beserta modal rincian Persyaratan Dasar & Elemen MUK langsung dari Portal.
 */
if (!defined('ABSPATH')) {
    exit;
}

add_action('wp_head', function () {
    if (!is_page('skema-sertifikasi')) {
        return;
    }
    ?>
<style>
.lsp-skema-controls{background:#EEF3F6;border:1px solid #D5E0E8;border-radius:10px;padding:16px;margin:20px 0}
.lsp-search-row{display:flex;gap:10px;flex-wrap:wrap;align-items:center;margin-bottom:12px}
#lsp-skema-search{flex:1 1 280px;padding:10px 14px;border:1px solid #B8C7D4;border-radius:8px;font-size:15px;background:#fff}
#lsp-skema-search:focus{outline:2px solid #2C4C63;border-color:#2C4C63}
.lsp-toggle-btns{display:flex;gap:8px}
.lsp-toggle-btns button,.lsp-filter-btn{border:1px solid #2C4C63;background:#fff;color:#2C4C63;border-radius:6px;padding:7px 12px;font-size:13px;font-weight:600;cursor:pointer;line-height:1.2}
.lsp-toggle-btns button:hover,.lsp-filter-btn:hover{background:#2C4C63;color:#fff}
.lsp-filter-row{display:flex;gap:8px;flex-wrap:wrap;align-items:center}
.lsp-filter-btn.is-active{background:#2C4C63;color:#fff}
.lsp-count-label{margin-left:auto;font-size:13px;font-weight:600;color:#2C4C63}
#lsp-skema-empty{background:#FFF7E0;border-radius:8px;padding:14px 16px;margin:16px 0;font-weight:500}
.lsp-skema-list{display:flex;flex-direction:column;gap:10px;margin:16px 0 28px}
.lsp-skema-card{border:1px solid #D5E0E8;border-radius:10px;background:#fff;overflow:hidden;transition:box-shadow .15s ease}
.lsp-skema-card[open]{border-color:#2C4C63;box-shadow:0 4px 14px rgba(44,76,99,.08)}
.lsp-skema-summary{display:flex;justify-content:space-between;align-items:center;gap:12px;padding:14px 18px;cursor:pointer;list-style:none;font-weight:600;color:#1E3547;background:#F8FAFC}
.lsp-skema-summary::-webkit-details-marker{display:none}
.lsp-skema-summary::before{content:"▸";color:#2C4C63;font-size:14px;flex:0 0 auto;transition:transform .15s ease}
.lsp-skema-card[open] > .lsp-skema-summary::before{transform:rotate(90deg)}
.lsp-skema-card[open] > .lsp-skema-summary{background:#EEF3F6;border-bottom:1px solid #D5E0E8}
.lsp-skema-title{flex:1 1 auto;line-height:1.4}
.lsp-skema-no{color:#2C4C63}
.lsp-skema-badges{display:flex;gap:6px;flex-wrap:wrap;flex:0 0 auto}
.lsp-badge{display:inline-block;padding:3px 9px;border-radius:999px;font-size:12px;font-weight:600;white-space:nowrap}
.lsp-badge-okupasi{background:#E3F2FD;color:#1565C0}
.lsp-badge-klaster{background:#E8F5E9;color:#2E7D32}
.lsp-badge-kkni{background:#FFF3E0;color:#BF360C}
.lsp-badge-unit{background:#2C4C63;color:#fff}
.lsp-skema-body{padding:16px 18px}
.lsp-skema-body .wp-block-table{margin-bottom:14px}
.lsp-skema-actions{display:flex;gap:10px;flex-wrap:wrap;align-items:center;padding-top:4px}
.lsp-btn-detail{
  background:rgba(22,59,87,0.1);border:1.5px solid #163B57;color:#163B57;
  font-weight:700;padding:8px 14px;border-radius:999px;font-size:13.5px;cursor:pointer;
  transition:all .15s ease;
}
.lsp-btn-detail:hover{background:#163B57;color:#fff}
.lsp-back-top{margin-left:auto;font-size:13px;color:#556B7C;text-decoration:none}
.lsp-back-top:hover{text-decoration:underline}
@media (max-width:640px){
  .lsp-skema-summary{flex-direction:column;align-items:flex-start}
  .lsp-count-label{margin-left:0;width:100%}
  .lsp-back-top{margin-left:0}
}
</style>
    <?php
});

add_action('wp_footer', function () {
    if (!is_page('skema-sertifikasi')) {
        return;
    }
    $ajax_url = admin_url('admin-ajax.php');
    ?>
<div id="lsp-skema-modal" class="lsp-modal-backdrop" hidden role="dialog" aria-modal="true" aria-labelledby="lsp-skema-modal-title">
  <div class="lsp-modal-glass">
    <div class="lsp-modal-head">
      <div>
        <h3 id="lsp-skema-modal-title">Rincian Skema &amp; Persyaratan MUK</h3>
        <div id="lsp-skema-modal-meta" style="margin-top:6px;display:flex;gap:8px;flex-wrap:wrap"></div>
      </div>
      <button type="button" class="lsp-modal-close" id="lsp-skema-modal-close" aria-label="Tutup">&times;</button>
    </div>
    <div id="lsp-skema-modal-body">Memuat data dari Portal...</div>
    <div style="display:flex;gap:10px;flex-wrap:wrap;margin-top:18px;padding-top:14px;border-top:1px solid rgba(22,59,87,0.14)">
      <a class="lsp-btn-primary" href="https://portal.lsp.bpvpbelitung.my.id/akun/signup/">Daftar di Portal (Gunakan Token Admin)</a>
      <a class="lsp-btn-outline" href="/jadwal-uji-kompetensi/">Lihat Jadwal Uji</a>
    </div>
  </div>
</div>
<script>
(function () {
  var searchInput = document.getElementById('lsp-skema-search');
  var countEl = document.getElementById('lsp-skema-count');
  var emptyEl = document.getElementById('lsp-skema-empty');
  var cards = Array.prototype.slice.call(document.querySelectorAll('.lsp-skema-card'));
  var filterBtns = Array.prototype.slice.call(document.querySelectorAll('.lsp-filter-btn'));
  var expandBtn = document.getElementById('lsp-expand-all');
  var collapseBtn = document.getElementById('lsp-collapse-all');
  if (!cards.length) return;

  function esc(s) {
    return String(s || '').replace(/[&<>"']/g, function(c){
      return {'&':'&amp;','<':'&lt;','>':'&gt;','"':'&quot;',"'":'&#39;'}[c];
    });
  }

  // Inject "Persyaratan & Detail MUK" button into each card
  cards.forEach(function (card) {
    var titleEl = card.querySelector('.lsp-skema-title');
    var actions = card.querySelector('.lsp-skema-actions');
    if (!titleEl || !actions || actions.querySelector('.lsp-btn-detail')) return;
    var btn = document.createElement('button');
    btn.type = 'button';
    btn.className = 'lsp-btn-detail';
    btn.textContent = 'Persyaratan & Detail MUK';
    btn.setAttribute('data-skema-title', titleEl.textContent.trim());
    var backTop = actions.querySelector('.lsp-back-top');
    if (backTop) actions.insertBefore(btn, backTop);
    else actions.appendChild(btn);
  });

  var modal = document.getElementById('lsp-skema-modal');
  var modalTitle = document.getElementById('lsp-skema-modal-title');
  var modalMeta = document.getElementById('lsp-skema-modal-meta');
  var modalBody = document.getElementById('lsp-skema-modal-body');
  var modalClose = document.getElementById('lsp-skema-modal-close');

  function openModal(title) {
    if (!modal) return;
    modalTitle.textContent = title;
    modalMeta.innerHTML = '';
    modalBody.innerHTML = '<div class="lsp-alert-info">Memuat rincian persyaratan &amp; elemen MUK dari Portal Sertifikasi...</div>';
    modal.hidden = false;
    fetch('<?php echo esc_url($ajax_url); ?>?action=lsp_skema_detail&nama=' + encodeURIComponent(title))
      .then(function(r){ return r.json(); })
      .then(function(res){
        if (!res || !res.success || !res.data) {
          var err = (res && res.data && res.data.pesan) ? res.data.pesan : 'Detail skema tidak ditemukan di Portal.';
          modalBody.innerHTML = '<div class="lsp-alert-warn">' + esc(err) + '</div>';
          return;
        }
        var d = res.data;
        modalTitle.textContent = d.nama;
        modalMeta.innerHTML = ''
          + '<span class="lsp-pill-info">' + esc(d.jenis) + '</span>'
          + (d.nomor ? '<span class="lsp-pill-info">No: ' + esc(d.nomor) + '</span>' : '')
          + '<span class="lsp-pill-info">' + esc(d.unit_count) + ' Unit Kompetensi</span>'
          + (d.dasar ? '<span class="lsp-pill-info">' + esc(d.dasar) + '</span>' : '');

        var html = '';
        if (d.persyaratan_dasar && d.persyaratan_dasar.length) {
          html += '<div class="lsp-modal-section"><h4>Persyaratan Dasar Pemohon</h4><ul>'
            + d.persyaratan_dasar.map(function(x){ return '<li>' + esc(x) + '</li>'; }).join('')
            + '</ul></div>';
        }
        if (d.persyaratan_admin && d.persyaratan_admin.length) {
          html += '<div class="lsp-modal-section"><h4>Persyaratan Administratif</h4><ul>'
            + d.persyaratan_admin.map(function(x){ return '<li>' + esc(x) + '</li>'; }).join('')
            + '</ul></div>';
        }
        if ((!d.persyaratan_dasar || !d.persyaratan_dasar.length) && (!d.persyaratan_admin || !d.persyaratan_admin.length)) {
          html += '<div class="lsp-alert-info" style="margin-bottom:12px">Persyaratan standar meliputi KTP, pasfoto, ijazah terakhir, dan sertifikat/surat keterangan pelatihan kompetensi terkait.</div>';
        }
        html += '<div class="lsp-modal-section"><h4>Unit Kompetensi &amp; Elemen MUK (klik unit untuk rincian)</h4>';
        html += (d.unit || []).map(function(u, idx){
          var els = (u.elemen || []);
          var inner = els.length
            ? '<ol style="margin:0;padding-left:18px">' + els.map(function(el){
                var kuks = (el.kuk || []).length
                  ? '<ul style="margin:3px 0 6px;padding-left:18px;color:#475569">' + el.kuk.map(function(k){ return '<li>' + esc(k) + '</li>'; }).join('') + '</ul>'
                  : '';
                return '<li><strong>' + esc(el.judul) + '</strong>' + kuks + '</li>';
              }).join('') + '</ol>'
            : '<p style="margin:0;color:#475569">Unit kompetensi sesuai SKKNI terkait.</p>';
          return '<details class="lsp-unit-muk"' + (idx === 0 ? ' open' : '') + '>'
            + '<summary>' + (idx + 1) + '. <code>' + esc(u.kode) + '</code> — ' + esc(u.judul) + ' (' + esc(u.elemen_count) + ' elemen)</summary>'
            + '<div class="lsp-unit-muk-body">'
            + (u.standar ? '<div style="margin-bottom:6px;font-size:12.5px;color:#2D475C"><strong>Standar:</strong> ' + esc(u.standar) + '</div>' : '')
            + inner + '</div></details>';
        }).join('');
        html += '</div>';
        modalBody.innerHTML = html;
      })
      .catch(function(){
        modalBody.innerHTML = '<div class="lsp-alert-warn">Koneksi ke Portal terganggu. Silakan coba lagi.</div>';
      });
  }

  document.addEventListener('click', function (e) {
    var b = e.target.closest('.lsp-btn-detail');
    if (b) {
      openModal(b.getAttribute('data-skema-title') || '');
      return;
    }
    var a = e.target.closest('a[href^="#skema-"]');
    if (a) openTarget(a.getAttribute('href'));
  });
  if (modalClose) modalClose.addEventListener('click', function(){ modal.hidden = true; });
  if (modal) modal.addEventListener('click', function(e){ if (e.target === modal) modal.hidden = true; });
  document.addEventListener('keydown', function(e){ if (modal && !modal.hidden && e.key === 'Escape') modal.hidden = true; });

  var activeFilter = 'ALL';
  function applyFilter() {
    var q = (searchInput ? searchInput.value : '').trim().toLowerCase();
    var shown = 0;
    cards.forEach(function (card) {
      var jenis = card.getAttribute('data-jenis') || '';
      var hay = card.getAttribute('data-search') || '';
      var okType = (activeFilter === 'ALL' || jenis === activeFilter);
      var okQuery = (!q || hay.indexOf(q) !== -1);
      var match = okType && okQuery;
      card.hidden = !match;
      if (match) {
        shown++;
        if (q) card.open = true;
      }
    });
    if (countEl) countEl.textContent = 'Menampilkan ' + shown + ' dari ' + cards.length + ' skema';
    if (emptyEl) emptyEl.hidden = shown > 0;
  }

  if (searchInput) searchInput.addEventListener('input', applyFilter);
  filterBtns.forEach(function (btn) {
    btn.addEventListener('click', function () {
      activeFilter = btn.getAttribute('data-filter') || 'ALL';
      filterBtns.forEach(function (b) { b.classList.toggle('is-active', b === btn); });
      applyFilter();
    });
  });
  if (expandBtn) expandBtn.addEventListener('click', function () { cards.forEach(function (c) { if (!c.hidden) c.open = true; }); });
  if (collapseBtn) collapseBtn.addEventListener('click', function () { cards.forEach(function (c) { c.open = false; }); });

  function openTarget(hash) {
    if (!hash || hash.indexOf('#skema-') !== 0) return;
    var el = document.querySelector(hash);
    if (el && el.classList && el.classList.contains('lsp-skema-card')) {
      el.hidden = false;
      el.open = true;
      el.scrollIntoView({ behavior: 'smooth', block: 'start' });
    }
  }
  if (window.location.hash) openTarget(window.location.hash);
})();
</script>
    <?php
});
