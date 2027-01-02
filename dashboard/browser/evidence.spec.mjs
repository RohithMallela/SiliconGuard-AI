import {expect, test} from '@playwright/test';

const runs = 'https://api.github.com/repos/RohithMallela/SiliconGuard-AI/actions/runs?*';

test('archived evidence renders for all corners and keeps the rejected verdict', async ({page}) => {
  await page.route(runs, handler => handler.fulfill({
    json: {workflow_runs: [{path: '.github/workflows/ci.yml',
                            status: 'completed', conclusion: 'success', id: 53150395591}]},
  }));
  await page.goto('/');
  const observation = page.locator('.observation').filter({hasText: 'sg_alu32'});
  await expect(observation.locator('tbody tr')).toHaveCount(9);
  await expect(observation.locator('tbody')).toContainText('max_ss_100C_1v60');
  await expect(observation.locator('p.status')).toHaveText('Rejected');
  await expect(page.locator('#runs')).toContainText('SUCCESS');
  await observation.locator('summary').click();
  await expect(observation.getByText('design__max_slew_violation__count=21', {exact: true})).toBeVisible();
  await expect(observation.getByRole('link', {name: 'Open log'})).toHaveAttribute(
    'href', 'https://github.com/RohithMallela/SiliconGuard-AI/actions/runs/53149545942/job/164585381557',
  );
});

test('locale, theme and filtering work when GitHub is unavailable', async ({page}) => {
  await page.route(runs, handler => handler.abort());
  await page.goto('/');
  await expect(page.locator('#runs')).toContainText('GitHub status unavailable');
  await page.locator('#search').fill('M04');
  await expect(page.locator('.milestone')).toHaveCount(1);
  await page.locator('#filter').selectOption('planned');
  await expect(page.locator('.milestone')).toHaveCount(0);
  await page.locator('#language').selectOption('ar');
  await expect(page.locator('html')).toHaveAttribute('dir', 'rtl');
  await expect(page.locator('html')).toHaveAttribute('lang', 'ar');
  await page.locator('#theme').click();
  await expect(page.locator('html')).toHaveAttribute('data-theme', 'light');
  await page.reload();
  await expect(page.locator('html')).toHaveAttribute('data-theme', 'light');
  await expect(page.locator('html')).toHaveAttribute('dir', 'rtl');
  await expect(page.locator('.observation p.status').first()).toHaveText('مرفوض');
});

test('missing archive does not display timing numbers', async ({page}) => {
  await page.route(runs, handler => handler.abort());
  await page.route('**/evidence/sg_alu32.json', handler => handler.fulfill({status: 404}));
  await page.goto('/');
  const alu = page.locator('.observation').filter({hasText: 'sg_alu32'});
  await expect(alu).toContainText('Unavailable');
  await expect(alu.locator('table')).toHaveCount(0);
});
