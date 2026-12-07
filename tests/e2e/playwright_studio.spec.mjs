// Playwright E2E specification for Q1 Research OS v4.0 Studio (run when Playwright is installed):
//   npx --yes playwright test tests/e2e/playwright_studio.spec.mjs
import { test, expect } from '@playwright/test';
import { spawn } from 'node:child_process';
import fs from 'node:fs';
import os from 'node:os';
import path from 'node:path';

function startStudio(projectDir) {
  return new Promise((resolve, reject) => {
    const proc = spawn('python3', ['bin/rosctl.py', 'studio', '--project', projectDir, '--no-browser'], {
      cwd: path.resolve(process.cwd()),
      stdio: ['ignore', 'pipe', 'pipe'],
    });
    let out = '';
    const timer = setTimeout(() => reject(new Error(`Studio start timeout: ${out}`)), 15000);
    proc.stdout.on('data', (chunk) => {
      out += chunk.toString();
      const m = out.match(/http:\/\/127\.0\.0\.1:\d+\/\?token=[A-Za-z0-9_-]+/);
      if (m) {
        clearTimeout(timer);
        resolve({ proc, url: m[0] });
      }
    });
    proc.stderr.on('data', (chunk) => { out += chunk.toString(); });
    proc.on('exit', (code) => { clearTimeout(timer); reject(new Error(`Studio exited ${code}: ${out}`)); });
  });
}

test('Studio v4 E2E: Home, 13-stage Journey incl. human_review, EN/BN toggle, Hermes Learning, Escape key', async ({ page }) => {
  const tmp = fs.mkdtempSync(path.join(os.tmpdir(), 'q1os-pw-'));
  const proj = path.join(tmp, 'study');
  const init = spawn('python3', ['bin/rosctl.py', 'init', proj, '--domain', 'agriculture'], { stdio: 'inherit' });
  await new Promise((res, rej) => init.on('exit', (c) => (c === 0 ? res() : rej(new Error(`init ${c}`)))));

  const { proc, url } = await startStudio(proj);
  try {
    await page.goto(url);
    await expect(page.locator('main[role="main"]')).toBeVisible();
    await expect(page.locator('#pageTitle')).toHaveText('Home');

    // Switch to Bangla and verify translated headings
    await page.selectOption('#lang', 'bn');
    await expect(page.locator('#pageTitle')).toHaveText('হোম');
    await page.selectOption('#lang', 'en');

    // Navigate to Journey and verify all 13 stages including human_review
    await page.click('nav button:has-text("Journey")');
    await expect(page.locator('#crumb')).toContainText('All 13 stages');
    await expect(page.locator('text=Human review and sign-off')).toBeVisible();

    // Navigate to Report a problem (Hermes) and verify always-on Local Learning card
    await page.click('nav button:has-text("Report a problem")');
    await expect(page.locator('text=Hermes Local Learning')).toBeVisible();
    await page.fill('input[placeholder="Rule or correction to remember"]', 'Never duplicate captions below figures');
    await page.click('button:has-text("Save local lesson")');
    await expect(page.locator('#toasts')).toContainText('Saved');

    // Verify Escape key closes drawer cleanly
    await page.keyboard.press('Escape');
    await expect(page.locator('#drawer')).toBeHidden();
  } finally {
    proc.kill('SIGTERM');
    fs.rmSync(tmp, { recursive: true, force: true });
  }
});
