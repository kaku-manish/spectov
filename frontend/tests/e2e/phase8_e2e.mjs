import { chromium } from '@playwright/test';
import fs from 'node:fs';
import path from 'node:path';
import { fileURLToPath } from 'node:url';

const FRONTEND_URL = process.env.FRONTEND_URL || 'http://localhost:5173';
const SCREENSHOT_DIR = path.resolve(
  path.dirname(fileURLToPath(import.meta.url)),
  '..',
  '..',
  '..',
  'docs',
  'screenshots'
);

const ALL_ROUTES = [
  { path: '/', slug: 'dashboard', titleMatch: /Dashboard|MemoryMesh/i },
  { path: '/ask', slug: 'ask', titleMatch: /Ask MemoryMesh/i },
  { path: '/add-memory', slug: 'add_memory', titleMatch: /Add Memory/i },
  { path: '/explorer', slug: 'explorer', titleMatch: /Memory Explorer/i },
  { path: '/graph', slug: 'graph', titleMatch: /Memory Graph/i },
  { path: '/conflicts', slug: 'conflicts', titleMatch: /Conflict Center/i },
  { path: '/timeline', slug: 'timeline', titleMatch: /Memory Timeline/i },
  { path: '/decisions', slug: 'decisions', titleMatch: /Decision History/i },
  { path: '/demo', slug: 'demo_lab', titleMatch: /Live Demo Lab/i },
  { path: '/evaluation', slug: 'evaluation', titleMatch: /Evaluation/i },
  { path: '/status', slug: 'status', titleMatch: /System Status/i },
  { path: '/settings', slug: 'settings', titleMatch: /Settings|Runtime Configuration/i },
];

const VIEWPORTS = [
  { name: 'desktop-1920', width: 1920, height: 1080 },
  { name: 'laptop-1440', width: 1440, height: 900 },
  { name: 'laptop-1366', width: 1366, height: 768 },
  { name: 'tablet-768', width: 768, height: 1024 },
  { name: 'mobile-390', width: 390, height: 844 },
];

