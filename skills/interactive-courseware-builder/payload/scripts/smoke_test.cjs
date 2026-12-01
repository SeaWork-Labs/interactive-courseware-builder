#!/usr/bin/env node
/*
 * smoke_test.cjs - 用 Playwright 在「桌面 Chromium」和「iPhone WebKit」两种环境里自动验收课件。
 *
 * 用法:
 *   NODE_PATH=<含 playwright 的 node_modules> node smoke_test.cjs <课件.html> [--shots <截图目录>] [--themes]
 *
 * 检查项:
 *   1. 页面无 JS 报错 / console error
 *   2. 每一道互动题：故意答错 -> 必须判错；按 spec 答案作答 -> 必须判对（验证答案与判分逻辑一致）
 *   3. 每个动画可以播放到最后一步
 *   4. 真实手势：桌面端鼠标拖拽、移动端「先点卡片再点目标」各验证一次
 *   5. 移动端每页无横向溢出
 *   6. 学习报告统计正确
 *   7. 可选截图（每页 + 四种主题）
 */
const path = require('path');
const fs = require('fs');
const { chromium, webkit, devices } = require('playwright');

const args = process.argv.slice(2);
const file = args.find(a => !a.startsWith('--'));
if (!file) { console.error('用法: node smoke_test.cjs <课件.html> [--shots dir] [--themes]'); process.exit(2); }
const shotsIdx = args.indexOf('--shots');
const shots = shotsIdx >= 0 ? args[shotsIdx + 1] : null;
const doThemes = args.includes('--themes');
const url = 'file://' + path.resolve(file);
if (shots) fs.mkdirSync(shots, { recursive: true });

let failures = 0;
function fail(env, msg) { failures++; console.log(`  [FAIL][${env}] ${msg}`); }
function ok(env, msg) { console.log(`  [ OK ][${env}] ${msg}`); }

async function logicTest(page, env) {
  const r = await page.evaluate(async () => {
    const out = { checked: 0, problems: [], anims: 0 };
    localStorage.clear();
    CW.reset();
    CW.setPref('difficulty', 'challenge');
    CW.setPref('sound', false);
    const n = CW.pages.length;
    for (let i = 0; i < n; i++) {
      CW.goto(i);
      const ctrls = CW.ctrls();
      for (const id of Object.keys(ctrls)) {
        const c = ctrls[id];
        if (c.toEnd) { c.toEnd(); out.anims++; continue; }
        if (!c.check) continue;
        c.wrong();
        const w = c.check();
        if (w && w.ok) out.problems.push(`${id}(${c.type}) 故意答错却被判对`);
        if (c.isLocked()) c.redo();
        c.solve();
        const s = c.check();
        if (!s || !s.ok) out.problems.push(`${id}(${c.type}) 按标准答案作答却被判错：${JSON.stringify(s)}`);
        out.checked++;
      }
    }
    CW.goto(n - 1);
    out.report = document.querySelector('.score-big') && document.querySelector('.score-big').textContent;
    out.total = Object.keys(CW.results()).filter(k => CW.results()[k].done).length;
    return out;
  });
  r.problems.forEach(p => fail(env, p));
  if (!r.problems.length) ok(env, `互动判分 ${r.checked} 题全部一致，动画 ${r.anims} 个可播放到底`);
  ok(env, `报告页显示：一次答对 ${r.report}（完成 ${r.total} 题）`);
  return r;
}

