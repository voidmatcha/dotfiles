import { chromium } from "playwright-core";
import { readFileSync } from "node:fs";
import { pathToFileURL } from "node:url";
import assert from "node:assert/strict";

// Run from the project directory. Each check describes a settled frame in qa.html.
// A hotspot is the upper-left corner of the first box, in viewport coordinates.
const { viewport, durationInFrames, checks, spacing } = JSON.parse(
  readFileSync("motion.json", "utf8"),
);
assert(
  checks.length && Number.isInteger(durationInFrames),
  "Missing checks or duration",
);
for (const [index, check] of checks.entries()) {
  const {
    frame,
    visible = [],
    absent = [],
    hotspot = [],
    separate = [],
  } = check;
  assert(
    Number.isInteger(frame) &&
      frame > (checks[index - 1]?.frame ?? -1) &&
      frame < durationInFrames,
    "Frames must be ordered, unique and within the film: " + frame,
  );
  for (const pair of [hotspot, separate])
    assert([0, 2].includes(pair.length), "Expected a pair");
  const ratios = check.ratios ?? [];
  assert(Array.isArray(ratios), "Expected ratios array");
  for (const { pair, metric, range, intent } of ratios) {
    assert(
      Array.isArray(pair) && pair.length === 2 && pair[0] !== pair[1],
      "Expected two different ratio targets",
    );
    assert(
      ["fontSize", "width", "height"].includes(metric),
      "Invalid ratio metric",
    );
    if (range !== undefined)
      assert(
        Array.isArray(range) &&
          range.length === 2 &&
          range.every((n) => Number.isFinite(n) && n > 0) &&
          range[0] <= range[1],
        "Invalid ratio range",
      );
    if (intent !== undefined)
      assert(
        typeof intent === "string" && intent.trim(),
        "Explain deliberate emphasis",
      );
  }
  const names = [
    ...visible,
    ...absent,
    ...hotspot,
    ...separate,
    ...ratios.flatMap((r) => r.pair),
  ];
  assert(
    names.length && names.every((n) => typeof n === "string" && n.length),
    "Invalid targets at " + frame,
  );
}

function inspect({ visible = [], absent = [], hotspot = [], separate = [] }) {
  const issues = [];
  const targets = new Set([...visible, ...hotspot, ...separate, ...absent]);
  const boxes = new Map();
  for (const id of targets) {
    const matches = [];
    for (const el of document.querySelectorAll(
      '[data-qa="' + CSS.escape(id) + '"]',
    )) {
      if (
        !el.checkVisibility({ opacityProperty: true, visibilityProperty: true })
      )
        continue;
      const r = el.getBoundingClientRect();
      let left = 0,
        top = 0,
        right = innerWidth,
        bottom = innerHeight;
      for (let p = el.parentElement; p; p = p.parentElement) {
        const style = getComputedStyle(p),
          rect = p.getBoundingClientRect();
        if (style.overflowX !== "visible") {
          left = Math.max(left, rect.left);
          right = Math.min(right, rect.right);
        }
        if (style.overflowY !== "visible") {
          top = Math.max(top, rect.top);
          bottom = Math.min(bottom, rect.bottom);
        }
      }
      if (
        Math.max(left, r.left) >= Math.min(right, r.right) ||
        Math.max(top, r.top) >= Math.min(bottom, r.bottom)
      )
        continue;
      matches.push(r);
      if (
        r.left < left - 0.5 ||
        r.right > right + 0.5 ||
        r.top < top - 0.5 ||
        r.bottom > bottom + 0.5
      )
        issues.push("clipped " + id);
    }
    if (absent.includes(id)) {
      if (matches.length) issues.push("unexpected " + id);
    } else if (matches.length !== 1) {
      issues.push("expected one visible " + id + ", found " + matches.length);
    } else boxes.set(id, matches[0]);
  }
  const [pointer, button] = hotspot.map((n) => boxes.get(n));
  if (
    pointer &&
    button &&
    !(
      pointer.left >= button.left &&
      pointer.left < button.right &&
      pointer.top >= button.top &&
      pointer.top < button.bottom
    )
  )
    issues.push("missed " + hotspot.join(" -> "));
  const [a, b] = separate.map((n) => boxes.get(n));
  if (
    a &&
    b &&
    a.left < b.right &&
    a.right > b.left &&
    a.top < b.bottom &&
    a.bottom > b.top
  )
    issues.push("overlap " + separate.join(" / "));
  return issues;
}

// Only compare peer labels. Full-bleed media and intentional overlays stay outside this set.
function measureSpacing({ selector, marginX, marginY, gap }) {
  const boxes = [],
    issues = [];
  for (const el of document.querySelectorAll(selector)) {
    if (
      !el.checkVisibility({ opacityProperty: true, visibilityProperty: true })
    )
      continue;
    const r = el.getBoundingClientRect();
    if (!r.width || !r.height || !el.textContent.trim()) continue;
    const label = el.dataset.qa || el.id || el.textContent.trim().slice(0, 32);
    if (
      r.left < marginX ||
      r.right > innerWidth - marginX ||
      r.top < marginY ||
      r.bottom > innerHeight - marginY
    )
      issues.push("edge " + label);
    for (const [name, b] of boxes) {
      const dx = Math.max(r.left - b.right, b.left - r.right);
      const dy = Math.max(r.top - b.bottom, b.top - r.bottom);
      if (Math.max(dx, dy) < gap) issues.push("gap " + name + " / " + label);
    }
    boxes.push([label, r]);
  }
  return { issues, count: boxes.length };
}

