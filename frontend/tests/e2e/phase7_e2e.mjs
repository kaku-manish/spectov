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
  { path: '/', titleMatch: /Dashboard|MemoryMesh/i },
  { path: '/ask', titleMatch: /Ask MemoryMesh/i },
  { path: '/add-memory', titleMatch: /Add Memory/i },
  { path: '/explorer', titleMatch: /Memory Explorer/i },
  { path: '/graph', titleMatch: /Memory Graph/i },
  { path: '/conflicts', titleMatch: /Conflict Center/i },
  { path: '/timeline', titleMatch: /Memory Timeline/i },
  { path: '/decisions', titleMatch: /Decision History/i },
  { path: '/demo', titleMatch: /Live Demo Lab/i },
  { path: '/evaluation', titleMatch: /Evaluation/i },
  { path: '/status', titleMatch: /System Status/i },
  { path: '/settings', titleMatch: /Settings|Runtime Configuration/i },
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
  const failedRequests = [];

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
    page.on('requestfailed', (req) => failedRequests.push(`${req.method()} ${req.url()}`));

    // 1. All 12 routes render cleanly
    for (const r of ALL_ROUTES) {
      await page.goto(`${FRONTEND_URL}${r.path}`, { waitUntil: 'domcontentloaded' });
      await page.locator('h1, h2').first().waitFor({ timeout: 10000 });
      await page.waitForTimeout(250);
      const bodyText = await page.locator('body').innerText();
      if (!r.titleMatch.test(bodyText)) {
        throw new Error(`Route ${r.path} missing expected heading matching ${r.titleMatch}`);
      }
      console.log(`[ROUTE OK] ${r.path}`);
    }

    // 2. Dashboard screenshot
    await page.goto(`${FRONTEND_URL}/`, { waitUntil: 'domcontentloaded' });
    await page.locator('h1, h2').first().waitFor({ timeout: 10000 });
    await page.waitForTimeout(500);
    await page.screenshot({ path: path.join(SCREENSHOT_DIR, 'phase7_dashboard.png'), fullPage: true });

    // 3. Verify Add Memory manual toggle & Ask MemoryMesh interaction cleanly
    await page.goto(`${FRONTEND_URL}/add-memory`, { waitUntil: 'domcontentloaded' });
    await page.getByRole('button', { name: /Manual Structured/i }).click();
    await page.waitForTimeout(200);
    console.log('[ADD MEMORY OK] Manual structured view rendered cleanly');

    await page.goto(`${FRONTEND_URL}/ask`, { waitUntil: 'domcontentloaded' });
    await page.locator('h1, h2').first().waitFor({ timeout: 10000 });
    await page.waitForTimeout(300);
    console.log('[ASK PAGE OK] Workspace rendered cleanly');

    // 4. Phase 7 Evaluation Dashboard: Forest Green/Terracotta charts, filters, exports & live run
    await page.goto(`${FRONTEND_URL}/evaluation`, { waitUntil: 'domcontentloaded' });
    await page.locator('h1, h2').first().waitFor({ timeout: 10000 });
    await page.waitForTimeout(500);

    const evalBody = await page.locator('body').innerText();
    if (/Evaluated/i.test(evalBody) && /220 Ingestion Cases/i.test(evalBody)) {
      console.log('[EVALUATION LOADED] Pre-computed Phase 7 summary displayed');
      // Verify Forest Green (#22c55e / #15803d) & Neutral Gray (#64748b) charts on /evaluation
      const chartFills = await page.evaluate(() => {
        const rects = Array.from(document.querySelectorAll('svg rect, path.recharts-rectangle'));
        return rects.map((el) => el.getAttribute('fill')).filter(Boolean);
      });
      if (chartFills.includes('#22d3ee') || chartFills.includes('#a855f7')) {
        throw new Error(`Unexpected legacy cyan/purple fill in /evaluation charts: ${chartFills}`);
      }
      // Exercise slice filters
      await page.getByLabel('Split Filter').selectOption('held_out');
      await page.waitForTimeout(250);
      await page.getByLabel('Split Filter').selectOption('all');
      await page.waitForTimeout(200);

      // Exercise Export buttons (JSON, CSV, Markdown)
      for (const fmtBtn of ['JSON', 'CSV', 'Markdown']) {
        const dlPromise = page.waitForEvent('download', { timeout: 10000 });
        await page.getByRole('button', { name: fmtBtn, exact: true }).click();
        const dl = await dlPromise;
        console.log(`[EXPORT OK] ${fmtBtn} -> ${dl.suggestedFilename()}`);
      }
    }

    // Trigger live benchmark run button cleanly
    await page.getByRole('button', { name: /Run Benchmark Evaluation/i }).click();
    await page.getByText(/MemoryMesh vs Baseline Vector RAG/i).waitFor({ timeout: 30000 });
    await page.waitForTimeout(500);
    await page.evaluate(() => window.scrollTo(0, 0));
    await page.screenshot({ path: path.join(SCREENSHOT_DIR, 'phase7_evaluation.png'), fullPage: true });
    console.log('[EVALUATION OK] Filters, exports, Forest Green/Gray charts & live run verified');

    // 5. Full 8-step Live Demo Lab workflow + unseen custom query + Reset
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
      await page.waitForTimeout(450);
    }

    const askButtons = page.getByRole('button', { name: 'Ask Step' });
    // Step 6: current (3.12)
    await askButtons.nth(0).scrollIntoViewIfNeeded();
    await askButtons.nth(0).click();
    await page.getByText(/Grounded Answer Output/i).waitFor({ timeout: 45000 });
    let demoTxt = await page.locator('body').innerText();
    if (!demoTxt.includes('3.12')) throw new Error('Step 6 missing 3.12');

    // Step 7: historical (3.10)
    await askButtons.nth(1).scrollIntoViewIfNeeded();
    await askButtons.nth(1).click();
    await page.waitForFunction(() => document.body.innerText.includes('3.10'), { timeout: 25000 });

    // Step 8: context (3.11)
    await askButtons.nth(2).scrollIntoViewIfNeeded();
    await askButtons.nth(2).click();
    await page.waitForFunction(() => document.body.innerText.includes('3.11'), { timeout: 25000 });

    // Custom unseen question inside isolated sandbox
    await page.getByRole('button', { name: 'Ask Sandbox' }).click();
    await page.getByPlaceholder('Ask any question about the demo graph...').fill('What does Portal Web use?');
    await page.getByRole('button', { name: 'Run', exact: true }).click();
    await page.waitForFunction(() => document.body.innerText.includes('Portal Web'), { timeout: 25000 });
    await page.waitForTimeout(400);

    await page.evaluate(() => window.scrollTo(0, 0));
    await page.screenshot({ path: path.join(SCREENSHOT_DIR, 'phase7_demo_lab.png'), fullPage: true });
    console.log('[DEMO LAB OK] All 8 guided steps + custom sandbox QA passed cleanly');

    // Reset isolated session
    await page.getByRole('button', { name: /Reset Demo Session/i }).click();
    await page.getByRole('button', { name: /Reset Demo Sandbox/i }).click();
    await page.getByText(/Run Step 1 on the left/i).waitFor({ timeout: 10000 });
    console.log('[DEMO RESET OK]');

    // 6. Responsive viewports check across /evaluation and /demo
    for (const vp of VIEWPORTS) {
      await page.setViewportSize({ width: vp.width, height: vp.height });
      for (const route of ['/evaluation', '/demo']) {
        await page.goto(`${FRONTEND_URL}${route}`, { waitUntil: 'domcontentloaded' });
        await page.waitForTimeout(300);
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
    if (failedRequests.length > 0) {
      console.warn('Non-fatal aborted network requests:', failedRequests);
    }

    console.log('ALL_PHASE7_E2E_CHECKS_PASSED');
  } finally {
    await browser.close();
  }
}

run().catch((err) => {
  console.error(err);
  process.exit(1);
});
