import { defineConfig } from 'astro/config';
import starlight from '@astrojs/starlight';
import { sidebar } from './src/sidebar.mjs';

const REPO = 'https://github.com/kundiharto/ClickERP';

export default defineConfig({
  site: process.env.SITUS ?? 'https://kundiharto.github.io',
  base: process.env.DASAR ?? '/ClickERP',
  trailingSlash: 'always',
  integrations: [
    starlight({
      title: 'Tutorial ClickERP',
      description: 'Belajar ClickERP langkah demi langkah lewat satu perusahaan contoh, dari prospek pertama sampai laporan keuangan.',
      defaultLocale: 'root',
      locales: { root: { label: 'Bahasa Indonesia', lang: 'id' } },
      logo: { src: './src/assets/logo.svg', alt: '' },
      favicon: '/favicon.svg',
      social: [{ icon: 'github', label: 'GitHub', href: REPO }],
      customCss: ['./src/styles/clickerp.css'],
      components: { Footer: './src/components/Footer.astro' },
      tableOfContents: { minHeadingLevel: 2, maxHeadingLevel: 3 },
      lastUpdated: true,
      sidebar,
    }),
  ],
});