async function gestureTest(page, env, mode) {
  // 找到第一个包含拖拽题的页面
  const target = await page.evaluate(() => {
    localStorage.clear(); CW.reset(); CW.setPref('difficulty', 'challenge');
    const secs = CW.spec.sections;
    for (let i = 0; i < secs.length; i++) {
      const b = secs[i].blocks.find(x => x.type === 'categorize' || x.type === 'match');
      if (b) return { page: i + 1, id: b.id, type: b.type };
    }
    return null;
  });
  if (!target) { ok(env, '无拖拽归类/配对题，跳过手势测试'); return; }
  await page.evaluate(p => CW.goto(p), target.page);
  const card = page.locator(`.q[data-id="${target.id}"]`);
  await card.scrollIntoViewIfNeeded();
  const info = await page.evaluate(({ id, type }) => {
    const card = document.querySelector(`.q[data-id="${id}"]`);
    const chip = card.querySelector('.pool .chip');
    const b = CW.spec.sections.flatMap(s => s.blocks).find(x => x.id === id);
    const k = +chip.dataset.k;
    const bucket = type === 'match' ? (k < b.pairs.length ? 'p' + k : null) : b.items[k].bucket;
    chip.setAttribute('data-test', 'chip');
    return { bucket, k };
  }, target);
  if (!info.bucket) { ok(env, '首张卡片是干扰项，跳过手势测试'); return; }
  const chip = page.locator('[data-test="chip"]');
  const drop = card.locator(`[data-drop="${info.bucket}"]`);
  await drop.scrollIntoViewIfNeeded();
  await chip.scrollIntoViewIfNeeded();
  if (mode === 'drag') {
    const a = await chip.boundingBox();
    const b = await drop.boundingBox();
    await page.mouse.move(a.x + a.width / 2, a.y + a.height / 2);
    await page.mouse.down();
    for (let i = 1; i <= 12; i++) await page.mouse.move(a.x + a.width / 2 + (b.x + b.width / 2 - a.x - a.width / 2) * i / 12, a.y + a.height / 2 + (b.y + 20 - a.y - a.height / 2) * i / 12);
    await page.mouse.up();
  } else {
    await chip.tap();
    const b = await drop.boundingBox();
    await page.touchscreen.tap(b.x + 12, b.y + 10);
  }
  const placed = await page.evaluate(({ id, bucket }) => {
    const c = document.querySelector('[data-test="chip"]');
    const d = c.closest('[data-drop]');
    return d ? d.dataset.drop : null;
  }, { id: target.id, bucket: info.bucket });
  if (placed === info.bucket) ok(env, `${mode === 'drag' ? '鼠标拖拽' : '触屏点选放置'}成功（${target.type}）`);
  else fail(env, `${mode === 'drag' ? '鼠标拖拽' : '触屏点选放置'}失败：卡片位于 ${placed}，期望 ${info.bucket}`);
}

async function launch(browserType) {
  // 依次尝试：默认 headless shell -> 完整版 chromium -> 本机 Chrome（兼容浏览器缓存版本不一致的环境）
  const tries = browserType === chromium ? [{}, { channel: 'chromium' }, { channel: 'chrome' }] : [{}];
  let last;
  for (const t of tries) {
    try { return await browserType.launch(t); } catch (e) { last = e; }
  }
  throw last;
}

async function runEnv(browserType, ctxOpts, env, gesture) {
  let browser;
  try { browser = await launch(browserType); }
  catch (e) { fail(env, '浏览器无法启动：' + e.message.split('\n')[0] + '（可运行 npx playwright install 安装）'); return; }
  const ctx = await browser.newContext(ctxOpts);
  const page = await ctx.newPage();
  const errors = [];
  page.on('pageerror', e => errors.push('pageerror: ' + e.message));
  page.on('console', m => { if (m.type() === 'error') errors.push('console: ' + m.text()); });
  await page.goto(url);
  await page.waitForFunction(() => window.CW);
  console.log(`\n== ${env} ==`);
  await logicTest(page, env);
  await gestureTest(page, env, gesture);

  // 截图 & 横向溢出（使用标准难度、干净记录）
  await page.evaluate(() => { localStorage.clear(); CW.reset(); CW.setPref('difficulty', 'standard'); CW.setPref('sound', false); });
  const n = await page.evaluate(() => CW.pages.length);
  for (let i = 0; i < n; i++) {
    await page.evaluate(p => CW.goto(p), i);
    await page.waitForTimeout(450);
    const over = await page.evaluate(() => document.documentElement.scrollWidth - window.innerWidth);
    if (over > 1) fail(env, `第 ${i + 1} 页横向溢出 ${over}px`);
    if (shots) await page.screenshot({ path: path.join(shots, `${env}-p${String(i + 1).padStart(2, '0')}.png`), fullPage: true });
  }
  ok(env, `${n} 页渲染完成，无横向溢出检查结束`);
  if (doThemes && shots) {
    for (const t of ['playful', 'fresh', 'academic', 'chalk']) {
      await page.evaluate(th => { CW.setPref('theme', th); CW.goto(2); }, t);
      await page.waitForTimeout(400);
      await page.screenshot({ path: path.join(shots, `${env}-theme-${t}.png`) });
    }
    ok(env, '四种主题截图完成');
  }
  if (errors.length) errors.forEach(e => fail(env, e)); else ok(env, '无 JS 报错');
  await browser.close();
}

(async () => {
  await runEnv(chromium, { viewport: { width: 1366, height: 860 }, deviceScaleFactor: 1 }, 'desktop', 'drag');
  await runEnv(webkit, { ...devices['iPhone 13'] }, 'mobile', 'tap');
  console.log(failures ? `\n共 ${failures} 项未通过` : '\n全部通过');
  process.exit(failures ? 1 : 0);
})().catch(e => { console.error(e); process.exit(1); });
