// Optional browser smoke test. See docs/ux-review/IMPLEMENTATION.md for setup.
const { chromium } = require("playwright");
const assert = require("node:assert/strict");
const fs = require("node:fs");
const os = require("node:os");
const path = require("node:path");

const appUrl = process.env.COOLBLOCKS_APP_URL || "http://127.0.0.1:8501";
const output = process.argv[2] || path.join(os.tmpdir(), "coolblocks-workspace");
const allowLocalProxy = process.env.COOLBLOCKS_BROWSER_IGNORE_HTTPS === "1";
fs.mkdirSync(output, {recursive:true});
(async () => {
  const browser = await chromium.launch();
  const page = await browser.newPage({viewport:{width:1366,height:900},ignoreHTTPSErrors:allowLocalProxy,acceptDownloads:true});
  const errors = [];
  page.on("pageerror", e => {errors.push(e.message); console.log("PAGE ERROR",e.message);});
  page.setDefaultTimeout(11000);
  const iframe = 'iframe[title*="st_folium"]';
  const frame = page.frameLocator(iframe).first();
  const map = frame.locator("#map_div");
  const heading = name => page.getByRole("heading",{name,exact:true});
  const waitForMap = () => frame.locator(".leaflet-overlay-pane path").first().waitFor();
  const mapState = () => map.evaluate(() => {
    const m=window.map;
    return [m.getZoom(),m.getCenter().lat.toFixed(5),m.getCenter().lng.toFixed(5),window.__mapSentinel];
  });
  const pauseForMap = async state => {
    await waitForMap();
    await map.evaluate(() => new Promise(done => requestAnimationFrame(() => requestAnimationFrame(done))));
    assert.deepEqual(await mapState(),state);
  };
  async function choose(label,filter, option=filter) {
    const combo = page.getByRole("combobox",{name:label,exact:true});
    await combo.click();
    if (await combo.isEditable() && await combo.evaluate(el=>el.tagName==="INPUT")) await combo.fill(filter);
    await page.getByText(option,{exact:true}).last().click();
  }
  async function clickTract(name) {
    await map.scrollIntoViewIfNeeded();
    const position = await map.evaluate((el,name) => {
      const rect = el.getBoundingClientRect();
      let hit;
      window.map.eachLayer(layer => {
        if(layer.feature?.properties?.name!==name || !layer._path) return;
        const ext = layer._path.getBoundingClientRect();
        for(let y=ext.top+1;y<ext.bottom;y+=2) for(let x=ext.left+1;x<ext.right;x+=2) {
          if(document.elementFromPoint(x,y)===layer._path) hit={x:x-rect.left,y:y-rect.top};
        }
      });
      if(!hit) throw Error("No visible path for "+name);
      return hit;
    },name);
    await map.click({position});

  }
  async function openPilot(target) {
    await target.getByRole("button",{name:"Data & methods",exact:true}).click();
    await target.getByRole("button",{name:"Open 2023 pilot data and model diagnostics",exact:true}).click();
    await target.getByRole("heading",{name:"Data & methods",exact:true}).waitFor();
    await target.getByRole("button",{name:"Back to workspace",exact:true}).click();
  }
  await page.goto(appUrl);
  await openPilot(page);
  await heading("Hottest measured tracts").waitFor();
  await waitForMap();
  await frame.locator("img.leaflet-tile-loaded").first().waitFor();
  await page.waitForFunction(() => {
    const frame = document.querySelector('iframe[title*="st_folium"]');
    const tiles = frame?.contentDocument?.querySelectorAll(".leaflet-tile-loaded") || [];
    return tiles.length >= 4 && Array.from(tiles).slice(0,4).every(
      tile => Number(frame.contentWindow.getComputedStyle(tile).opacity) === 1
    );
  });
  await page.screenshot({path:path.join(output,"workspace.jpg"),quality:86});
  const compact = await browser.newPage({viewport:{width:1366,height:768},ignoreHTTPSErrors:allowLocalProxy});
  await compact.goto(appUrl);
  await openPilot(compact);
  await compact.getByRole("heading",{name:"Hottest measured tracts"}).waitFor();
  await compact.frameLocator(iframe).first().locator(".leaflet-overlay-pane path").first().waitFor();
  assert.ok((await compact.locator(iframe).first().boundingBox()).y < 768);
  await compact.close();
  await map.evaluate(() => {window.__mapSentinel = "original-map";});
  await clickTract("Census tract 5702.03");
  await heading("Census tract 5702.03").waitFor();
  await page.getByText("48.2 °C",{exact:true}).waitFor();
  await page.getByText("+2.9 °C",{exact:true}).waitFor();
  await page.getByText("3 of 3",{exact:false}).waitFor();
  await page.getByText("Mapped tree canopy",{exact:false}).waitFor();
  await page.getByText("Observation history",{exact:true}).click();
  await page.getByText("Additional 2022 and 2024 overpasses",{exact:true}).waitFor();
  await page.getByText("Observation history",{exact:true}).click();
  await map.evaluate(() => window.map.zoomIn(.25));
  await page.waitForTimeout(550);
  let zoomed = await mapState();
  assert.equal(zoomed[3],"original-map");
  await page.mouse.move(1180,550);
  await page.screenshot({path:path.join(output,"tract.jpg"),quality:86});
  await page.getByRole("button",{name:"Compare this tract",exact:true}).click();
  await heading("Compare tracts").waitFor();
  await choose("Tract B","5440.02","Census tract 5440.02");
  await page.getByText("1.7 °C warmer",{exact:false}).waitFor();
  await pauseForMap(zoomed);
  await frame.locator(".cb-marker").filter({hasText:"B"}).waitFor();
  await frame.getByRole("button",{name:"Fit to city",exact:true}).click();
  await page.waitForTimeout(550);
  zoomed = await mapState();
  await page.screenshot({path:path.join(output,"compare.jpg"),quality:86});
  await page.getByText("Find observed peers",{exact:true}).click();
  await page.getByText("Less mapped impervious cover",{exact:true}).click();
  const peer = page.getByRole("button",{name:/Census tract 5703.05 · 46.4 °C/});
  await peer.waitFor();
  await peer.click();
  await page.getByText("1.8 °C warmer",{exact:false}).waitFor();
  await page.getByText("Both temperatures were measured on the selected date",{exact:false}).waitFor();
  await pauseForMap(zoomed);
  await frame.locator(".cb-marker").filter({hasText:"B"}).waitFor();
  await page.locator(".st-key-context_panel").evaluate(panel => { panel.scrollTop = 0; });
  await page.screenshot({path:path.join(output,"observed-peers.jpg"),quality:86});
  await choose("Layer","Recurring hotspots");
  await page.getByText("Dates in hottest fifth",{exact:true}).waitFor();
  await pauseForMap(zoomed);
  await page.getByText("Hotspots",{exact:true}).click();
  await heading("Recurring hotspots").waitFor();
  await page.screenshot({path:path.join(output,"recurrence.jpg"),quality:86});
  await page.getByRole("button",{name:"Census tract 5702.03 · 3 / 3",exact:true}).focus();
  await page.keyboard.press("Enter");
  await heading("Census tract 5702.03").waitFor();
  await page.waitForFunction(()=>document.activeElement?.id==="map-context");
  await choose("Observation date","Jul 12, 2023");
  await choose("Find tract","5775.04","Census tract 5775.04 · 06037577504");
  await page.getByText("No qualifying observation on this date.",{exact:false}).waitFor();
  await page.waitForFunction(() => [...document.querySelectorAll(".st-key-context_panel p")]
    .filter(item => item.textContent === "Observation history").length === 1);
  await page.getByText("Observation history",{exact:true}).click();
  await page.getByText("Environmental relationships",{exact:true}).click();
  await choose("Environmental indicator","Water-related signal (NDWI)");
  await page.getByText("on NDWI and the coolest",{exact:false}).waitFor();
  await page.getByRole("button",{name:"Data & methods",exact:true}).click();
  await heading("Data & methods").waitFor();
  await page.getByText("Model diagnostics and evaluation",{exact:true}).click();
  await page.getByRole("button",{name:"Show prediction error layer",exact:true}).click();
  await page.getByText("Prediction minus observation (°C)",{exact:true}).waitFor();
  const download = page.waitForEvent("download");
  await page.getByRole("button",{name:"Download this date's data (CSV)",exact:true}).click();
  const exported = await download;
  assert.equal(exported.suggestedFilename(),"coolblocks_2023-07-12.csv");
  const csv = fs.readFileSync(await exported.path(),"utf8").trim().split("\n");
  assert.equal(csv.length, 111);
  assert.ok(csv[0].includes("spatially_held_out_predicted_lst_celsius"));
  await page.getByText("Nine-date research evaluation",{exact:true}).click();
  await page.getByText("averaged 2.23 °C",{exact:false}).waitFor();
  await page.getByRole("button",{name:"Back to workspace",exact:true}).click();
  await heading("Census tract 5775.04").waitFor();
  await frame.getByRole("button",{name:"Fit to city",exact:true}).click();
  await page.waitForTimeout(600);
  const screeningView = await mapState();
  assert.equal(screeningView[3],"original-map");
  await page.getByText("Shortlist",{exact:true}).click();
  await heading("Screen neighborhoods").waitFor();
  await page.getByText("110 ranked · 4 unranked",{exact:false}).waitFor();
  await page.getByText("Unranked. Missing Observed heat",{exact:false}).waitFor();
  await page.getByText("Screening settings",{exact:true}).click();
  await page.locator('input[type="range"][aria-label="Heat weight (%)"]').press("End");
  await page.locator('input[type="range"][aria-label="Current heat share of heat weight (%)"]').press("Home");
  await page.getByText("114 ranked · 0 unranked",{exact:false}).waitFor();
  await page.getByText("Screening settings",{exact:true}).click();
  const firstShortlistRow = page.getByRole("button",{name:/^1 · Census tract/}).first();
  const firstName = (await firstShortlistRow.innerText()).split(" · ")[1];
  await firstShortlistRow.click();
  await page.getByText(firstName,{exact:true}).waitFor();
  await page.getByText("Rank 1 ·",{exact:false}).waitFor();
  await page.getByText("Why this rank",{exact:true}).waitFor();
  await pauseForMap(screeningView);
  await page.screenshot({path:path.join(output,"shortlist.jpg"),quality:86});
  const screeningDownload = page.waitForEvent("download");
  await page.getByRole("button",{name:"Download shortlist (CSV)"}).click();
  const screeningCsv = fs.readFileSync(await (await screeningDownload).path(),"utf8").trim().split("\n");
  assert.equal(screeningCsv.length,11);
  assert.ok(screeningCsv[0].includes("recurrence_fraction_points"));
  assert.deepEqual(errors,[]);
  for(const width of [390,320]){
    const mobile=await browser.newPage({viewport:{width,height:844},ignoreHTTPSErrors:allowLocalProxy});
    await mobile.route("**/tile.openstreetmap.org/**", route=> width === 320 ? route.abort() : route.continue());
    await mobile.goto(appUrl);
    await openPilot(mobile);
    await mobile.getByRole("heading",{name:"Hottest measured tracts"}).waitFor();
    await mobile.frameLocator(iframe).first().locator(".leaflet-overlay-pane path").first().waitFor();
    if(width===390) {
      await mobile.frameLocator(iframe).first().locator("img.leaflet-tile-loaded").first().waitFor();
    }
    await mobile.locator(iframe).first().scrollIntoViewIfNeeded();
    assert.equal(await mobile.evaluate(()=>document.documentElement.scrollWidth),width);
    await mobile.screenshot({path:path.join(output,"mobile-"+width+".jpg"),quality:86});
    if(width===390) {
      await mobile.getByRole("link",{name:"Go to tract panel",exact:true}).click();
      await mobile.getByRole("button",{name:/Census tract 5702.03 · 48.2 °C/}).click();
      await mobile.getByRole("heading",{name:"Census tract 5702.03",exact:true}).waitFor();
      await mobile.getByRole("link",{name:"Back to map controls",exact:true}).click();
      await mobile.getByText("CoolBlocks",{exact:true}).waitFor();
      assert.equal(await mobile.evaluate(()=>document.documentElement.scrollWidth),width);
    }
    await mobile.close();
  }
  console.log("Browser passed: mapped selection, zoom and iframe continuity, compare, measured peers, recurrence, focus, missing date, evidence, diagnostics, CSV, 390/320 layout and tile fallback.");
  await browser.close();
})().catch(e=>{console.error(e);process.exit(1)});
