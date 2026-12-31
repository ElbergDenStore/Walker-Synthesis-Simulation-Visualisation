// Visits the website in a real browser, as two people would, and takes pictures of the pages.
//
//     node tests/web/visit.js http://127.0.0.1:8000 FOLDER
//
// It prints one JSON object with what it saw. tests/web/test_in_browser.py starts it and checks that; the
// pictures are also those of docs/server.md, which says how to make them again.

const { chromium } = require("playwright");
const { existsSync } = require("fs");

const [address, folder] = process.argv.slice(2);
const DESKTOP = { width: 1000, height: 900 };
const PHONE = { width: 390, height: 844 };
const OWN_TEXT = `task = "synthesize"
kind = "delta"
verification = "exact"
orbit_heights_km = [1000]
latitude_range_deg = [10, 20]
min_elevation_deg = 10
num_planes_range = [2, 3]
sats_per_plane_range = [2, 3]
inclination_deg = { first = 30, last = 40, count = 3 }
target_num_candidates = 1
`;
const INSTALLED = "/opt/pw-browsers/chromium";

async function main() {
  const browser = await chromium.launch(existsSync(INSTALLED) ? { executablePath: INSTALLED } : {});
  const seen = { errors: [], otherHosts: [] };
  const open = async (viewport, colorScheme = "light") => {
    const context = await browser.newContext({ viewport, colorScheme, deviceScaleFactor: 2 });
    const page = await context.newPage();
    page.on("pageerror", (error) => seen.errors.push(String(error)));
    page.on("console", (message) => message.type() === "error" && seen.errors.push(message.text()));
    page.on("request", (request) => {
      if (!request.url().startsWith(address)) seen.otherHosts.push(request.url());
    });
    return page;
  };
  const picture = (page, name) => page.screenshot({ path: `${folder}/${name}.png`, fullPage: true });
  const isWiderThanScreen = (page) =>
    page.evaluate(() => document.documentElement.scrollWidth > document.documentElement.clientWidth);

  // What one does to add a place: type a few letters of its name, and take it from the matches below.
  const addPlace = async (page, typed, name) => {
    await page.click("#place-search");
    await page.keyboard.type(typed);
    await page.click(`#place-matches [role=option]:text-is("${name}")`);
  };
  const chosenPlaces = (page) => page.locator("#chosen-places button").allTextContents();
  const waitForStrip = (page, strip) =>
    page.waitForFunction((text) => document.querySelector("[name=text]").value.includes(text), `latitude_range_deg = [${strip}]`);

  // The first person chooses a place in place of the example, and the map and the text follow.
  const first = await open(DESKTOP);
  await first.goto(address);
  await picture(first, "start");
  await addPlace(first, "den", "Denmark");
  await first.waitForFunction(() => document.querySelector("[name=text]").value.includes("54.6"));
  seen.stripTop = await first.getAttribute("#map .strip:not(.mirrored)", "y");

  // They edit the text, and the questions follow.
  await first.click("#advanced > summary");
  const text = await first.inputValue("[name=text]");
  await first.fill("[name=text]", text.replace("min_elevation_deg = 20.0", "min_elevation_deg = 10.0"));
  await first.locator("[name=text]").blur();
  await first.waitForFunction(() => document.querySelector("[name=view][value=open]").checked);
  seen.placeAfterEdit = await first.evaluate(() => [...document.getElementById("places").selectedOptions].map((option) => option.value));

  // An example under "Advanced" stays as it came, and so does a text of one's own that is changed and run again. An
  // emptied field leaves the strip on the map where it was.
  const reader = await open(DESKTOP);
  const textOnceLoaded = async () => {
    await reader.waitForLoadState("networkidle");
    return reader.inputValue("[name=text]");
  };
  await reader.goto(`${address}/?preset=iris2`);
  seen.example = await textOnceLoaded();
  await reader.fill("[name=text]", OWN_TEXT);
  await reader.click("button[value=text]");
  await reader.waitForURL("**/jobs/*");
  await reader.goto(`${address}/?job=${reader.url().split("/").pop()}`);
  seen.ownText = await textOnceLoaded();
  await reader.goto(address);
  await reader.click("summary:has-text('Set the strip')");
  await reader.fill("[name=south_deg]", "");
  await reader.locator("[name=south_deg]").blur();
  seen.southHandle = await reader.locator("#map [data-edge=south_deg] text").textContent();
  await reader.waitForSelector("#form-problem:visible");

  // Back with the browser's button: the answers are as they were left, and the map and the text fit them.
  await reader.goto(address);
  await addPlace(reader, "scot", "Scotland");
  await reader.waitForFunction(() => document.querySelector("[name=text]").value.includes("54.6"));
  await reader.goto(`${address}/scripts`);
  await reader.goBack();
  await reader.waitForFunction(() => document.querySelector("[name=text]").value.includes("54.6"));
  seen.handlesAfterBack = await reader.locator("#map .handle text").allTextContents();

  // Somebody uses the keyboard only: three places, one of them in the south, then one is taken away.
  const typist = await open(DESKTOP);
  await typist.goto(address);
  await typist.focus("#place-search");
  for (const name of ["Denmark", "norw", "new zea"]) {
    await typist.keyboard.type(name);
    await typist.keyboard.press("Enter");
  }
  await waitForStrip(typist, "34.4, 71.2");
  seen.threePlaces = await chosenPlaces(typist);
  seen.marks = await typist.locator("#map .marks circle").count();
  seen.stripsAskedFor = await typist.locator("#map .strip.asked").count();
  seen.about = await typist.innerText("#about-strip");
  await typist.keyboard.press("Shift+Tab");
  await typist.keyboard.press("Enter");
  await waitForStrip(typist, "34.4, 57.8");
  await picture(typist, "start-places");

  // They search, and come back: with the browser's button, and with the link on the page of the search.
  await typist.click(".more > summary");
  await typist.fill("[name=most_rings]", "2");
  await typist.click("button[value=answers]");
  await typist.waitForURL("**/jobs/*");
  const jobOfPlaces = typist.url().split("/").pop();
  seen.titleOfPlaces = await typist.innerText(".over");
  await typist.goBack();
  await waitForStrip(typist, "34.4, 57.8");
  seen.placesAfterBack = await chosenPlaces(typist);
  await typist.goto(`${address}/?job=${jobOfPlaces}`);
  seen.placesOfJob = await chosenPlaces(typist);

  // A strip of one's own takes the places away, and one click brings them back.
  await typist.click("summary:has-text('Set the strip')");
  await typist.fill("[name=north_deg]", "60");
  await typist.locator("[name=north_deg]").blur();
  await waitForStrip(typist, "34.4, 60.0");
  seen.placesWithOwnStrip = await chosenPlaces(typist);
  await typist.click("#own-strip button");
  await waitForStrip(typist, "34.4, 57.8");
  seen.placesBroughtBack = await chosenPlaces(typist);

  // Fewer combinations, so that this takes seconds.
  await first.click(".more > summary");
  await first.fill("[name=most_rings]", "4");
  await first.fill("[name=most_per_ring]", "12");
  await first.fill("[name=num_tilts]", "19");
  await first.click("button[value=answers]");
  await first.waitForURL("**/jobs/*");

  // A second person arrives on a phone while the first search runs, and waits.
  const second = await open(PHONE, "dark");
  await second.goto(address);
  await addPlace(second, "den", "Denmark");
  await addPlace(second, "norw", "Norway");
  await addPlace(second, "ice", "Iceland");
  await waitForStrip(second, "54.6, 71.2");
  await second.locator("#place-search").blur();
  seen.phoneIsTooWide = await isWiderThanScreen(second);
  await picture(second, "start-phone");
  await second.click(".more > summary");
  await second.fill("[name=most_rings]", "5");
  await second.fill("[name=num_tilts]", "19");
  await second.click("button[value=answers]");
  await second.waitForURL("**/jobs/*");
  await picture(second, "waiting-phone");
  await second.goto(`${address}/queue`);
  seen.queue = await second.innerText("main");
  await picture(second, "queue-phone");

  // The page of the first person turns into the result by itself, and then the pictures come.
  await first.waitForSelector(".engineers", { timeout: 120000 });
  const resultAddress = first.url();
  seen.result = await first.innerText("h1");
  seen.words = await first.innerText(".lead");
  await first.waitForFunction(() => !document.querySelector("[data-live]"), null, { timeout: 120000 });
  await first.waitForFunction(() => [...document.images].every((image) => image.naturalWidth > 0));
  seen.numPictures = await first.locator("figure img:visible").count();
  await picture(first, "result");
  await first.click(".engineers > summary");
  await picture(first, "result-engineers");
  await first.setViewportSize(PHONE);
  seen.phoneIsTooWide ||= await isWiderThanScreen(first);
  await first.setViewportSize(DESKTOP);

  // They ask why fewer satellites are not enough.
  await first.getByText("comes closest").last().click();
  await first.waitForURL((url) => String(url) !== resultAddress);
  await first.waitForSelector("figure img", { timeout: 120000 });
  seen.miss = await first.innerText("h1");
  await first.waitForFunction(() => [...document.images].every((image) => image.naturalWidth > 0));
  await picture(first, "nearest-miss");

  console.log(JSON.stringify(seen));
  await browser.close();
}

main().catch((error) => {
  console.error(error);
  process.exit(1);
});
