<?php
/**
 * Plugin Name: LSP — Global UI/UX Design System (Liquid Crystal Glassmorphism)
 * Description: Tema Liquid Crystal Glassmorphism dengan bentuk geometris tajam terbiaskan di belakang kartu kaca transparan, sticky frosted glass navbar & pills, serta hero kaca gelap reflektif.
 */
if (!defined('ABSPATH')) {
    exit;
}

add_action('wp_enqueue_scripts', function () {
    wp_enqueue_style(
        'lsp-jakarta-font',
        'https://fonts.googleapis.com/css2?family=Plus+Jakarta+Sans:wght@400;500;600;700;800&display=swap',
        [],
        null
    );
});

add_action('wp_body_open', function () {
    $logo_id = get_theme_mod('custom_logo');
    $logo_url = $logo_id ? wp_get_attachment_image_url($logo_id, 'full') : '';
    if (!$logo_url) {
        $logo_url = 'https://lsp.bpvpbelitung.my.id/wp-content/uploads/2026/12/logo-lsp-bpvp-belitung.png';
    }
    ?>
<div class="lsp-glass-bg" aria-hidden="true">
  <span class="lsp-orb lsp-orb-1"></span>
  <span class="lsp-orb lsp-orb-2"></span>
  <span class="lsp-orb lsp-orb-3"></span>
  <span class="lsp-orb lsp-orb-4"></span>
  <span class="lsp-ring lsp-ring-1"></span>
  <span class="lsp-ring lsp-ring-2"></span>
  <img class="lsp-bg-logo lsp-bg-logo-main" src="<?php echo esc_url($logo_url); ?>" alt="" decoding="async">
  <img class="lsp-bg-logo lsp-bg-logo-sub" src="<?php echo esc_url($logo_url); ?>" alt="" decoding="async">
</div>
    <?php
}, 5);