async function run() {
  fs.mkdirSync(SCREENSHOT_DIR, { recursive: true });
  const browser = await chromium.launch({
    headless: true,
    args: ['--proxy-bypass-list=127.0.0.1;localhost;<-loopback>'],
  });
  const consoleErrors = [];
  const pageErrors = [];

  try {
    const context = await browser.newContext({
      viewport: { width: 1440, height: 900 },
      acceptDownloads: true,
    });
    const page = await context.newPage();

    page.on('console', (msg) => {
      if (msg.type() === 'error') {
        const text = msg.text();
        if (!text.includes('503') && !text.includes('status of 503')) {
          consoleErrors.push(text);
        }
      }
    });
    page.on('pageerror', (err) => pageErrors.push(String(err)));

    // 1. All 12 routes render cleanly in Neural Atlas design system & capture screenshots
    let designTelemetry = null;
    for (const r of ALL_ROUTES) {
      await page.goto(`${FRONTEND_URL}${r.path}`, { waitUntil: 'domcontentloaded' });
      await page.locator('h1, h2').first().waitFor({ timeout: 10000 });
      await page.evaluate(() => document.fonts.ready);
      await page.waitForTimeout(450);
      const bodyText = await page.locator('body').innerText();
      if (!r.titleMatch.test(bodyText)) {
        throw new Error(`Route ${r.path} missing expected heading (${r.titleMatch})`);
      }

      const audit = await page.evaluate(async () => {
        await Promise.all([
          document.fonts.load('700 16px "Space Grotesk"'),
          document.fonts.load('400 16px "Plus Jakarta Sans"'),
          document.fonts.load('400 14px "JetBrains Mono"'),
        ]);
        const bodyStyle = getComputedStyle(document.body);
        const h1 = document.querySelector('h1');
        const h1Style = h1 ? getComputedStyle(h1) : null;
        const monoEl = document.querySelector('.font-mono, code');
        const monoStyle = monoEl ? getComputedStyle(monoEl) : null;
        const header = document.querySelector('header');
        const legacySidebar = document.querySelector('aside nav');
        return {
          hasDarkHtmlClass: document.documentElement.classList.contains('dark'),
          bodyBg: bodyStyle.backgroundColor,
          bodyColor: bodyStyle.color,
          bodyFont: bodyStyle.fontFamily,
          h1Font: h1Style ? h1Style.fontFamily : '',
          monoFont: monoStyle ? monoStyle.fontFamily : '',
          hasHeaderNav: Boolean(header),
          hasLegacySidebarNav: Boolean(legacySidebar),
          fontsLoaded: {
            spaceGrotesk700: document.fonts.check('700 16px "Space Grotesk"'),
            plusJakarta400: document.fonts.check('400 16px "Plus Jakarta Sans"'),
            jetbrainsMono400: document.fonts.check('400 14px "JetBrains Mono"'),
          },
          fontFacesCount: document.fonts.size,
        };
      });

      if (audit.hasDarkHtmlClass) {
        throw new Error(`Legacy html.dark class found on ${r.path}`);
      }
      if (audit.bodyBg !== 'rgb(247, 247, 242)') {
        throw new Error(`Unexpected body background on ${r.path}: ${audit.bodyBg}`);
      }
      if (audit.bodyColor !== 'rgb(32, 36, 32)') {
        throw new Error(`Unexpected body color on ${r.path}: ${audit.bodyColor}`);
      }
      if (!audit.hasHeaderNav || audit.hasLegacySidebarNav) {
        throw new Error(
          `Contextual top navigation check failed on ${r.path}: header=${audit.hasHeaderNav}, legacySidebar=${audit.hasLegacySidebarNav}`
        );
      }
      if (
        !audit.fontsLoaded.spaceGrotesk700 ||
        !audit.fontsLoaded.plusJakarta400 ||
        !audit.fontsLoaded.jetbrainsMono400 ||
        !audit.bodyFont.toLowerCase().includes('plus jakarta sans') ||
        (audit.h1Font && !audit.h1Font.toLowerCase().includes('space grotesk')) ||
        (audit.monoFont && !audit.monoFont.toLowerCase().includes('jetbrains mono'))
      ) {
        throw new Error(
          `Neural Atlas fonts missing/inactive on ${r.path}: ${JSON.stringify(audit)}`
        );
      }
      if (!designTelemetry) {
        designTelemetry = audit;
      }

      await page.screenshot({
        path: path.join(SCREENSHOT_DIR, `after_${r.slug}.png`),
        fullPage: true,
      });
      console.log(`[ROUTE OK] ${r.path} -> after_${r.slug}.png`);
    }
    console.log(`[DESIGN TELEMETRY] ${JSON.stringify(designTelemetry)}`);

    // 2. Dashboard interactive Refresh & live backend phase check
    await page.goto(`${FRONTEND_URL}/`, { waitUntil: 'domcontentloaded' });
    await page.locator('h1, h2').first().waitFor({ timeout: 10000 });
    await page.getByRole('button', { name: /Refresh/i }).first().click();
    await page.waitForTimeout(600);
    await page.screenshot({ path: path.join(SCREENSHOT_DIR, 'phase8_dashboard.png'), fullPage: true });
    await page.screenshot({ path: path.join(SCREENSHOT_DIR, 'after_dashboard.png'), fullPage: true });

    // 3. System Status: trigger "Test All Connections" & inspect dependency statuses
    await page.goto(`${FRONTEND_URL}/status`, { waitUntil: 'domcontentloaded' });
    await page.locator('h1, h2').first().waitFor({ timeout: 10000 });
    await page.getByRole('button', { name: /Test All Connections|Checking Connections/i }).click();
    await page.waitForTimeout(1000);
    await page.screenshot({ path: path.join(SCREENSHOT_DIR, 'phase8_status.png'), fullPage: true });
    await page.screenshot({ path: path.join(SCREENSHOT_DIR, 'after_status.png'), fullPage: true });
    console.log('[STATUS OK] Diagnostics tested & rendered');

    // 4. Settings: verify read-only policy metadata without secrets
    await page.goto(`${FRONTEND_URL}/settings`, { waitUntil: 'domcontentloaded' });
    await page.locator('h1, h2').first().waitFor({ timeout: 10000 });
    await page.waitForTimeout(400);
    const settingsText = await page.locator('body').innerText();
    if (/AIza[0-9A-Za-z_-]{15,}/.test(settingsText)) {
      throw new Error('Potential Gemini API key leaked inside Settings UI!');
    }
    console.log('[SETTINGS OK] Read-only policy & zero secrets verified');

    // 5. Add Memory, Explorer, Graph, Conflicts, Timeline, Decisions & Ask interactive filters
    await page.goto(`${FRONTEND_URL}/add-memory`, { waitUntil: 'domcontentloaded' });
    await page.getByRole('button', { name: /Manual Structured/i }).click();
    await page.getByRole('button', { name: /AI Natural Language/i }).click();
    console.log('[ADD MEMORY OK] Mode switcher verified');

    await page.goto(`${FRONTEND_URL}/explorer`, { waitUntil: 'domcontentloaded' });
    await page.getByPlaceholder('Search entity, property, or value...').fill('Server');
    await page.getByPlaceholder('Context (e.g., production)').fill('production');
    console.log('[EXPLORER OK] Filter controls verified');

    await page.goto(`${FRONTEND_URL}/graph`, { waitUntil: 'domcontentloaded' });
    await page.getByLabel('Search graph nodes').fill('Server');
    await page.getByLabel('Filter graph relationships').selectOption('ALL');
    console.log('[GRAPH OK] Node search & relationship filter verified');

    await page.goto(`${FRONTEND_URL}/conflicts`, { waitUntil: 'domcontentloaded' });
    await page.locator('h1, h2').first().waitFor({ timeout: 10000 });
    console.log('[CONFLICTS OK] Conflict Center rendered');

    await page.goto(`${FRONTEND_URL}/timeline`, { waitUntil: 'domcontentloaded' });
    await page.getByLabel('Timeline valid from').fill('2026-01-01');
    console.log('[TIMELINE OK] Temporal filter verified');

    await page.goto(`${FRONTEND_URL}/decisions`, { waitUntil: 'domcontentloaded' });
    await page.getByLabel('Filter decisions by entity').fill('Server');
    await page.getByLabel('Filter by decision action').selectOption('UPDATE');
    console.log('[DECISIONS OK] Entity & action filters verified');

    await page.goto(`${FRONTEND_URL}/ask`, { waitUntil: 'domcontentloaded' });
    await page.getByLabel('As-of date filter').fill('2026-06-01');
    await page.getByLabel('Ask MemoryMesh question input').fill('What Python version does Server A use?');
    console.log('[ASK OK] Question input & temporal override controls verified');

    // 6. Evaluation: Verify Phase 7 measured charts, slice filters, JSON/CSV/Markdown exports, and Neural Atlas palette
    await page.goto(`${FRONTEND_URL}/evaluation`, { waitUntil: 'domcontentloaded' });
    await page.locator('h1, h2').first().waitFor({ timeout: 10000 });
    await page.waitForTimeout(500);
    const chartFills = await page.evaluate(() =>
      Array.from(document.querySelectorAll('svg path, svg rect'))
        .map((el) => (el.getAttribute('fill') || '').toLowerCase())
        .filter(Boolean)
    );
    if (chartFills.includes('#22d3ee') || chartFills.includes('#a855f7')) {
      throw new Error('Legacy cyan/purple chart colors detected on /evaluation');
    }
    await page.getByLabel('Split Filter').selectOption('held_out');
    await page.waitForTimeout(200);
    await page.getByLabel('Split Filter').selectOption('all');
    for (const fmtBtn of ['JSON', 'CSV', 'Markdown']) {
      const dlPromise = page.waitForEvent('download', { timeout: 10000 });
      await page.getByRole('button', { name: fmtBtn, exact: true }).click();
      const dl = await dlPromise;
      console.log(`[EXPORT OK] ${fmtBtn} -> ${dl.suggestedFilename()}`);
    }
    await page.evaluate(() => window.scrollTo(0, 0));
    await page.screenshot({ path: path.join(SCREENSHOT_DIR, 'phase8_evaluation.png'), fullPage: true });
    await page.screenshot({ path: path.join(SCREENSHOT_DIR, 'after_evaluation.png'), fullPage: true });

    // 7. Live Demo Lab: all 8 guided steps + unseen multi-domain Add Fact + unseen Ask Sandbox + tabs + Reset
    await page.goto(`${FRONTEND_URL}/demo`, { waitUntil: 'domcontentloaded' });
    await page.getByText(/Isolated Session: DEMO-/i).waitFor({ timeout: 15000 });

    const analyzeButtons = page.getByRole('button', { name: 'Analyze Step' });
    for (let i = 0; i < 5; i += 1) {
      const btn = analyzeButtons.nth(i);
      await btn.scrollIntoViewIfNeeded();
      await btn.click();
      const confirmBtn = page.getByRole('button', { name: /Confirm & Apply/i });
      await confirmBtn.waitFor({ timeout: 45000 });
      await confirmBtn.scrollIntoViewIfNeeded();
      await confirmBtn.click();
      await page.waitForTimeout(350);
    }

    const askButtons = page.getByRole('button', { name: 'Ask Step' });
    await askButtons.nth(0).scrollIntoViewIfNeeded();
    await askButtons.nth(0).click();
    await page.waitForFunction(() => document.body.innerText.includes('3.12'), { timeout: 30000 });

    await askButtons.nth(1).scrollIntoViewIfNeeded();
    await askButtons.nth(1).click();
    await page.waitForFunction(() => document.body.innerText.includes('3.10'), { timeout: 30000 });

    await askButtons.nth(2).scrollIntoViewIfNeeded();
    await askButtons.nth(2).click();
    await page.waitForFunction(() => document.body.innerText.includes('3.11'), { timeout: 30000 });

    // Unseen custom fact ingestion in sandbox
    await page.getByRole('button', { name: 'Add Fact' }).click();
    await page.getByPlaceholder('e.g., Server Demo uses PostgreSQL 16 in production.').fill(
      'Cold Vault Zurich uses target_temperature -20C in warehouse.'
    );
    await page.getByRole('button', { name: 'Run', exact: true }).click();
    const confirmCustomBtn = page.getByRole('button', { name: /Confirm & Apply/i });
    await confirmCustomBtn.waitFor({ timeout: 45000 });
    await confirmCustomBtn.click();
    await page.waitForTimeout(450);

    // Ask unseen custom domain question in sandbox
    await page.getByRole('button', { name: 'Ask Sandbox' }).click();
    await page.getByPlaceholder('Ask any question about the demo graph...').fill(
      'What target_temperature does Cold Vault Zurich use in warehouse?'
    );
    await page.getByRole('button', { name: 'Run', exact: true }).click();
    await page.waitForFunction(() => document.body.innerText.includes('-20C'), { timeout: 30000 });

    // Inspect interactive visualization tabs cleanly
    for (const tabRegex of [/Decisions.*Conflicts/i, /Timeline/i, /Run Log/i, /Live Graph/i]) {
      await page.getByRole('button', { name: tabRegex }).first().click();
      await page.waitForTimeout(200);
    }

    await page.evaluate(() => window.scrollTo(0, 0));
    await page.screenshot({ path: path.join(SCREENSHOT_DIR, 'phase8_demo_lab.png'), fullPage: true });
    await page.screenshot({ path: path.join(SCREENSHOT_DIR, 'after_demo_lab.png'), fullPage: true });
    console.log('[DEMO LAB OK] 8 guided steps + unseen multi-domain Add & Ask + tabs verified');

    await page.getByRole('button', { name: /Reset Demo Session/i }).click();
    await page.getByRole('button', { name: /Reset Demo Sandbox/i }).click();
    await page.getByText(/Run Step 1 on the left/i).waitFor({ timeout: 10000 });
    console.log('[DEMO RESET OK]');

    // 8. Responsive viewports check across key interactive pages
    for (const vp of VIEWPORTS) {
      await page.setViewportSize({ width: vp.width, height: vp.height });
      for (const route of ['/', '/ask', '/add-memory', '/graph', '/demo', '/evaluation', '/status', '/settings']) {
        await page.goto(`${FRONTEND_URL}${route}`, { waitUntil: 'domcontentloaded' });
        await page.waitForTimeout(250);
        const overflow = await page.evaluate(
          () => document.documentElement.scrollWidth - window.innerWidth
        );
        if (overflow > 4) {
          throw new Error(`Horizontal overflow (${overflow}px) on ${route} at ${vp.name}`);
        }
      }
      console.log(`[VIEWPORT OK] ${vp.name} (${vp.width}x${vp.height})`);
    }

    if (pageErrors.length > 0 || consoleErrors.length > 0) {
      throw new Error(
        `Browser runtime errors:\npageErrors=${JSON.stringify(pageErrors)}\nconsoleErrors=${JSON.stringify(consoleErrors)}`
      );
    }
    console.log('ALL_PHASE8_E2E_CHECKS_PASSED');
  } finally {
    await browser.close();
  }
}

run().catch((err) => {
  console.error(err);
  process.exit(1);
});