// Compare only the pairs selected for this hold. Outliers need visual review.
function measureRatios(ratios) {
  return ratios.map(({ pair, metric, range, intent }) => {
    const values = pair.map((id) => {
      const els = [
        ...document.querySelectorAll('[data-qa="' + CSS.escape(id) + '"]'),
      ].filter((el) =>
        el.checkVisibility({ opacityProperty: true, visibilityProperty: true }),
      );
      if (els.length !== 1)
        throw new Error("Expected one visible ratio target: " + id);
      const el = els[0],
        box = el.getBoundingClientRect();
      const value =
        metric === "fontSize"
          ? parseFloat(getComputedStyle(el).fontSize)
          : box[metric];
      if (!box.width || !box.height || !(value > 0))
        throw new Error("Empty ratio target: " + id);
      return value;
    });
    const ratio = values[0] / values[1];
    const outside = range && (ratio < range[0] || ratio > range[1]);
    return {
      pair,
      metric,
      values,
      ratio,
      range,
      intent,
      status: outside
        ? intent
          ? "emphasis"
          : "review"
        : range
          ? "within"
          : "measured",
    };
  });
}

const browser = await chromium.launch({ channel: "chrome" });
try {
  const page = await browser.newPage({ viewport });
  const failures = [];
  page.on("pageerror", (e) => failures.push(e.message));
  await page.route(/^https?:/, (r) => {
    failures.push("external " + r.request().resourceType());
    return r.abort();
  });
  await page.goto(pathToFileURL("qa.html").href);
  await page.waitForFunction(() => typeof window.showFrame === "function");
  for (const check of checks) {
    await page.evaluate((frame) => window.showFrame(frame), check.frame);
    const pairs = check.ratios ?? [];
    const issues = await page.evaluate(inspect, {
      ...check,
      visible: [...(check.visible ?? []), ...pairs.flatMap((r) => r.pair)],
    });
    if (pairs.length) {
      for (const report of await page.evaluate(measureRatios, pairs))
        console.log("ratio", JSON.stringify({ frame: check.frame, ...report }));
    }
    failures.push(...issues.map((msg) => "frame " + check.frame + " " + msg));
    console.log("frame", check.frame, issues.length ? issues : "ok");
  }
  if (spacing) {
    const { selector, marginX, marginY, gap } = spacing;
    assert(
      typeof selector === "string" && selector.trim(),
      "Missing spacing selector",
    );
    assert(
      [marginX, marginY, gap].every((n) => Number.isFinite(n) && n >= 0),
      "Invalid spacing limits",
    );
    let labels = 0,
      violations = 0;
    for (let frame = 0; frame < durationInFrames; frame++) {
      await page.evaluate((f) => window.showFrame(f), frame);
      const { issues, count } = await page.evaluate(measureSpacing, spacing);
      labels += count;
      violations += issues.length;
      if (issues.length && failures.length < 20)
        failures.push("frame " + frame + " " + issues.join(", "));
    }
    assert(labels > 0, "No visible spacing targets");
    console.log(
      "Spacing:",
      durationInFrames,
      "frames,",
      labels,
      "label observations,",
      violations,
      "violations",
    );
  }
  assert.deepEqual(failures, []);
  if (process.argv.includes("--self-test")) {
    // Deliberately break the DOM in isolation. The same geometry checks must catch each defect.
    const pair = ["qa-self-a", "qa-self-b"];
    await page.evaluate((ids) => {
      for (const id of ids) {
        const node = document.createElement("div");
        node.style.cssText =
          "position:fixed;top:10px;left:10px;width:80px;height:80px";
        node.dataset.qa = id;
        node.textContent = id;
        document.body.append(node);
      }
    }, pair);
    const sample = { pair, metric: "width", range: [1, 1] };
    const results = await page.evaluate(measureRatios, [
      sample,
      { ...sample, range: [2, 3] },
      { ...sample, range: [2, 3], intent: "hero" },
    ]);
    assert.deepEqual(
      results.map((r) => r.status),
      ["within", "review", "emphasis"],
    );
    console.log("Ratio controls passed: boundary, review, emphasis");
    const limits = {
      selector: '[data-qa^="qa-self-"]',
      marginX: 11,
      marginY: 10,
      gap: 16,
    };
    const second = page.locator('[data-qa="qa-self-b"]');
    await second.evaluate((el) => (el.style.left = "105px"));
    assert.deepEqual((await page.evaluate(measureSpacing, limits)).issues, [
      "edge qa-self-a",
      "gap qa-self-a / qa-self-b",
    ]);
    await second.evaluate((el) => (el.style.left = "106px"));
    assert.deepEqual(
      (await page.evaluate(measureSpacing, { ...limits, marginX: 10 })).issues,
      [],
    );
    await second.evaluate((el) => (el.style.left = "10px"));
    console.log("Spacing controls passed: edge, 15px gap, exact 16px boundary");
    const defects = [
      ...(await page.evaluate(inspect, { absent: [pair[0]] })),
      ...(await page.evaluate(inspect, { separate: pair })),
    ];
    const node = page.locator('[data-qa="qa-self-a"]');
    await node.evaluate((el) => (el.style.left = "-10px"));
    defects.push(...(await page.evaluate(inspect, { hotspot: pair })));
    await node.evaluate((el) => (el.style.opacity = "0"));
    defects.push(...(await page.evaluate(inspect, { visible: [pair[0]] })));
    const regressions = defects.map((s) => s.split(" ")[0]);
    assert.deepEqual(regressions, [
      "unexpected",
      "overlap",
      "clipped",
      "missed",
      "expected",
    ]);
    console.log("negative controls detected:", regressions.join(", "));
  }
  console.log("Passed", checks.length, "frame checks");
} finally {
  await browser.close();
}
