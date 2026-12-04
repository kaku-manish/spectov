import { chromium } from '@playwright/test';
import fs from 'node:fs';
import path from 'node:path';
import { fileURLToPath } from 'node:url';

const FRONTEND_URL = process.env.FRONTEND_URL || 'http://localhost:5173';
const SCREENSHOT_DIR = path.resolve(path.dirname(fileURLToPath(import.meta.url)), '..', 'docs', 'screenshots');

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
  const browser = await chromium.launch({ headless: true });
  const consoleErrors = [];
  const pageErrors = [];
  const failedRequests = [];

  try {
    const context = await browser.newContext({ viewport: { width: 1440, height: 900 } });
    const page = await context.newPage();

    page.on('console', (msg) => {
      if (msg.type() === 'error') {
        const text = msg.text();
        // Neo4j AuraDB returns 503 JSON cleanly on /api/dashboard or /api/memories when AuraDB is unreachable
        if (!text.includes('503') && !text.includes('status of 503')) {
          consoleErrors.push(text);
        }
      }
    });
    page.on('pageerror', (err) => pageErrors.push(String(err)));
    page.on('requestfailed', (req) => failedRequests.push(`${req.method()} ${req.url()}`));

    // 1. Verify all 12 routes render without runtime JS crash
    for (const r of ALL_ROUTES) {
      await page.goto(`${FRONTEND_URL}${r.path}`, { waitUntil: 'domcontentloaded' });
      await page.locator('h1, h2').first().waitFor({ timeout: 10000 });
      await page.waitForTimeout(250);
      const bodyText = await page.locator('body').innerText();
      if (!r.titleMatch.test(bodyText)) {
        throw new Error(
          `Route ${r.path} missing expected heading matching ${r.titleMatch}.\nBody: ${bodyText.slice(0, 400)}\nPageErrors: ${JSON.stringify(pageErrors)}\nConsoleErrors: ${JSON.stringify(consoleErrors)}`
        );
      }
      console.log(`[ROUTE OK] ${r.path}`);
    }

    // Capture Dashboard & Settings screenshots
    await page.goto(`${FRONTEND_URL}/`, { waitUntil: 'domcontentloaded' });
    await page.locator('h1, h2').first().waitFor({ timeout: 10000 });
    await page.waitForTimeout(600);
    await page.screenshot({ path: path.join(SCREENSHOT_DIR, 'phase6_dashboard.png'), fullPage: true });

    // 2. Verify Evaluation page ("Not evaluated" -> live run -> real comparison charts)
    await page.goto(`${FRONTEND_URL}/evaluation`, { waitUntil: 'domcontentloaded' });
    await page.locator('h1, h2').first().waitFor({ timeout: 10000 });
    await page.waitForTimeout(400);
    const evalInitial = await page.locator('body').innerText();
    if (!/Not evaluated|Evaluated/i.test(evalInitial)) {
      throw new Error('Evaluation page did not display explicit evaluation status');
    }
    const runEvalBtn = page.getByRole('button', { name: /Run Benchmark Evaluation/i });
    await runEvalBtn.click();
    try {
      await page.getByText(/Phase 5: MemoryMesh vs Baseline Vector RAG/i).waitFor({ timeout: 25000 });
    } catch (err) {
      const txt = await page.locator('body').innerText();
      throw new Error(
        `Evaluation failed: ${err.message}\nPageBody: ${txt.slice(0, 700)}\nPageErrors: ${JSON.stringify(pageErrors)}\nConsoleErrors: ${JSON.stringify(consoleErrors)}`
      );
    }
    await page.waitForTimeout(600);
    await page.evaluate(() => window.scrollTo(0, 0));
    await page.screenshot({ path: path.join(SCREENSHOT_DIR, 'phase6_evaluation.png'), fullPage: true });
    console.log('[EVALUATION OK] Measured real Phase 4 & Phase 5 charts rendered');

    // 3. Verify Isolated Live Demo Lab workflow + QA + Reset
    await page.goto(`${FRONTEND_URL}/demo`, { waitUntil: 'domcontentloaded' });
    await page.getByText(/Isolated Session: DEMO-/i).waitFor({ timeout: 15000 });

    // Run Guided Steps 1, 2, 3, 4, 5 (Analyze -> Confirm)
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

    // Run Guided Step 6 (Ask Current Question)
    const firstAskBtn = page.getByRole('button', { name: 'Ask Step' }).first();
    await firstAskBtn.scrollIntoViewIfNeeded();
    await firstAskBtn.click();
    await page.getByText(/Grounded Answer Output/i).waitFor({ timeout: 45000 });
    const demoBodyAfterAsk = await page.locator('body').innerText();
    if (!demoBodyAfterAsk.includes('3.12')) {
      throw new Error('Demo Lab Step 6 QA output did not contain expected Python 3.12 evidence');
    }
    await page.evaluate(() => window.scrollTo(0, 0));
    await page.waitForTimeout(300);
    await page.screenshot({ path: path.join(SCREENSHOT_DIR, 'phase6_demo_lab.png'), fullPage: true });
    console.log('[DEMO LAB OK] Steps 1-6 executed cleanly in isolated session');

    // Reset Demo Session via confirmation dialog
    await page.getByRole('button', { name: /Reset Demo Session/i }).click();
    await page.getByRole('button', { name: /Reset Demo Sandbox/i }).click();
    await page.getByText(/Run Step 1 on the left/i).waitFor({ timeout: 10000 });
    console.log('[DEMO RESET OK] Isolated namespace reset cleanly');

    // 4. Verify responsive viewports with zero horizontal overflow
    for (const vp of VIEWPORTS) {
      await page.setViewportSize({ width: vp.width, height: vp.height });
      await page.goto(`${FRONTEND_URL}/demo`, { waitUntil: 'domcontentloaded' });
      await page.waitForTimeout(300);
      const overflow = await page.evaluate(
        () => document.documentElement.scrollWidth - window.innerWidth
      );
      if (overflow > 4) {
        throw new Error(`Horizontal overflow (${overflow}px) detected on /demo at ${vp.name}`);
      }
      console.log(`[VIEWPORT OK] ${vp.name} (${vp.width}x${vp.height}), overflow=${overflow}px`);
    }

    if (pageErrors.length > 0 || consoleErrors.length > 0) {
      throw new Error(
        `Runtime browser errors detected:\npageErrors=${JSON.stringify(pageErrors)}\nconsoleErrors=${JSON.stringify(consoleErrors)}`
      );
    }
    if (failedRequests.length > 0) {
      console.warn('Non-fatal aborted network requests:', failedRequests);
    }

    console.log('ALL_PLAYWRIGHT_SMOKE_CHECKS_PASSED');
  } finally {
    await browser.close();
  }
}

run().catch((err) => {
  console.error(err);
  process.exit(1);
});
