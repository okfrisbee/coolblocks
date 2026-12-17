// Historical heat workflow exercised against a running local app.
const { chromium } = require("playwright");
const assert = require("node:assert/strict");
const fs = require("node:fs");
const os = require("node:os");
const path = require("node:path");

const url = process.env.COOLBLOCKS_APP_URL || "http://127.0.0.1:8501";
const ignoreHTTPSErrors = process.env.COOLBLOCKS_BROWSER_IGNORE_HTTPS === "1";
const output = process.argv[2] || path.join(os.tmpdir(), "coolblocks-history");
const appearance = process.env.COOLBLOCKS_BROWSER_THEME || "light";
const otherAppearance = appearance === "light" ? "dark" : "light";
const selector = 'iframe[title*="st_folium"]';
fs.mkdirSync(output, { recursive: true });
(async () => {
  const browser = await chromium.launch();
  const page = await browser.newPage({
    viewport: { width: Number(process.env.COOLBLOCKS_BROWSER_WIDTH) || 1366, height: 900 },
    colorScheme: appearance, ignoreHTTPSErrors,
    acceptDownloads: true
  });
  const jsErrors = [];
  page.on("pageerror", error => jsErrors.push(error.message));
  page.setDefaultTimeout(18000);
  const frame = page.frameLocator(selector).first();
  const map = frame.locator("#map_div");
  const content = page.locator(".st-key-panel_body");
  const byName = (role, name) => page.getByRole(role, { name, exact: true });
  const screenshot = async name => {
    await content.evaluate(el => { el.scrollTop = 0; });
    await page.screenshot({ path: path.join(output, name + ".jpg"), quality: 87 });
  };
  const pick = async (label, name) => {
    const search = byName("combobox", label);
    await search.click();
    if (await search.isEditable()) await search.fill(name);
    await page.getByText(name, { exact: true }).last().click();
  };
  const mapState = () => map.evaluate(() => [
    window.map.getZoom(), window.map.getCenter().lat, window.map.getCenter().lng, window.historyMap
  ]);
  const mapAppearance = () => frame.locator("html").evaluate(el => el.style.colorScheme);
  const setAppearance = async mode => {
    const menu = page.getByTestId("stMainMenu").getByRole("button");
    await menu.focus();
    await menu.press("Enter");
    const option = byName("menuitemradio", mode[0].toUpperCase() + mode.slice(1));
    await option.focus();
    await option.press("Enter");
    await page.keyboard.press("Escape");
    await page.waitForFunction(({selector, mode}) => {
      const frame = document.querySelector(selector);
      return frame?.contentDocument?.documentElement.style.colorScheme === mode &&
        getComputedStyle(document.querySelector('[data-testid="stApp"]')).colorScheme === mode;
    }, {selector, mode});
  };
  // Both tile services can be unavailable while the bundled roads and water remain available.
  await page.route(/tile.openstreetmap.org|basemaps.cartocdn.com/, route => route.abort());

  await page.goto(url);
  await byName("heading", "Historically hotter tracts").waitFor();
  assert.equal(await byName("button", "2023 pilot dates").count(), 0);
  assert.equal(await byName("combobox", "Observation date").count(), 0);
  await page.getByText("June–September 2022–2026 · 51 sampled dates", { exact: true }).waitFor();
  await frame.locator(".leaflet-cb-tracts-pane path").first().waitFor();
  await frame.locator(".cb-city").waitFor();
  await frame.locator(".cb-water").waitFor();
  await frame.locator(".cb-road").waitFor();
  assert.equal(await mapAppearance(), appearance);
  assert.equal(await frame.locator("img.leaflet-tile").count(), 0);
  for (const pane of [".leaflet-cb-water-pane", ".leaflet-cb-roads-pane"]) {
    assert.match(await frame.locator(pane).evaluate(el => getComputedStyle(el).filter), /^blur/);
  }
  assert.equal(await frame.locator(".leaflet-cb-tracts-pane").evaluate(
    el => getComputedStyle(el).filter
  ), "none");
  assert.equal(await frame.locator(".cb-place-title").evaluate(el => getComputedStyle(el).filter), "none");
  assert.equal(await frame.locator(".leaflet-cb-mask-pane").evaluate(
    pane => getComputedStyle(pane).pointerEvents
  ), "none");
  assert.ok(await frame.locator(".cb-mask").evaluate(el => {
    const path = el.getAttribute("d");
    // An outer extent and the municipal outline leave two smaller paths inside the city.
    return path.split("M").length >= 5 && getComputedStyle(el).fillRule === "evenodd";
  }));
  assert.equal(await page.locator(".st-key-workspace_header").getByText("Data & methods").count(), 0);
  await page.locator(".st-key-methods_footer").getByRole("button", { name: "Data & methods" }).waitFor();
  const contrast = element => {
    const luminance = value => {
      const [red, green, blue] = value.match(/\d+/g).map(n => Number(n) / 255)
        .map(n => n <= .04045 ? n / 12.92 : ((n + .055) / 1.055) ** 2.4);
      return .2126 * red + .7152 * green + .0722 * blue;
    };
    const css = getComputedStyle(element);
    const colors = [luminance(css.color), luminance(css.backgroundColor)];
    return (Math.max(...colors) + .05) / (Math.min(...colors) + .05);
  };
  assert.ok(await page.locator(".cb-legend").evaluate(contrast) >= 4.5);
  assert.ok(await frame.locator(".leaflet-control-attribution").evaluate(contrast) >= 4.5);
  const cityZoom = await map.evaluate(() => window.map.getMinZoom());
  assert.equal((await mapState())[0], cityZoom);
  assert.equal(await frame.getByRole("button", { name: "Zoom out" }).getAttribute("aria-disabled"), "true");
  await map.hover();
  await page.mouse.wheel(0, 600);
  await page.waitForTimeout(300);
  assert.equal((await mapState())[0], cityZoom);
  await page.mouse.move(10, 10);
  await screenshot("history-workspace");
  await map.evaluate(() => { window.historyMap = "retained"; window.map.zoomIn(.25); });
  await page.waitForTimeout(500);
  const view = await mapState();

  await byName("button", "Census tract 5702.04 · +2.6 °C").click();
  await byName("heading", "Census tract 5702.04").waitFor();
  await page.getByText("Measured on 48 of 51 city dates.", { exact: false }).waitFor();
  await page.getByText("Mapped tree canopy", { exact: false }).waitFor();
  await screenshot("history-tract");
  await page.getByText("Seasonal summaries and individual readings", { exact: true }).click();
  await page.getByText("A summer qualifies", { exact: false }).waitFor();
  const chart = content.locator("canvas, svg.marks").first();
  await chart.scrollIntoViewIfNeeded();
  await page.screenshot({ path: path.join(output, "history-series.jpg"), quality: 87 });
  await page.getByText("Seasonal summaries and individual readings", { exact: true }).click();
  await byName("button", "Compare this tract").click();
  await byName("heading", "Compare tracts").waitFor();
  await pick("Tract B", "Census tract 5440.02");
  await page.getByText("shared observation dates", { exact: false }).waitFor();
  await frame.locator(".cb-marker").filter({ hasText: "B" }).waitFor();
  assert.deepEqual(await mapState(), view);
  await screenshot("history-compare");
  const fill = () => frame.locator(".cb-tract").first().evaluate(el => getComputedStyle(el).fill);
  const legend = () => page.locator(".cb-legend i").first().evaluate(el => getComputedStyle(el).backgroundColor);
  const before = [await fill(), await legend()];
  await setAppearance(otherAppearance);
  assert.notDeepEqual([await fill(), await legend()], before);
  assert.deepEqual(await mapState(), view);
  await frame.locator(".cb-marker-b").waitFor();
  await page.getByText("1.3 °C warmer", { exact: false }).waitFor();
  await setAppearance(appearance);
  assert.deepEqual([await fill(), await legend()], before);
  await pick("Layer", "Recurring hotspots");
  await page.getByText("Share of dates in hottest fifth", { exact: true }).waitFor();
  await page.getByText("Hotspots", { exact: true }).click();
  await byName("heading", "Recurring hotspots").waitFor();
  for (const [layer, legend] of [
    ["Tree canopy coverage", "Mapped canopy · 2023"],
    ["Impervious surface coverage", "Mapped impervious cover · 2023"],
    ["Community vulnerability (SVI)", "National SVI rank · 2022"],
  ]) {
    await pick("Layer", layer);
    await page.getByText(legend, { exact: true }).waitFor();
  }
  assert.deepEqual(await mapState(), view);
  await page.getByText("Shortlist", { exact: true }).click();
  await byName("heading", "Screen neighborhoods").waitFor();
  await page.getByText("Screening settings", { exact: true }).click();
  await page.locator('input[type="range"][aria-label="Maximum tracts to investigate"]').press("Home");
  await page.locator('input[type="range"][aria-label="Maximum tracts to investigate"]').press("ArrowRight");
  await page.locator('input[type="range"][aria-label="Maximum tracts to investigate"]').press("ArrowRight");
  await page.getByText("3 shortlisted", { exact: false }).waitFor();
  await page.getByText("Screening settings", { exact: true }).click();
  await page.getByRole("button", { name: /^1 · Census tract/ }).first().click();
  await page.getByText("Rank 1 ·", { exact: false }).waitFor();
  await page.getByText("Why this rank", { exact: true }).waitFor();
  await screenshot("history-shortlist");
  const pending = page.waitForEvent("download");
  await byName("button", "Download shortlist (CSV)").click();
  const download = await pending;
  assert.equal(download.suggestedFilename(), "coolblocks_historical_shortlist.csv");
  const csv = fs.readFileSync(await download.path(), "utf8").trim().split("\n");
  assert.equal(csv.length, 4);
  assert.ok(csv[0].includes("mean_relative_lst_c_points"));
  assert.ok(csv[0].includes("city_observation_dates"));
  assert.ok(csv[1].includes("June–September 2022–2026"));
  assert.ok(csv[1].startsWith("06037570203,"));
  await page.getByText("Screening settings", { exact: true }).click();
  await page.locator('input[type="range"][aria-label="Heat weight (%)"]').press("End");
  await page.locator('input[type="range"][aria-label="Relative heat share of heat weight (%)"]').press("Home");
  await page.getByText("100.0", { exact: true }).waitFor();
  await setAppearance(otherAppearance);
  assert.equal(await page.locator('input[type="range"][aria-label="Heat weight (%)"]').inputValue(), "100");
  assert.equal(await page.locator('input[type="range"][aria-label="Relative heat share of heat weight (%)"]').inputValue(), "0");
  await setAppearance(appearance);
  await page.getByText("Screening settings", { exact: true }).click();
  const reweighted = page.waitForEvent("download");
  await byName("button", "Download shortlist (CSV)").click();
  const [header, first] = fs.readFileSync(await (await reweighted).path(), "utf8").split("\n");
  const recurrence = header.split(",").indexOf("hot_fraction_weight_pct");
  assert.ok(recurrence >= 0);
  assert.equal(Number(first.split(",")[recurrence]), 100);
  await page.getByText("Tract", { exact: true }).click();
  await pick("Find tract", "Census tract 5775.04 · 06037577504");
  await byName("heading", "Census tract 5775.04").waitFor();
  await page.getByText("Measured on 21 of 51 city dates.", { exact: false }).waitFor();
  await page.getByText("Compare this tract", { exact: true }).click();
  await page.getByText("shared observation dates", { exact: false }).waitFor();
  await frame.getByRole("button", { name: "Fit to city", exact: true }).click();
  await page.waitForTimeout(500);
  const methodsView = await mapState();
  await byName("button", "Data & methods").click();
  await byName("heading", "Data & methods").waitFor();
  await screenshot("history-methods");
  await page.getByText("Historical model evaluation", { exact: true }).click();
  await page.getByText("2.21 °C average absolute error", { exact: false }).waitFor();
  await page.getByText("137 of 173 hot slots", { exact: false }).waitFor();
  await byName("button", "Open 2023 pilot data and model diagnostics").click();
  await page.getByText("Model diagnostics and evaluation", { exact: true }).waitFor();
  await byName("combobox", "Observation date").waitFor();
  await byName("button", "Historical heat").click();
  await byName("heading", "Compare tracts").waitFor();
  assert.deepEqual(await mapState(), methodsView);
  await map.evaluate(() => window.map.zoomIn(1));
  await page.waitForTimeout(450);
  const preDrag = await mapState();
  const rectangle = await map.boundingBox();
  const start = [rectangle.x + rectangle.width * .6, rectangle.y + rectangle.height * .65];
  await page.mouse.move(...start);
  await page.mouse.down();
  await page.mouse.move(start[0], start[1] + 42, { steps: 6 });
  await page.mouse.up();
  await page.waitForFunction(({ selector, latitude }) =>
    Math.abs(document.querySelector(selector)?.contentWindow?.map?.getCenter().lat - latitude) > .001,
  { selector, latitude: preDrag[1] });
  assert.equal((await mapState())[3], "retained");
  await page.setViewportSize({ width: 1366, height: 700 });
  await page.waitForFunction(({ selector, cityZoom }) =>
    document.querySelector(selector)?.contentWindow?.map?.getMinZoom() < cityZoom,
  { selector, cityZoom });
  const compactCityZoom = await map.evaluate(() => window.map.getMinZoom());
  await frame.getByRole("button", { name: "Fit to city", exact: true }).click();
  assert.equal((await mapState())[0], compactCityZoom);
  assert.equal(await frame.getByRole("button", { name: "Zoom out" }).getAttribute("aria-disabled"), "true");
  assert.deepEqual(jsErrors, []);
  await page.close();

  for (const width of (process.env.COOLBLOCKS_BROWSER_DESKTOP_ONLY === "1" ? [] : [390, 320])) {
    const phone = await browser.newPage({ viewport: { width, height: 850 }, ignoreHTTPSErrors });
    await phone.goto(url);
    await phone.getByRole("heading", { name: "Historically hotter tracts", exact: true }).waitFor();
    await phone.frameLocator(selector).first().locator(".leaflet-cb-tracts-pane path").first().waitFor();
    assert.equal(await phone.evaluate(() => document.documentElement.scrollWidth), width);
    await phone.screenshot({ path: path.join(output, `history-mobile-${width}.jpg`), quality: 87 });
    await phone.getByRole("link", { name: "Go to tract panel", exact: true }).click();
    const firstTract = phone.getByRole("button", { name: "Census tract 5702.04 · +2.6 °C", exact: true });
    await firstTract.scrollIntoViewIfNeeded();
    // Wait for the anchored scroll to settle before interacting with the stacked side panel.
    await phone.waitForTimeout(450);
    await firstTract.click();
    try {
      await phone.getByRole("heading", { name: "Census tract 5702.04", exact: true }).waitFor();
    } catch (error) {
      await phone.screenshot({ path: path.join(output, `history-mobile-${width}-failure.jpg`), quality: 87 });
      throw error;
    }
    await phone.getByRole("link", { name: "Back to map controls", exact: true }).click();
    assert.equal(await phone.evaluate(() => document.documentElement.scrollWidth), width);
    await phone.close();
  }
  console.log("Historical browser workflow passed: default map, profiles, series, paired dates, layers, three-row CSV, pilot diagnostics, local basemap and selected viewport sizes.");
  await browser.close();
})().catch(error => { console.error(error); process.exit(1); });
