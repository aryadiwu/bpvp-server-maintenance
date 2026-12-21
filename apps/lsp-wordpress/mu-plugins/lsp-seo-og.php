<?php
/**
 * Plugin Name: LSP — SEO, Open Graph & Structured Data
 * Description: Menambahkan meta description, Open Graph (WhatsApp/media sosial), Twitter Card, dan JSON-LD Organization.
 */
if (!defined('ABSPATH')) {
    exit;
}

add_action('wp_head', function () {
    $site_name = 'LSP BPVP Belitung';
    $default_img = 'https://lsp.bpvpbelitung.my.id/wp-content/uploads/2026/12/logo-lsp-bpvp-belitung.png';
    $img_w = 615;
    $img_h = 552;

    $page_descs = [
        'beranda' => 'Lembaga Sertifikasi Profesi Pihak Kedua (LSP P2) BPVP Belitung berlisensi BNSP (KEP. 4078/BNSP/XI/2026) dengan 52 skema sertifikasi kompetensi aktif.',
        'profil' => 'Profil, visi misi, legalitas BNSP (KEP. 4078/BNSP/XI/2026), dan susunan pengurus terbaru LSP P2 BPVP Belitung sesuai SK Tahun 2026.',
        'skema-sertifikasi' => 'Daftar lengkap 52 skema sertifikasi aktif dan rincian unit kompetensi LSP P2 BPVP Belitung berdasarkan Keputusan Ketua BNSP Nomor KEP. 4078/BNSP/XI/2026.',
        'tempat-uji-kompetensi' => 'Informasi Tempat Uji Kompetensi (TUK) terverifikasi untuk pelaksanaan asesmen kompetensi di LSP P2 BPVP Belitung.',
        'asesor' => 'Informasi Asesor Kompetensi bersertifikat BNSP yang melaksanakan asesmen di lingkungan LSP P2 BPVP Belitung.',
        'jadwal-uji-kompetensi' => 'Jadwal uji kompetensi terbaru dan pendaftaran online asesi (APL-01 & APL-02) di LSP P2 BPVP Belitung.',
        'pendaftaran-asesi' => 'Alur pendaftaran uji kompetensi, kelengkapan berkas APL-01/APL-02, mekanisme banding, dan ketentuan penggunaan sertifikat LSP P2 BPVP Belitung.',
        'berita' => 'Berita, pengumuman, rapat koordinasi, dan dokumentasi pelaksanaan uji kompetensi LSP P2 BPVP Belitung.',
        'galeri' => 'Galeri foto kegiatan sertifikasi, asesmen kompetensi, dan rapat kerja LSP P2 BPVP Belitung.',
        'privacy-policy' => 'Kebijakan privasi, kerahasiaan data asesi, dan keamanan informasi sertifikasi kompetensi di LSP P2 BPVP Belitung.',
        'kontak' => 'Alamat, telepon, email, dan informasi kontak resmi Lembaga Sertifikasi Profesi Pihak Kedua (LSP P2) BPVP Belitung di Sijuk, Belitung.',
        'verifikasi-sertifikat' => 'Layanan verifikasi keaslian sertifikat kompetensi kerja terbitan LSP P2 BPVP Belitung secara daring melalui integrasi Portal Sertifikasi.',
        'pusat-unduhan' => 'Pusat unduhan dokumen resmi LSP P2 BPVP Belitung: panduan pendaftaran token, ringkasan 52 skema KEP. 4078/BNSP/XI/2026, prosedur banding, dan penggunaan sertifikat.',
        'maklumat-pelayanan' => 'Maklumat pelayanan, standar waktu layanan, pernyataan ketidakberpihakan (impartiality), dan statistik capaian sertifikasi LSP P2 BPVP Belitung.',
        'faq' => 'Pertanyaan yang sering diajukan (FAQ), panduan kanal pengaduan dan banding asesi, serta tautan umpan balik layanan LSP P2 BPVP Belitung.',
    ];

    $title = wp_get_document_title();
    $url = home_url('/');
    $type = 'website';
    $desc = $page_descs['beranda'];
    $img = $default_img;

    if (is_front_page()) {
        $url = home_url('/');
        $desc = $page_descs['beranda'];
    } elseif (is_home()) {
        $url = get_permalink(get_option('page_for_posts')) ?: home_url('/berita/');
        $desc = $page_descs['berita'];
    } elseif (is_singular()) {
        $post = get_queried_object();
        $url = get_permalink($post);
        $slug = $post->post_name ?? '';
        if (is_page() && isset($page_descs[$slug])) {
            $desc = $page_descs[$slug];
        } else {
            $raw = $post->post_excerpt ? $post->post_excerpt : wp_strip_all_tags($post->post_content);
            $raw = trim(preg_replace('/\s+/', ' ', $raw));
            $desc = $raw ? mb_substr($raw, 0, 155) . (mb_strlen($raw) > 155 ? '…' : '') : $page_descs['beranda'];
        }
        if (is_single()) {
            $type = 'article';
        }
        if (has_post_thumbnail($post)) {
            $thumb = wp_get_attachment_image_src(get_post_thumbnail_id($post), 'large');
            if ($thumb) {
                $img = $thumb[0];
                $img_w = (int) $thumb[1];
                $img_h = (int) $thumb[2];
            }
        }
    } elseif (is_archive()) {
        $desc = $page_descs['berita'];
        $url = home_url(add_query_arg([], $GLOBALS['wp']->request ?? ''));
    }

    if ((is_home() || is_archive()) && !is_paged()) {
        echo '<link rel="canonical" href="' . esc_url($url) . '">' . "\n";
    } elseif ((is_home() || is_archive()) && is_paged()) {
        $paged_url = get_pagenum_link(max(1, (int) get_query_var('paged')));
        echo '<link rel="canonical" href="' . esc_url($paged_url) . '">' . "\n";
    }
    echo '<meta name="description" content="' . esc_attr($desc) . '">' . "\n";
    echo '<meta property="og:locale" content="id_ID">' . "\n";
    echo '<meta property="og:type" content="' . esc_attr($type) . '">' . "\n";
    echo '<meta property="og:site_name" content="' . esc_attr($site_name) . '">' . "\n";
    echo '<meta property="og:title" content="' . esc_attr($title) . '">' . "\n";
    echo '<meta property="og:description" content="' . esc_attr($desc) . '">' . "\n";
    echo '<meta property="og:url" content="' . esc_url($url) . '">' . "\n";
    echo '<meta property="og:image" content="' . esc_url($img) . '">' . "\n";
    if ($img_w && $img_h) {
        echo '<meta property="og:image:width" content="' . (int) $img_w . '">' . "\n";
        echo '<meta property="og:image:height" content="' . (int) $img_h . '">' . "\n";
    }
    echo '<meta name="twitter:card" content="summary_large_image">' . "\n";
    echo '<meta name="twitter:title" content="' . esc_attr($title) . '">' . "\n";
    echo '<meta name="twitter:description" content="' . esc_attr($desc) . '">' . "\n";
    echo '<meta name="twitter:image" content="' . esc_url($img) . '">' . "\n";

    if (is_front_page()) {
        $schema = [
            '@context' => 'https://schema.org',
            '@type' => 'Organization',
            'name' => 'LSP P2 BPVP Belitung',
            'alternateName' => 'LSP BPVP Belitung',
            'url' => home_url('/'),
            'logo' => $default_img,
            'sameAs' => [
                'https://www.instagram.com/lspp2bpvpbelitung/',
            ],
            'telephone' => '(0719) 9305160',
            'email' => 'lspp2bpvpbelitung@gmail.com',
            'address' => [
                '@type' => 'PostalAddress',
                'streetAddress' => 'Desa Keciput, Kecamatan Sijuk',
                'addressLocality' => 'Kabupaten Belitung',
                'addressRegion' => 'Kepulauan Bangka Belitung',
                'postalCode' => '33414',
                'addressCountry' => 'ID',
            ],
        ];
        echo '<script type="application/ld+json">' . wp_json_encode($schema, JSON_UNESCAPED_UNICODE | JSON_UNESCAPED_SLASHES) . '</script>' . "\n";
        $website_ld = [
            '@context' => 'https://schema.org',
            '@type' => 'WebSite',
            '@id' => home_url('/#website'),
            'name' => 'LSP BPVP Belitung',
            'alternateName' => ['LSP P2 BPVP Belitung', 'LSP-P2 BPVP Belitung'],
            'url' => home_url('/'),
            'inLanguage' => 'id-ID',
        ];
        echo '<script type="application/ld+json">' . wp_json_encode($website_ld, JSON_UNESCAPED_UNICODE | JSON_UNESCAPED_SLASHES) . '</script>' . "\n";
    } else {
        $crumbs = [
            [
                '@type' => 'ListItem',
                'position' => 1,
                'name' => 'Beranda',
                'item' => home_url('/'),
            ],
        ];
        if (is_single()) {
            $berita_url = get_permalink(get_option('page_for_posts')) ?: home_url('/berita/');
            $crumbs[] = [
                '@type' => 'ListItem',
                'position' => 2,
                'name' => 'Berita',
                'item' => $berita_url,
            ];
            $crumbs[] = [
                '@type' => 'ListItem',
                'position' => 3,
                'name' => wp_strip_all_tags(get_the_title()),
                'item' => $url,
            ];
            $post_obj = get_queried_object();
            $article_ld = [
                '@context' => 'https://schema.org',
                '@type' => 'NewsArticle',
                'mainEntityOfPage' => ['@type' => 'WebPage', '@id' => $url],
                'headline' => wp_strip_all_tags(get_the_title($post_obj)),
                'description' => $desc,
                'image' => [$img],
                'datePublished' => get_the_date('c', $post_obj),
                'dateModified' => get_the_modified_date('c', $post_obj),
                'inLanguage' => 'id-ID',
                'author' => [
                    '@type' => 'Organization',
                    'name' => 'LSP P2 BPVP Belitung',
                    'url' => home_url('/'),
                ],
                'publisher' => [
                    '@type' => 'Organization',
                    'name' => 'LSP P2 BPVP Belitung',
                    'logo' => ['@type' => 'ImageObject', 'url' => $default_img],
                ],
            ];
            echo '<script type="application/ld+json">' . wp_json_encode($article_ld, JSON_UNESCAPED_UNICODE | JSON_UNESCAPED_SLASHES) . '</script>' . "\n";
        } elseif (is_home() || is_page() || is_archive()) {
            $crumbs[] = [
                '@type' => 'ListItem',
                'position' => 2,
                'name' => is_home() ? 'Berita' : wp_strip_all_tags(single_post_title('', false) ?: get_the_archive_title()),
                'item' => $url,
            ];
        }
        if (count($crumbs) > 1) {
            $bc_ld = [
                '@context' => 'https://schema.org',
                '@type' => 'BreadcrumbList',
                'itemListElement' => $crumbs,
            ];
            echo '<script type="application/ld+json">' . wp_json_encode($bc_ld, JSON_UNESCAPED_UNICODE | JSON_UNESCAPED_SLASHES) . '</script>' . "\n";
        }
    }
    if (is_page('faq')) {
        $faq_ld = [
            '@context' => 'https://schema.org',
            '@type' => 'FAQPage',
            'mainEntity' => [
                [
                    '@type' => 'Question',
                    'name' => 'Siapa saja yang dapat mengikuti sertifikasi di LSP P2 BPVP Belitung?',
                    'acceptedAnswer' => ['@type' => 'Answer', 'text' => 'Sebagai LSP Pihak Kedua (LSP P2), sertifikasi diselenggarakan bagi peserta/alumni pelatihan berbasis kompetensi BPVP Belitung serta lembaga pelatihan/jejaring kerja sesuai ruang lingkup yang berlaku.'],
                ],
                [
                    '@type' => 'Question',
                    'name' => 'Bagaimana cara mendapatkan Kode Token Pendaftaran?',
                    'acceptedAnswer' => ['@type' => 'Answer', 'text' => 'Setiap jadwal uji kompetensi memiliki Kode Token unik sekali pakai yang dikelola oleh Admin LSP dan dibagikan kepada peserta batch terkait sebelum masa pendaftaran dibuka.'],
                ],
                [
                    '@type' => 'Question',
                    'name' => 'Apa perbedaan FR.APL.01, FR.APL.02, dan FR.AK.01 di Portal?',
                    'acceptedAnswer' => ['@type' => 'Answer', 'text' => 'FR.APL.01 adalah permohonan sertifikasi (diverifikasi Admin LSP), FR.APL.02 adalah asesmen mandiri (ditinjau Asesor), dan FR.AK.01 adalah persetujuan jadwal, TUK, dan kerahasiaan asesmen.'],
                ],
                [
                    '@type' => 'Question',
                    'name' => 'Bagaimana mengecek keaslian sertifikat kompetensi LSP P2 BPVP Belitung?',
                    'acceptedAnswer' => ['@type' => 'Answer', 'text' => 'Gunakan halaman Verifikasi Sertifikat atau hubungi Sekretariat LSP di (0719) 9305160 / lspp2bpvpbelitung@gmail.com.'],
                ],
            ],
        ];
        echo '<script type="application/ld+json">' . wp_json_encode($faq_ld, JSON_UNESCAPED_UNICODE | JSON_UNESCAPED_SLASHES) . '</script>' . "\n";
    }
}, 5);

// Nonaktifkan sitemap user agar username WordPress tidak diekspos ke bot.
add_filter('wp_sitemaps_add_provider', function ($provider, $name) {
    if ($name === 'users') {
        return false;
    }
    return $provider;
}, 10, 2);

add_action('template_redirect', function () {
    if (get_query_var('sitemap') === 'users') {
        global $wp_query;
        $wp_query->set_404();
        status_header(404);
        nocache_headers();
    }
}, 5);
