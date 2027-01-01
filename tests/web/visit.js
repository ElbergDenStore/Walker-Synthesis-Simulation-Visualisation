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

/** Whether the pictures of a result are there. Those of the closed "Orbital mechanics 101" wait until it is opened. */
function areResultsLoaded() {
  return [...document.images].every((image) => image.closest(".mechanics") || image.naturalWidth > 0);
}

async function main() {
  const browser = await chromium.launch(existsSync(INSTALLED) ? { executablePath: INSTALLED } : {});
  const seen = { errors: [], otherHosts: [] };
  const open = async (viewport, colorScheme = "light") => {
    const context = await browser.newContext({ viewport, colorScheme, deviceScaleFactor: 2 });
    const page = await context.newPage();
    page.on("pageerror", (error) => seen.errors.push(String(error)));
    // A refused form is answered with the status 422, which the browser reports.
    page.on("console", (message) => message.type() === "error" && !message.text().includes("status of 422")
      && seen.errors.push(message.text()));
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
  const waitForBand = (page, band) =>
    page.waitForFunction((text) => document.querySelector("[name=text]").value.includes(text), `latitude_range_deg = [${band}]`);

  // The first person chooses a place in place of the example, and the map and the text follow.
  const first = await open(DESKTOP);
  await first.goto(address);
  await picture(first, "start");
  await addPlace(first, "den", "Denmark");
  await first.waitForFunction(() => document.querySelector("[name=text]").value.includes("54.6"));
  seen.bandTop = await first.getAttribute("#map .band:not(.mirrored)", "y");

  // They edit the text, and the questions follow.
  await first.click("#advanced > summary");
  const text = await first.inputValue("[name=text]");
  await first.fill("[name=text]", text.replace("min_elevation_deg = 20.0", "min_elevation_deg = 10.0"));
  await first.locator("[name=text]").blur();
  await first.waitForFunction(() => document.querySelector("[name=view][value=open]").checked);
  seen.placeAfterEdit = await first.evaluate(() => [...document.getElementById("places").selectedOptions].map((option) => option.value));

  // An example under "Advanced" stays as it came, and so does a text of one's own that is changed and run again. An
  // emptied field leaves the band on the map where it was.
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
  await reader.click("summary:has-text('Set the latitude band')");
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
  await waitForBand(typist, "34.4, 71.2");
  seen.threePlaces = await chosenPlaces(typist);
  seen.marks = await typist.locator("#map .marks circle").count();
  seen.bandsAskedFor = await typist.locator("#map .band.asked").count();
  seen.about = await typist.innerText("#about-band");
  await typist.focus("#chosen-places li:last-child button");
  await typist.keyboard.press("Enter");
  await waitForBand(typist, "34.4, 57.8");
  await picture(typist, "start-places");

  // They search, and come back: with the browser's button, and with the link on the page of the search.
  await typist.check("[name=planes][value=three]");
  await typist.click("button[value=answers]");
  await typist.waitForURL("**/jobs/*");
  const jobOfPlaces = typist.url().split("/").pop();
  seen.titleOfPlaces = await typist.innerText(".over");
  await typist.goBack();
  await waitForBand(typist, "34.4, 57.8");
  seen.placesAfterBack = await chosenPlaces(typist);
  await typist.goto(`${address}/?job=${jobOfPlaces}`);
  seen.placesOfJob = await chosenPlaces(typist);

  // A band of one's own takes the places away, and one click brings them back.
  await typist.click("summary:has-text('Set the latitude band')");
  await typist.fill("[name=north_deg]", "60");
  await typist.locator("[name=north_deg]").blur();
  await waitForBand(typist, "34.4, 60.0");
  seen.placesWithOwnBand = await chosenPlaces(typist);
  await typist.click("#own-band button");
  await waitForBand(typist, "34.4, 57.8");
  seen.placesBroughtBack = await chosenPlaces(typist);

  await first.click("button[value=answers]");
  await first.waitForURL("**/jobs/*");

  // A second person arrives on a phone while the first search runs, and waits.
  const second = await open(PHONE, "dark");
  await second.goto(address);
  // Before anything is typed, only the common places are there. A chosen one stays while the next is typed.
  seen.matchesAtFirst = await second.locator("#place-matches [role=option]:visible").count();
  await second.click("#common-places button:text-is('India')");
  await second.click("#place-search");
  await second.keyboard.type("danmarc");
  seen.nearMiss = await second.locator("#place-matches [role=option]").allTextContents();
  const matchesFor = async (typed) => {
    await second.fill("#place-search", typed);
    return second.locator("#place-matches > div").allTextContents();
  };
  seen.towns = { nuuk: await matchesFor("nuuk"), rome: await matchesFor("Rome"), aarhus: await matchesFor("Aarhus") };
  await second.fill("#place-search", "an");
  seen.mostMatches = await second.locator("#place-matches [role=option]").count();
  seen.whileTyping = await chosenPlaces(second);
  await second.fill("#place-search", "");
  await addPlace(second, "den", "Denmark");
  await addPlace(second, "denmark", "Denmark"); // once more, which must not take it away
  seen.chosenTwice = await chosenPlaces(second);
  // Somebody who chooses the place of the example means it, also after Back.
  await second.goto(`${address}/queue`);
  await second.goto(address);
  await addPlace(second, "greenland", "Greenland");
  await second.goto(`${address}/queue`);
  await second.goBack();
  await addPlace(second, "ind", "India");
  seen.exampleChosen = await chosenPlaces(second);
  // After a refused form they are still there, and the next one is added to them.
  await second.check("[name=planes][value=own]");
  await second.fill("[name=most_planes]", "0");
  await second.click("button[value=answers]");
  await second.waitForSelector(".problem[role=alert]");
  await addPlace(second, "ice", "Iceland");
  seen.afterRefusal = await chosenPlaces(second);
  await second.goto(address);
  await addPlace(second, "den", "Denmark");
  await addPlace(second, "norw", "Norway");
  await addPlace(second, "ice", "Iceland");
  await waitForBand(second, "54.6, 71.2");
  await second.locator("#place-search").blur();
  seen.phoneIsTooWide = await isWiderThanScreen(second);
  seen.phonePlaces = await chosenPlaces(second);
  await picture(second, "start-phone");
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
  await first.waitForFunction(areResultsLoaded);
  seen.numPictures = await first.locator("figure img:visible").count();
  await picture(first, "result");
  // Every page carries the loops of the 101, and nobody loads them before opening it.
  const loops = [];
  first.on("request", (request) => { if (request.url().includes("/static/loops/")) loops.push(request.url()); });
  await first.reload();
  await first.waitForLoadState("networkidle");
  seen.loopsWhileClosed = loops.length;
  await first.click(".engineers > summary");
  await picture(first, "result-engineers");
  await first.setViewportSize(PHONE);
  seen.phoneIsTooWide ||= await isWiderThanScreen(first);
  await first.setViewportSize(DESKTOP);

  // A word leads to its entry in the closed section, which opens there, and again after it was closed.
  seen.isOpenAtFirst = await first.locator(".mechanics").evaluate((section) => section.open);
  for (let time = 0; time < 2; time++) {
    await first.locator("main a.term[href='#inclination']").first().click();
    await first.waitForFunction(() => document.querySelector(".mechanics").open);
    seen.entryTop = await first.locator("#inclination").evaluate((entry) => Math.round(entry.getBoundingClientRect().top));
    await first.click(".mechanics > summary");
  }
  await first.click(".mechanics > summary");
  await first.locator("#earth-turns").scrollIntoViewIfNeeded();
  await first.waitForFunction(() => document.querySelector("#earth-turns img").naturalWidth > 0);
  seen.loopsOnceOpen = loops.map((url) => url.split("/").pop());
  await first.click(".mechanics > summary");

  // They ask why fewer satellites are not enough.
  await first.getByText("comes closest").last().click();
  await first.waitForURL((url) => String(url) !== resultAddress);
  await first.waitForSelector("figure img", { timeout: 120000 });
  seen.miss = await first.innerText("h1");
  await first.waitForFunction(areResultsLoaded);
  await picture(first, "nearest-miss");

  // From the result it is one tap to the other question about the same region, and from there one back.
  const third = await open(PHONE);
  await third.goto(resultAddress);
  seen.suggestedNumber = await third.inputValue(".ask-on [name=num_sats]");
  await third.click(".ask-on button");
  await third.waitForURL((url) => String(url) !== resultAddress);
  await third.waitForSelector(".engineers", { timeout: 120000 });
  await third.waitForFunction(() => !document.querySelector("[data-live]"), null, { timeout: 120000 });
  await third.waitForFunction(areResultsLoaded);
  seen.bestElevation = await third.innerText("h1");
  seen.bestElevationInWords = await third.innerText(".lead");
  seen.phoneIsTooWide ||= await isWiderThanScreen(third);
  await picture(third, "best-elevation-phone");
  await third.setViewportSize(DESKTOP);
  await picture(third, "best-elevation");
  await third.setViewportSize(PHONE);
  seen.suggestedElevation = await third.inputValue(".ask-on [name=min_elevation_deg]");

  // On the first page, whatever was answered stays when somebody asks the other question, also with the links above.
  await third.goto(address);
  await addPlace(third, "ice", "Iceland");
  await third.check("[name=in_view][value=two]");
  await third.click("header [data-question=elevation]");
  await third.waitForFunction(() => document.querySelector("[name=text]").value.includes("num_sats = 60"));
  seen.elevationHeadline = await third.locator("h1:visible").allTextContents();
  seen.elevationText = await third.inputValue("[name=text]");
  await picture(third, "start-elevation-phone");
  await third.click(".questions label:has([value=satellites])");
  await third.waitForFunction(() => document.querySelector("[name=text]").value.includes("min_elevation_deg = 20"));
  seen.placesAfterBothQuestions = await chosenPlaces(third);

  // Without scripts, a link still leads to the section, and places are chosen from a plain list.
  const plain = await browser.newContext({ viewport: PHONE, javaScriptEnabled: false });
  const reading = await plain.newPage();
  await reading.goto(resultAddress);
  await reading.locator("main a.term[href='#inclination']").first().click();
  seen.scrolledWithoutScripts = (await reading.locator(".mechanics").boundingBox()).y < PHONE.height;
  await reading.goto(address);
  await reading.selectOption("#places", ["Denmark", "India"]);
  await picture(reading, "start-phone-without-scripts");

  console.log(JSON.stringify(seen));
  await browser.close();
}

main().catch((error) => {
  console.error(error);
  process.exit(1);
});