add_action('wp_head', function () {
    ?>
<style>
:root{
  --lsp-navy:#163B57;
  --lsp-navy-dark:#0A2132;
  --lsp-navy-mid:#275C85;
  --lsp-gold:#F2B705;
  --lsp-gold-dark:#D8A200;
  --lsp-text:#0B2234;
  --lsp-muted:#2D475C;
  --lsp-radius:20px;
  --lsp-glass:linear-gradient(135deg,rgba(255,255,255,0.44) 0%,rgba(255,255,255,0.16) 52%,rgba(255,255,255,0.28) 100%);
  --lsp-glass-hover:linear-gradient(135deg,rgba(255,255,255,0.58) 0%,rgba(255,255,255,0.26) 55%,rgba(255,255,255,0.38) 100%);
  --lsp-glass-border:rgba(255,255,255,0.82);
  --lsp-glass-shadow:
    0 14px 38px rgba(10,34,56,0.16),
    inset 0 2px 2px rgba(255,255,255,0.92),
    inset 1.5px 0 2px rgba(255,255,255,0.55),
    inset 0 -1px 2px rgba(255,255,255,0.32);
}

body,button,input,select,textarea{
  font-family:'Plus Jakarta Sans',-apple-system,BlinkMacSystemFont,'Segoe UI',Roboto,sans-serif !important;
  color:var(--lsp-text);
}

/* Rich Ocean-Sky & Gold Backdrop + Defined Bokeh Orbs/Rings for True Glass Refraction */
body,
body.ast-page-builder-template,
body.ast-plain-container,
body.ast-separate-container{
  line-height:1.7;
  background-color:#A8CBE6 !important;
  background-image:
    radial-gradient(rgba(255,255,255,0.32) 1.25px, transparent 1.25px),
    linear-gradient(135deg,#8EBCE0 0%,#BED8EC 36%,#DAEAF5 66%,#F2D88A 100%) !important;
  background-size:28px 28px, 100% 100% !important;
  background-attachment:fixed !important;
  overflow-x:hidden;
}
.lsp-glass-bg{
  position:fixed;inset:0;z-index:0;pointer-events:none;overflow:hidden;
}
.lsp-orb{
  position:absolute;border-radius:50%;filter:blur(2px);
}
.lsp-orb-1{
  width:380px;height:380px;top:40px;left:-70px;
  background:linear-gradient(135deg,#18649C,#56B4E9);
  opacity:0.62;
  box-shadow:0 24px 60px rgba(24,100,156,0.35);
}
.lsp-orb-2{
  width:340px;height:340px;top:110px;right:-60px;
  background:linear-gradient(135deg,#F2B705,#FFE17A);
  opacity:0.68;
  box-shadow:0 24px 60px rgba(242,183,5,0.35);
}
.lsp-orb-3{
  width:420px;height:420px;bottom:-90px;left:14%;
  background:linear-gradient(135deg,#1C74B3,#75C8F5);
  opacity:0.55;
}
.lsp-orb-4{
  width:300px;height:300px;bottom:80px;right:10%;
  background:linear-gradient(135deg,#F59E0B,#FDE047);
  opacity:0.52;
}
.lsp-ring{
  position:absolute;border-radius:50%;
  border:2.5px solid rgba(255,255,255,0.52);
  background:radial-gradient(circle,rgba(255,255,255,0.18),transparent 70%);
}
.lsp-ring-1{width:520px;height:520px;top:36%;left:42%;}
.lsp-ring-2{width:240px;height:240px;top:52%;left:8%;border-color:rgba(242,183,5,0.55);}
.lsp-bg-logo{
  position:absolute;
  height:auto;
  pointer-events:none;
  user-select:none;
  filter:saturate(1.1) drop-shadow(0 20px 44px rgba(10,34,56,0.18));
}
.lsp-bg-logo-main{
  width:min(46vw,440px);
  top:20%;
  right:6%;
  opacity:0.24;
  transform:rotate(-6deg);
}
.lsp-bg-logo-sub{
  width:min(34vw,300px);
  bottom:4%;
  left:4%;
  opacity:0.17;
  transform:rotate(7deg);
}
@media (max-width:680px){
  .lsp-bg-logo-main{width:68vw;top:24%;right:-8%;opacity:0.20;}
  .lsp-bg-logo-sub{width:52vw;bottom:6%;left:-8%;opacity:0.15;}
}

#page{position:relative;z-index:1;}
#page,.site,.site-content,#primary,#main,
.ast-separate-container .ast-article-single,
.ast-plain-container .site-content > .ast-container{
  background:transparent !important;
}

h1,h2,h3,h4,.wp-block-heading{
  color:var(--lsp-navy-dark);
  letter-spacing:-0.015em;
  font-weight:800;
  text-shadow:0 1px 1px rgba(255,255,255,0.45);
}
h2.wp-block-heading{margin-top:1.7em;margin-bottom:.65em;padding-bottom:.32em;border-bottom:2px solid rgba(255,255,255,0.7);}
.home h2.wp-block-heading{border-bottom:none;padding-bottom:0;}

/* Sticky Crystal Navbar + Pill Links + Frosted Dropdowns */
.site-header{position:sticky;top:0;z-index:999;}
.site-header .ast-primary-header-bar,
.site-header .main-header-bar,
#ast-desktop-header .ast-primary-header-bar,
#ast-mobile-header .ast-primary-header-bar{
  background:linear-gradient(180deg,rgba(255,255,255,0.44) 0%,rgba(255,255,255,0.18) 100%) !important;
  backdrop-filter:blur(18px) saturate(210%) !important;
  -webkit-backdrop-filter:blur(18px) saturate(210%) !important;
  border-bottom:1.5px solid rgba(255,255,255,0.85) !important;
  box-shadow:0 10px 32px rgba(10,34,56,0.14),inset 0 1.5px 0 rgba(255,255,255,0.95) !important;
}
.main-header-menu > .menu-item:not(.menu-tombol-masuk) > .menu-link{
  font-weight:700;
  color:var(--lsp-navy-dark) !important;
  border-radius:999px;
  transition:background .15s ease,color .15s ease;
}
.main-header-menu > .menu-item:not(.menu-tombol-masuk) > .menu-link:hover{
  background:rgba(255,255,255,0.45);
  box-shadow:inset 0 1px 0 rgba(255,255,255,0.85);
}
@media (min-width:922px){
  .main-header-menu .sub-menu{
    min-width:265px !important;
    padding:8px !important;
    border-radius:16px !important;
    border:1.5px solid rgba(255,255,255,0.88) !important;
    background:linear-gradient(145deg,rgba(255,255,255,0.58),rgba(255,255,255,0.32)) !important;
    backdrop-filter:blur(22px) saturate(210%) !important;
    -webkit-backdrop-filter:blur(22px) saturate(210%) !important;
    box-shadow:0 22px 48px rgba(10,34,56,0.24),inset 0 1.5px 1px rgba(255,255,255,0.95) !important;
  }
  .main-header-menu .sub-menu .menu-link{
    padding:9px 14px !important;
    border-radius:10px;
    font-size:14px !important;
    font-weight:700 !important;
    color:var(--lsp-navy-dark) !important;
    transition:background .12s ease,padding-left .12s ease;
  }
  .main-header-menu .sub-menu .menu-link:hover{
    background:rgba(255,255,255,0.55) !important;
    padding-left:18px !important;
  }
}

/* Dark Crystal Page Hero & Sharp Refracted Shapes Behind It */
.lsp-page-hero{
  position:relative;
  overflow:hidden;
  background:linear-gradient(135deg,#0B2233 0%,#18415F 52%,#22638E 100%);
  color:#fff;
  padding:32px 0 30px;
  border-bottom:2px solid rgba(255,255,255,0.55);
  margin-bottom:22px;
}
.lsp-page-hero::before,.lsp-page-hero::after{
  content:"";position:absolute;border-radius:50%;pointer-events:none;
}
.lsp-page-hero::before{
  width:280px;height:280px;top:-80px;right:8%;
  background:linear-gradient(135deg,rgba(242,183,5,0.85),rgba(255,220,100,0.28));
}
.lsp-page-hero::after{
  width:240px;height:240px;bottom:-90px;left:6%;
  background:linear-gradient(135deg,rgba(86,192,255,0.75),rgba(86,192,255,0.18));
}
.lsp-page-hero-inner{position:relative;z-index:1;max-width:1200px;margin:0 auto;padding:0 20px;}
.lsp-hero-glass{
  background:linear-gradient(135deg,rgba(255,255,255,0.22) 0%,rgba(255,255,255,0.06) 55%,rgba(255,255,255,0.14) 100%);
  border:1.5px solid rgba(255,255,255,0.44);
  backdrop-filter:blur(20px) saturate(190%);
  -webkit-backdrop-filter:blur(20px) saturate(190%);
  border-radius:22px;
  padding:22px 26px;
  box-shadow:0 20px 48px rgba(4,16,28,0.36),inset 0 2px 2px rgba(255,255,255,0.48);
}
.lsp-breadcrumb{
  display:inline-flex;flex-wrap:wrap;gap:6px;align-items:center;
  font-size:12.5px;color:#EAF3FA;margin-bottom:10px;
  padding:4px 12px;border-radius:999px;
  background:rgba(255,255,255,0.16);
  border:1px solid rgba(255,255,255,0.36);
}
.lsp-breadcrumb a{color:#FFE066;text-decoration:none;font-weight:700;}
.lsp-breadcrumb a:hover{text-decoration:underline;}
.lsp-breadcrumb-sep{opacity:.75;}
.lsp-page-hero h1{margin:0 0 6px;font-size:clamp(25px,3.1vw,35px);line-height:1.2;color:#fff !important;font-weight:800;text-shadow:0 2px 12px rgba(0,0,0,0.25);}
.lsp-page-hero-sub{margin:0;max-width:820px;font-size:15px;line-height:1.55;color:#F0F6FA;}
.lsp-post-crumb{
  background:var(--lsp-glass);
  backdrop-filter:blur(18px);
  -webkit-backdrop-filter:blur(18px);
  border-bottom:1.5px solid var(--lsp-glass-border);
  padding:11px 0;font-size:13.5px;color:var(--lsp-muted);
}
.lsp-post-crumb .lsp-page-hero-inner a{color:var(--lsp-navy);text-decoration:none;font-weight:700;}

/* Beranda Hero & Stat Section: Crisp Shapes + Ultra-Clear Crystal Overlay */
.home .wp-block-cover.alignfull{position:relative;overflow:hidden;}
.home .wp-block-cover.alignfull .wp-block-cover__background{
  background:
    radial-gradient(circle at 18% 28%, rgba(242,183,5,0.82) 0%, rgba(242,183,5,0.15) 26%, transparent 32%),
    radial-gradient(circle at 82% 72%, rgba(86,192,255,0.78) 0%, rgba(86,192,255,0.14) 28%, transparent 34%),
    linear-gradient(135deg,#0B2233 0%,#18415F 52%,#22638E 100%) !important;
}
.home .wp-block-cover.alignfull .wp-block-cover__inner-container{
  max-width:860px !important;
  background:linear-gradient(135deg,rgba(255,255,255,0.22) 0%,rgba(255,255,255,0.06) 55%,rgba(255,255,255,0.14) 100%);
  border:1.5px solid rgba(255,255,255,0.45);
  backdrop-filter:blur(22px) saturate(190%);
  -webkit-backdrop-filter:blur(22px) saturate(190%);
  border-radius:26px;
  padding:38px 32px !important;
  box-shadow:0 24px 64px rgba(4,16,28,0.42),inset 0 2px 2px rgba(255,255,255,0.50);
}
.home .wp-block-group.has-background[style*="#2C4C63"]{
  background:
    radial-gradient(circle at 16% 24%, rgba(242,183,5,0.80) 0%, rgba(242,183,5,0.12) 24%, transparent 30%),
    radial-gradient(circle at 84% 76%, rgba(86,192,255,0.75) 0%, rgba(86,192,255,0.12) 26%, transparent 32%),
    linear-gradient(135deg,#0B2233 0%,#1E4B6D 100%) !important;
}
.home .wp-block-group.has-background[style*="#2C4C63"] .wp-block-column[style*="#FFFFFF"]{
  background:linear-gradient(135deg,rgba(255,255,255,0.24) 0%,rgba(255,255,255,0.06) 60%,rgba(255,255,255,0.15) 100%) !important;
  backdrop-filter:blur(18px) saturate(190%) !important;
  -webkit-backdrop-filter:blur(18px) saturate(190%) !important;
  border:1.5px solid rgba(255,255,255,0.46) !important;
  border-radius:22px !important;
  box-shadow:0 18px 42px rgba(4,16,28,0.34),inset 0 2px 2px rgba(255,255,255,0.48) !important;
  transition:transform .18s ease,background .18s ease;
}
.home .wp-block-group.has-background[style*="#2C4C63"] .wp-block-column[style*="#FFFFFF"]:hover{
  transform:translateY(-4px);
  background:linear-gradient(135deg,rgba(255,255,255,0.34) 0%,rgba(255,255,255,0.12) 100%) !important;
}
.home .wp-block-group.has-background[style*="#2C4C63"] .wp-block-column p[style*="#2C4C63"]{color:#FFE066 !important;text-shadow:0 2px 12px rgba(0,0,0,0.25);}
.home .wp-block-group.has-background[style*="#2C4C63"] .wp-block-column p:not([style*="#2C4C63"]){color:#F2F8FC !important;font-weight:600;}
.home .wp-block-group.has-background[style*="#EEF3F6"]{
  background:rgba(255,255,255,0.10) !important;
  backdrop-filter:none !important;
  border-top:1px solid rgba(255,255,255,0.55);
  border-bottom:1px solid rgba(255,255,255,0.55);
}

/* Beranda "Tentang LSP" & Inner Text Pages inside Crystal Glass Cards */
.home .wp-block-group:not(.has-background),
.page-id-11 .entry-content,
.page-id-3 .entry-content,
.single-post .ast-article-single > .entry-content,
.single-post .ast-article-single > .entry-header{
  background:var(--lsp-glass) !important;
  backdrop-filter:blur(18px) saturate(190%) !important;
  -webkit-backdrop-filter:blur(18px) saturate(190%) !important;
  border:1.5px solid var(--lsp-glass-border) !important;
  border-radius:var(--lsp-radius) !important;
  box-shadow:var(--lsp-glass-shadow) !important;
  padding:26px 28px !important;
  margin-top:18px !important;
  margin-bottom:20px !important;
}
.single-post .ast-article-single > .entry-header{margin-bottom:0 !important;border-bottom-left-radius:0 !important;border-bottom-right-radius:0 !important;border-bottom:none !important;padding-bottom:12px !important;}
.single-post .ast-article-single > .entry-content{margin-top:0 !important;border-top-left-radius:0 !important;border-top-right-radius:0 !important;padding-top:12px !important;}

/* Unified Buttons */
.wp-element-button,.wp-block-button__link{
  border-radius:12px !important;
  font-weight:700 !important;
  box-shadow:0 6px 18px rgba(10,34,56,0.18),inset 0 1px 1px rgba(255,255,255,0.45);
  transition:transform .14s ease,box-shadow .16s ease,filter .15s ease;
}
.wp-element-button:hover,.wp-block-button__link:hover{
  transform:translateY(-2px);
  box-shadow:0 12px 28px rgba(10,34,56,0.26);
}

/* Ultra-Clear Liquid Crystal Glass Panels Across Pages */
.lsp-skema-controls,
.lsp-tuk-controls,
.lsp-asesor-controls,
.lsp-stat-box,
.lsp-card:not(.lsp-card-navy),
.lsp-jadwal-kartu,
.lsp-jadwal-kosong-box,
.lsp-prefooter-cta,
.home .wp-block-column[style*="#FFFFFF"],
.page-id-12 .wp-block-column.has-background,
.blog .ast-article-post .ast-post-format-,
.archive .ast-article-post .ast-post-format-,
.entry-content .has-background{
  background:var(--lsp-glass) !important;
  backdrop-filter:blur(18px) saturate(195%) !important;
  -webkit-backdrop-filter:blur(18px) saturate(195%) !important;
  border:1.5px solid var(--lsp-glass-border) !important;
  border-radius:var(--lsp-radius) !important;
  box-shadow:var(--lsp-glass-shadow) !important;
}
.lsp-tuk-controls select,.lsp-tuk-controls input,.lsp-asesor-controls input,.lsp-skema-controls input{
  background:rgba(255,255,255,0.52) !important;
  backdrop-filter:blur(8px);
  border:1.5px solid rgba(255,255,255,0.92) !important;
  box-shadow:inset 0 1px 3px rgba(10,34,56,0.08);
  color:var(--lsp-navy-dark) !important;
  font-weight:500;
}
.lsp-tuk-chip,.lsp-filter-btn{
  background:rgba(255,255,255,0.44) !important;
  border:1.5px solid rgba(255,255,255,0.88) !important;
  backdrop-filter:blur(8px);
  box-shadow:0 3px 10px rgba(10,34,56,0.06);
}
.lsp-tuk-chip.is-active,.lsp-filter-btn.is-active{
  background:linear-gradient(135deg,rgba(18,50,76,0.86),rgba(39,92,133,0.86)) !important;
  color:#fff !important;
  border-color:rgba(255,255,255,0.55) !important;
}
.lsp-tuk-notice-info{
  background:var(--lsp-glass) !important;
  backdrop-filter:blur(18px) saturate(190%) !important;
  -webkit-backdrop-filter:blur(18px) saturate(190%) !important;
  border:1.5px solid var(--lsp-glass-border) !important;
  border-radius:var(--lsp-radius) !important;
  box-shadow:var(--lsp-glass-shadow) !important;
}
.lsp-tuk-notice-warn{
  background:linear-gradient(135deg,rgba(255,244,200,0.52),rgba(255,236,170,0.28)) !important;
  backdrop-filter:blur(18px) saturate(190%) !important;
  -webkit-backdrop-filter:blur(18px) saturate(190%) !important;
  border:1.5px solid rgba(255,255,255,0.85) !important;
  border-radius:var(--lsp-radius) !important;
  box-shadow:var(--lsp-glass-shadow) !important;
}
.lsp-skema-card{
  background:var(--lsp-glass) !important;
  backdrop-filter:blur(14px) saturate(180%) !important;
  -webkit-backdrop-filter:blur(14px) saturate(180%) !important;
  border-radius:18px !important;
  border:1.5px solid rgba(255,255,255,0.84) !important;
  box-shadow:0 10px 28px rgba(10,34,56,0.11),inset 0 1.5px 1px rgba(255,255,255,0.92) !important;
  transition:transform .15s ease,background .15s ease;
}
.lsp-skema-card:hover{
  background:var(--lsp-glass-hover) !important;
  transform:translateY(-2px);
}

/* Crystal Frosted Tables */
.entry-content .wp-block-table{
  overflow-x:auto;
  -webkit-overflow-scrolling:touch;
  border:1.5px solid rgba(255,255,255,0.88);
  border-radius:var(--lsp-radius);
  background:linear-gradient(135deg,rgba(255,255,255,0.46),rgba(255,255,255,0.20));
  backdrop-filter:blur(18px) saturate(190%);
  -webkit-backdrop-filter:blur(18px) saturate(190%);
  margin:14px 0 22px;
  box-shadow:var(--lsp-glass-shadow);
}
.entry-content .wp-block-table table{margin:0;width:100%;border-collapse:collapse;font-size:14.5px;background:transparent;}
.entry-content .wp-block-table thead th{
  background:linear-gradient(135deg,rgba(14,42,66,0.82),rgba(34,79,112,0.78));
  backdrop-filter:blur(12px);
  color:#fff;
  font-weight:700;
  text-align:left;
  padding:12px 14px;
  border:none;
  white-space:nowrap;
}
.entry-content .wp-block-table td{
  padding:11px 14px;
  border-color:rgba(255,255,255,0.58);
  vertical-align:top;
}
.entry-content .wp-block-table.is-style-stripes tbody tr:nth-child(odd){background:rgba(255,255,255,0.20);}
.entry-content .wp-block-table tbody tr:hover{background:rgba(255,255,255,0.48);}
@media (max-width:680px){
  .entry-content .wp-block-table table{min-width:540px;font-size:13.5px;}
  .lsp-page-hero{padding:22px 0;}
  .lsp-hero-glass{padding:16px;}
  .home .wp-block-cover.alignfull .wp-block-cover__inner-container{padding:24px 18px !important;}
  .home .wp-block-group:not(.has-background),.page-id-11 .entry-content,.page-id-3 .entry-content{padding:18px !important;}
}

/* Profil Cards Grid */
.lsp-stat-strip{display:grid;grid-template-columns:repeat(4,1fr);gap:14px;margin:18px 0 26px;}
.lsp-stat-box{padding:18px 14px;text-align:center;}
.lsp-stat-num{display:block;font-size:26px;font-weight:800;color:var(--lsp-navy-dark);line-height:1.15;}
.lsp-stat-lbl{display:block;font-size:12.5px;font-weight:700;color:var(--lsp-muted);margin-top:4px;}
.lsp-profil-grid{display:grid;grid-template-columns:1fr 1fr;gap:18px;margin:16px 0 24px;}
.lsp-card{padding:22px;}
.lsp-card-navy{
  background:linear-gradient(135deg,rgba(12,38,58,0.78),rgba(34,79,112,0.70));
  backdrop-filter:blur(20px) saturate(190%);
  -webkit-backdrop-filter:blur(20px) saturate(190%);
  border:1.5px solid rgba(255,255,255,0.44);
  border-radius:var(--lsp-radius);
  color:#fff;
  box-shadow:0 18px 44px rgba(10,30,48,0.28),inset 0 2px 2px rgba(255,255,255,0.42);
}
.lsp-card-navy h3,.lsp-card-navy p{color:#fff !important;text-shadow:none;}
.lsp-card h3{margin-top:0;margin-bottom:10px;font-size:18px;display:flex;align-items:center;gap:8px;}
.lsp-card ol,.lsp-card ul{margin:0;padding-left:20px;}
.lsp-card li{margin-bottom:8px;}
.lsp-cta-row{display:flex;flex-wrap:wrap;gap:12px;margin:20px 0 6px;}
.lsp-btn-primary{display:inline-flex;align-items:center;gap:6px;background:linear-gradient(135deg,#F2B705,#FFD34E);color:#1A1A1A !important;font-family:'Plus Jakarta Sans',-apple-system,BlinkMacSystemFont,'Segoe UI',Roboto,sans-serif !important;font-size:14.5px;font-weight:600;letter-spacing:normal;padding:11px 20px;border-radius:12px;text-decoration:none !important;border:1px solid rgba(255,255,255,0.65);box-shadow:0 8px 24px rgba(242,183,5,0.38);}
.lsp-btn-primary:hover{filter:brightness(1.03);}
.lsp-btn-outline{display:inline-flex;align-items:center;gap:6px;background:rgba(255,255,255,0.38);backdrop-filter:blur(14px);color:var(--lsp-navy-dark) !important;font-family:'Plus Jakarta Sans',-apple-system,BlinkMacSystemFont,'Segoe UI',Roboto,sans-serif !important;font-size:14.5px;font-weight:600;letter-spacing:normal;border:1.5px solid rgba(255,255,255,0.88);padding:10px 18px;border-radius:12px;text-decoration:none !important;box-shadow:0 8px 22px rgba(10,34,56,0.10),inset 0 1px 1px rgba(255,255,255,0.85);}
.lsp-btn-outline:hover{background:rgba(255,255,255,0.65);}
@media (max-width:780px){
  .lsp-stat-strip{grid-template-columns:repeat(2,1fr);}
  .lsp-profil-grid{grid-template-columns:1fr;}
}

/* Berita Card Polish */
.blog .ast-article-post .ast-post-format-,.archive .ast-article-post .ast-post-format-{
  overflow:hidden;transition:transform .16s ease,box-shadow .16s ease;padding-bottom:16px;
}
.blog .ast-article-post .ast-post-format-:hover,.archive .ast-article-post .ast-post-format-:hover{
  transform:translateY(-4px);box-shadow:0 20px 46px rgba(10,34,56,0.20) !important;
}
.blog .ast-article-post .ast-post-format- .entry-header,
.blog .ast-article-post .ast-post-format- .entry-content,
.archive .ast-article-post .ast-post-format- .entry-header,
.archive .ast-article-post .ast-post-format- .entry-content{padding-left:18px;padding-right:18px;}
.blog .post-thumb-img-content img,.archive .post-thumb-img-content img{border-radius:16px 16px 0 0;object-fit:cover;}
.blog .entry-title a,.archive .entry-title a{color:var(--lsp-navy-dark) !important;font-weight:800;line-height:1.35;}
.blog .entry-title a:hover,.archive .entry-title a:hover{color:var(--lsp-navy) !important;text-decoration:underline;}

/* Galeri Cards & Crystal Lightbox */
.page-id-39 .wp-block-gallery .wp-block-image{
  border-radius:var(--lsp-radius);
  overflow:hidden;
  border:1.5px solid rgba(255,255,255,0.88);
  box-shadow:var(--lsp-glass-shadow);
  cursor:zoom-in;
  background:var(--lsp-glass);
  padding:8px;
  backdrop-filter:blur(16px);
  -webkit-backdrop-filter:blur(16px);
}
.page-id-39 .wp-block-gallery .wp-block-image img{border-radius:12px;transition:transform .28s ease;}
.page-id-39 .wp-block-gallery .wp-block-image:hover img{transform:scale(1.03);}
.lsp-lb{position:fixed;inset:0;z-index:99999;background:rgba(10,24,36,.68);display:flex;flex-direction:column;align-items:center;justify-content:center;padding:20px;backdrop-filter:blur(18px) saturate(170%);-webkit-backdrop-filter:blur(18px) saturate(170%);}
.lsp-lb[hidden]{display:none !important;}
.lsp-lb-img{max-width:92vw;max-height:78vh;border-radius:16px;box-shadow:0 26px 64px rgba(0,0,0,.5);object-fit:contain;background:#0F1E2A;border:1.5px solid rgba(255,255,255,0.34);}
.lsp-lb-bar{margin-top:14px;display:flex;align-items:center;gap:16px;color:#E2ECF3;font-size:14px;font-weight:600;padding:8px 18px;border-radius:999px;background:rgba(255,255,255,0.18);border:1px solid rgba(255,255,255,0.38);backdrop-filter:blur(14px);}
.lsp-lb-btn{background:rgba(255,255,255,.20);border:1px solid rgba(255,255,255,.36);color:#fff;border-radius:10px;padding:7px 14px;font-size:14px;font-weight:700;cursor:pointer;}
.lsp-lb-btn:hover{background:var(--lsp-gold);color:#1A1A1A;border-color:var(--lsp-gold);}
.lsp-lb-close{position:fixed;top:16px;right:18px;width:42px;height:42px;border-radius:50%;font-size:20px;line-height:1;padding:0;display:grid;place-items:center;}

/* Pre-footer CTA strip */
.lsp-prefooter-cta{
  padding:28px 20px;
  margin-top:34px;
  border-radius:0 !important;
  border-left:none !important;
  border-right:none !important;
}
.lsp-prefooter-inner{
  max-width:1200px;margin:0 auto;display:flex;flex-wrap:wrap;gap:16px;align-items:center;justify-content:space-between;
}
.lsp-prefooter-text h3{margin:0 0 4px;font-size:20px;color:var(--lsp-navy-dark);}
.lsp-prefooter-text p{margin:0;color:var(--lsp-muted);font-size:14.5px;}

/* Footer Frosted Glass */
.site-below-footer-wrap[data-section="section-below-footer-builder"]{
  background:linear-gradient(180deg,rgba(255,255,255,0.44),rgba(255,255,255,0.22)) !important;
  backdrop-filter:blur(18px) saturate(190%);
  -webkit-backdrop-filter:blur(18px) saturate(190%);
  border-top:1.5px solid rgba(255,255,255,0.85) !important;
}

@supports not (backdrop-filter: blur(1px)){
  .site-header .ast-primary-header-bar,.site-header .main-header-bar,.main-header-menu .sub-menu,
  .lsp-skema-controls,.lsp-tuk-controls,.lsp-asesor-controls,
  .lsp-stat-box,.lsp-card:not(.lsp-card-navy),.lsp-jadwal-kartu,
  .lsp-jadwal-kosong-box,.lsp-prefooter-cta{background:rgba(255,255,255,0.92) !important;}
}

/* Berita Responsive Grid & Single Post Polish */
.blog .ast-row,
.archive .ast-row{
  display:grid !important;
  grid-template-columns:repeat(auto-fill,minmax(320px,1fr));
  gap:22px;
  margin-left:0 !important;
  margin-right:0 !important;
}
.blog .ast-row::before,.blog .ast-row::after,
.archive .ast-row::before,.archive .ast-row::after{display:none !important;content:none !important;}
.blog .ast-article-post,
.archive .ast-article-post{
  width:100% !important;
  max-width:100% !important;
  margin:0 !important;
  padding:0 !important;
  float:none !important;
}
.blog .ast-article-post .ast-post-format-,
.archive .ast-article-post .ast-post-format-{
  height:100%;
  display:flex;
  flex-direction:column;
}
.blog .post-thumb-img-content img,
.archive .post-thumb-img-content img{
  width:100%;
  aspect-ratio:16/10;
  object-fit:cover;
}
.blog .entry-meta,
.archive .entry-meta,
.single-post .entry-meta{
  font-size:13px;
  font-weight:600;
  color:var(--lsp-muted);
}
.single-post .post-thumb-img-content img{
  border-radius:16px;
  box-shadow:0 12px 30px rgba(10,34,56,0.16);
  margin-bottom:14px;
}
.single-post .ast-article-single > .entry-content{
  font-size:16px;
  line-height:1.75;
}

/* Mobile Performance, Accessibility & Helpdesk FAB */
@media (max-width:680px){
  .lsp-glass-panel,.lsp-card,.lsp-jadwal-kartu,.lsp-stat-box,.lsp-skema-card{
    backdrop-filter:blur(10px) saturate(160%) !important;
    -webkit-backdrop-filter:blur(10px) saturate(160%) !important;
  }
}
@media (prefers-reduced-motion:reduce){
  *{transition-duration:0.01ms !important;animation-duration:0.01ms !important;scroll-behavior:auto !important;}
}
:focus-visible{outline:2.5px solid #163B57 !important;outline-offset:2px !important;}
.lsp-helpdesk-wrap{position:fixed;right:20px;bottom:20px;z-index:9990;display:flex;flex-direction:column;align-items:flex-end;gap:10px}
.lsp-helpdesk-fab{
  display:inline-flex;align-items:center;gap:8px;
  background:linear-gradient(135deg,#163B57,#0A2132);color:#fff !important;
  border:1.5px solid rgba(255,255,255,0.65);border-radius:999px;
  padding:11px 18px;font-size:14px;font-weight:700;cursor:pointer;
  box-shadow:0 14px 32px rgba(10,34,56,0.28);
}
.lsp-helpdesk-fab:hover{background:linear-gradient(135deg,#1d4e73,#163B57);transform:translateY(-1px)}
.lsp-helpdesk-dot{width:9px;height:9px;border-radius:50%;background:#F2B705;display:inline-block}
.lsp-helpdesk-pop{
  width:min(330px,calc(100vw - 32px));
  background:linear-gradient(135deg,rgba(255,255,255,0.96),rgba(236,244,250,0.95));
  backdrop-filter:blur(18px);-webkit-backdrop-filter:blur(18px);
  border:1.5px solid rgba(255,255,255,0.95);border-radius:20px;
  box-shadow:0 22px 48px rgba(10,34,56,0.26);padding:18px;
}
.lsp-helpdesk-pop[hidden]{display:none !important}
.lsp-helpdesk-pop h4{margin:0 0 6px;font-size:16px;color:#163B57}
.lsp-helpdesk-pop p{margin:0 0 12px;font-size:13px;color:#2D475C;line-height:1.5}
.lsp-helpdesk-links{display:flex;flex-direction:column;gap:8px}
.lsp-helpdesk-links a{
  display:block;padding:9px 12px;border-radius:12px;font-size:13.5px;font-weight:600;
  text-decoration:none !important;color:#163B57;background:rgba(22,59,87,0.07);
  border:1px solid rgba(22,59,87,0.12);
}
.lsp-helpdesk-links a:hover{background:#163B57;color:#fff}
.lsp-404-card{max-width:680px;margin:24px auto;text-align:center;padding:34px 26px}
.lsp-404-code{font-size:64px;font-weight:800;line-height:1;color:#163B57;margin-bottom:8px}
</style>
    <?php
}, 30);

add_action('astra_content_before', function () {
    if (is_front_page()) {
        return;
    }

    if (is_singular('post')) {
        $berita_url = home_url('/berita/');
        echo '<div class="lsp-post-crumb"><div class="lsp-page-hero-inner">';
        echo '<a href="' . esc_url(home_url('/')) . '">Beranda</a> <span class="lsp-breadcrumb-sep">›</span> ';
        echo '<a href="' . esc_url($berita_url) . '">Berita</a> <span class="lsp-breadcrumb-sep">›</span> ';
        echo '<span>' . esc_html(get_the_title()) . '</span>';
        echo '</div></div>';
        return;
    }

    $subtitles = [
        'profil' => [
            'section' => 'Profil',
            'title' => 'Profil LSP P2 BPVP Belitung',
            'sub' => 'Lembaga Sertifikasi Profesi Pihak Kedua berlisensi BNSP yang menyelenggarakan sertifikasi kompetensi kerja secara independen dan akuntabel.',
        ],
        'skema-sertifikasi' => [
            'section' => 'Sertifikasi',
            'title' => 'Skema Sertifikasi Kompetensi',
            'sub' => 'Daftar lengkap 52 skema sertifikasi aktif dan rincian unit kompetensi berdasarkan KEP. 4078/BNSP/XI/2026.',
        ],
        'tempat-uji-kompetensi' => [
            'section' => 'Sertifikasi',
            'title' => 'Tempat Uji Kompetensi (TUK)',
            'sub' => 'Telusuri TUK terverifikasi LSP P2 BPVP Belitung berdasarkan wilayah Kabupaten/Kota di Provinsi Kepulauan Bangka Belitung.',
        ],
        'asesor' => [
            'section' => 'Profil',
            'title' => 'Asesor Kompetensi',
            'sub' => 'Daftar 34 Asesor Kompetensi resmi bersertifikat BNSP yang aktif bertugas di LSP P2 BPVP Belitung.',
        ],
        'jadwal-uji-kompetensi' => [
            'section' => 'Sertifikasi',
            'title' => 'Jadwal Uji Kompetensi',
            'sub' => 'Informasi jadwal pelaksanaan asesmen dan pembukaan pendaftaran daring melalui Portal Sertifikasi LSP.',
        ],
        'pendaftaran-asesi' => [
            'section' => 'Sertifikasi',
            'title' => 'Pendaftaran & Hak Asesi',
            'sub' => 'Panduan pendaftaran menggunakan Kode Token, pengisian 3 formulir awal (FR.APL.01, FR.APL.02, dan FR.AK.01), kelengkapan berkas, serta ketentuan banding dan keluhan.',
        ],
        'galeri' => [
            'section' => 'Publikasi',
            'title' => 'Galeri Kegiatan',
            'sub' => 'Dokumentasi pelaksanaan uji kompetensi dan kegiatan sertifikasi profesi LSP P2 BPVP Belitung.',
        ],
        'kontak' => [
            'section' => 'Kontak',
            'title' => 'Hubungi Kami',
            'sub' => 'Informasi alamat sekretariat, jam layanan, saluran komunikasi resmi, serta peta lokasi BPVP Belitung.',
        ],
        'privacy-policy' => [
            'section' => 'Informasi',
            'title' => 'Kebijakan Privasi',
            'sub' => 'Komitmen LSP P2 BPVP Belitung dalam menjaga kerahasiaan data pribadi, dokumen portofolio, dan hasil asesmen peserta.',
        ],
        'verifikasi-sertifikat' => [
            'section' => 'Layanan Publik',
            'title' => 'Verifikasi Keaslian Sertifikat',
            'sub' => 'Layanan pemeriksaan status sertifikat kompetensi resmi terbitan LSP P2 BPVP Belitung untuk peserta, alumni, dan dunia industri.',
        ],
        'pusat-unduhan' => [
            'section' => 'Publikasi',
            'title' => 'Pusat Unduhan Dokumen Resmi',
            'sub' => 'Unduh panduan pendaftaran token, ringkasan 52 skema sertifikasi KEP. 4078/BNSP/XI/2026, prosedur banding, dan aturan penggunaan sertifikat.',
        ],
        'maklumat-pelayanan' => [
            'section' => 'Profil',
            'title' => 'Maklumat & Standar Pelayanan',
            'sub' => 'Komitmen standar waktu layanan, sasaran peserta LSP P2, pernyataan ketidakberpihakan (impartiality), dan rekap capaian sertifikasi.',
        ],
        'faq' => [
            'section' => 'Bantuan',
            'title' => 'FAQ, Pengaduan & Umpan Balik',
            'sub' => 'Jawaban atas pertanyaan yang sering diajukan seputar pendaftaran token, MUK, sertifikat, kanal banding, dan survei kepuasan layanan.',
        ],
    ];

    $section = '';
    $title = wp_get_document_title();
    $sub = '';

    if (is_home() || is_archive()) {
        $section = 'Publikasi';
        $title = 'Berita & Kegiatan Uji Kompetensi';
        $sub = 'Kabar terbaru pelaksanaan sertifikasi kompetensi, bimbingan teknis, dan pembaruan layanan LSP P2 BPVP Belitung.';
    } elseif (is_404()) {
        $section = 'Informasi';
        $title = 'Halaman Tidak Ditemukan (404)';
        $sub = 'Tautan yang Anda buka mungkin telah berpindah atau tidak tersedia. Gunakan navigasi di bawah ini untuk kembali.';
    } elseif (is_search()) {
        $section = 'Pencarian';
        $title = 'Hasil Pencarian: ' . get_search_query();
        $sub = 'Menampilkan hasil halaman dan informasi yang sesuai dengan kata kunci Anda.';
    } elseif (is_page()) {
        $post = get_queried_object();
        $slug = $post ? $post->post_name : '';
        if (isset($subtitles[$slug])) {
            $section = $subtitles[$slug]['section'];
            $title = $subtitles[$slug]['title'];
            $sub = $subtitles[$slug]['sub'];
        } else {
            $title = get_the_title();
        }
    }

    echo '<section class="lsp-page-hero" aria-label="Judul Halaman">';
    echo '<div class="lsp-page-hero-inner"><div class="lsp-hero-glass">';
    echo '<nav class="lsp-breadcrumb" aria-label="Breadcrumb">';
    echo '<a href="' . esc_url(home_url('/')) . '">Beranda</a>';
    if ($section) {
        echo ' <span class="lsp-breadcrumb-sep">›</span> <span>' . esc_html($section) . '</span>';
    }
    echo ' <span class="lsp-breadcrumb-sep">›</span> <span>' . esc_html($title) . '</span>';
    echo '</nav>';
    echo '<h1>' . esc_html($title) . '</h1>';
    if ($sub) {
        echo '<p class="lsp-page-hero-sub">' . esc_html($sub) . '</p>';
    }
    echo '</div></div></section>';
});

add_action('astra_content_after', function () {
    if (is_front_page() || is_page(['kontak', 'privacy-policy', 'pendaftaran-asesi'])) {
        return;
    }
    if (!(is_page() || is_home() || is_archive() || is_singular('post'))) {
        return;
    }
    ?>
<section class="lsp-prefooter-cta" aria-label="Pendaftaran Portal Sertifikasi">
  <div class="lsp-prefooter-inner">
    <div class="lsp-prefooter-text">
      <h3>Siap Mengikuti Uji Kompetensi di LSP P2 BPVP Belitung?</h3>
      <p>Siapkan Kode Token dari Admin LSP, lalu lengkapi FR.APL.01, FR.APL.02, dan FR.AK.01 secara daring melalui Portal Sertifikasi resmi.</p>
    </div>
    <div class="lsp-cta-row" style="margin:0">
      <a class="lsp-btn-primary" href="https://portal.lsp.bpvpbelitung.my.id/akun/signup/">Daftar di Portal Sertifikasi</a>
      <a class="lsp-btn-outline" href="/skema-sertifikasi/">Lihat 52 Skema</a>
    </div>
  </div>
</section>
    <?php
});

add_action('wp_footer', function () {
    if (!is_page('galeri')) {
        return;
    }
    ?>
<div id="lsp-lb" class="lsp-lb" hidden role="dialog" aria-modal="true" aria-label="Pratinjau Foto Galeri">
  <button type="button" class="lsp-lb-btn lsp-lb-close" id="lsp-lb-close" aria-label="Tutup">&times;</button>
  <img id="lsp-lb-img" class="lsp-lb-img" src="" alt="Foto Kegiatan LSP">
  <div class="lsp-lb-bar">
    <button type="button" class="lsp-lb-btn" id="lsp-lb-prev">← Sebelumnya</button>
    <span id="lsp-lb-cap"></span>
    <button type="button" class="lsp-lb-btn" id="lsp-lb-next">Berikutnya →</button>
  </div>
</div>
<script>
(function () {
  var imgs = Array.prototype.slice.call(document.querySelectorAll('.page-id-39 .wp-block-gallery img'));
  var lb = document.getElementById('lsp-lb');
  var lbImg = document.getElementById('lsp-lb-img');
  var lbCap = document.getElementById('lsp-lb-cap');
  if (!imgs.length || !lb || !lbImg) return;
  var cur = 0;

  function show(i) {
    cur = (i + imgs.length) % imgs.length;
    var im = imgs[cur];
    lbImg.src = im.currentSrc || im.src;
    lbImg.alt = im.alt || ('Foto kegiatan ' + (cur + 1));
    lbCap.textContent = (im.alt ? im.alt + ' · ' : '') + 'Foto ' + (cur + 1) + ' dari ' + imgs.length;
    lb.hidden = false;
  }

  imgs.forEach(function (im, i) {
    im.addEventListener('click', function () { show(i); });
  });
  document.getElementById('lsp-lb-prev').addEventListener('click', function () { show(cur - 1); });
  document.getElementById('lsp-lb-next').addEventListener('click', function () { show(cur + 1); });
  document.getElementById('lsp-lb-close').addEventListener('click', function () { lb.hidden = true; });
  lb.addEventListener('click', function (e) { if (e.target === lb) lb.hidden = true; });
  document.addEventListener('keydown', function (e) {
    if (lb.hidden) return;
    if (e.key === 'Escape') lb.hidden = true;
    if (e.key === 'ArrowLeft') show(cur - 1);
    if (e.key === 'ArrowRight') show(cur + 1);
  });
})();
</script>
    <?php
});

remove_action('astra_entry_content_404_page', 'astra_entry_content_404_page_template');
add_action('astra_entry_content_404_page', function () {
    ?>
<div class="lsp-glass-panel lsp-404-card">
  <div class="lsp-404-code">404</div>
  <h2 style="margin-top:0;color:#163B57">Halaman Tidak Ditemukan</h2>
  <p style="color:#2D475C;margin-bottom:22px">Maaf, halaman yang Anda tuju tidak tersedia atau tautannya telah diperbarui. Silakan pilih salah satu layanan utama LSP P2 BPVP Belitung berikut:</p>
  <div class="lsp-cta-row" style="justify-content:center">
    <a class="lsp-btn-primary" href="<?php echo esc_url(home_url('/')); ?>">Kembali ke Beranda</a>
    <a class="lsp-btn-outline" href="<?php echo esc_url(home_url('/skema-sertifikasi/')); ?>">Lihat 52 Skema</a>
    <a class="lsp-btn-outline" href="<?php echo esc_url(home_url('/verifikasi-sertifikat/')); ?>">Verifikasi Sertifikat</a>
    <a class="lsp-btn-outline" href="<?php echo esc_url(home_url('/faq/')); ?>">Buka FAQ</a>
  </div>
</div>
    <?php
});

add_action('wp_footer', function () {
    ?>
<div class="lsp-helpdesk-wrap" id="lsp-helpdesk-wrap">
  <div class="lsp-helpdesk-pop" id="lsp-helpdesk-pop" hidden role="dialog" aria-label="Layanan Helpdesk Sekretariat LSP">
    <div style="display:flex;justify-content:space-between;align-items:center;margin-bottom:4px">
      <h4>Sekretariat LSP P2 BPVP Belitung</h4>
      <button type="button" id="lsp-helpdesk-close" style="background:none;border:none;font-size:18px;cursor:pointer;color:#163B57" aria-label="Tutup">&times;</button>
    </div>
    <p>Layanan informasi token pendaftaran, jadwal UJK, dan verifikasi sertifikat (Senin &ndash; Jumat, jam kerja BPVP Belitung).</p>
    <div class="lsp-helpdesk-links">
      <a href="tel:+627199305160">Telepon: (0719) 9305160</a>
      <a href="mailto:lspp2bpvpbelitung@gmail.com">Email: lspp2bpvpbelitung@gmail.com</a>
      <a href="/faq/">FAQ &amp; Panduan Token Pendaftaran</a>
      <a href="https://portal.lsp.bpvpbelitung.my.id/aduan/">Kanal Banding &amp; Keluhan (Portal)</a>
      <a href="https://portal.lsp.bpvpbelitung.my.id/akun/login/">Masuk Portal Sertifikasi</a>
    </div>
  </div>
  <button type="button" class="lsp-helpdesk-fab" id="lsp-helpdesk-toggle" aria-expanded="false" aria-controls="lsp-helpdesk-pop">
    <span class="lsp-helpdesk-dot" aria-hidden="true"></span>
    <span>Butuh Bantuan / Token?</span>
  </button>
</div>
<script>
(function(){
  var btn = document.getElementById('lsp-helpdesk-toggle');
  var pop = document.getElementById('lsp-helpdesk-pop');
  var cls = document.getElementById('lsp-helpdesk-close');
  if (!btn || !pop) return;
  function setOpen(open) {
    pop.hidden = !open;
    btn.setAttribute('aria-expanded', open ? 'true' : 'false');
  }
  btn.addEventListener('click', function(){ setOpen(pop.hidden); });
  if (cls) cls.addEventListener('click', function(){ setOpen(false); });
  document.addEventListener('keydown', function(e){ if (e.key === 'Escape' && !pop.hidden) setOpen(false); });
})();
</script>
    <?php
}, 90);
