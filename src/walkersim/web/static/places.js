// The places on the first page: a few common ones to tap, a field to search for any other, and the chosen ones as
// buttons that take them away again. Nothing else takes a place away, except a visitor who sets a band of their own.
//
// What is chosen is kept in the plain list, the <select> that a page without scripts shows, so the form sends it either
// way. Whenever a visitor adds or removes a place, the list gets the event "change", which start.js listens to.

const list = document.getElementById("places");
const picker = document.getElementById("place-picker");
const search = document.getElementById("place-search");
const matches = document.getElementById("place-matches");
const chosenList = document.getElementById("chosen-places");
const commonList = document.getElementById("common-places");
const ownBand = document.getElementById("own-band");
const takeBack = ownBand.querySelector("button");
const example = document.getElementById("place-example");
const news = document.getElementById("place-news");
const chosen = () => [...list.selectedOptions];

document.getElementById("plain-places").hidden = true;
picker.hidden = false;

// What start.js uses.

// The band that the chosen places need, as latitude_bands.py works it out: distances from the equator, because satellites cover
// both sides of it alike. Null if none is chosen.
export function bandOfPlaces() {
  const bands = chosen().map((option) => [Number(option.dataset.south), Number(option.dataset.north)]);
  if (!bands.length) return null;
  const nearest = Math.min(...bands.map(([south, north]) => (south <= 0 && north >= 0 ? 0 : Math.min(Math.abs(south), Math.abs(north)))));
  const farthest = Math.max(...bands.flat().map(Math.abs));
  const isSouth = bands.every(([, north]) => north <= 0);
  return {
    south: isSouth ? -farthest : nearest,
    north: isSouth ? 0 - nearest : farthest,
    isOnBothSides: !isSouth && bands.some(([south]) => south < 0),
  };
}

export const pointsOfPlaces = () => chosen().map((option) => [option.dataset.longitude, option.dataset.latitude]);

export function choosePlaces(names) {
  for (const option of list.options) option.selected = names.includes(option.value);
  showChosen();
}

// The visitor has set a band of their own, so the places no longer count. One click brings them back.
export function dropPlaces() {
  const names = chosen().map((option) => option.value);
  if (!names.length) return;
  choosePlaces([]);
  takeBack.textContent = `Back to ${names.length > 3 ? `the ${names.length} places` : names.join(", ")}`;
  takeBack.onclick = () => { choosePlaces(names); tellStart(); };
  takeBack.hidden = false;
}

export function showChosen() {
  const options = chosen();
  if (history.state?.hasChosen || options.some((option) => !option.defaultSelected)) delete list.dataset.example;
  const isExample = list.hasAttribute("data-example") && options.length > 0;
  chosenList.classList.toggle("example", isExample);
  chosenList.replaceChildren(...options.map((option) => buttonFor(option, `Remove ${option.value}`, remove)));
  commonList.replaceChildren(...[...list.options]
    .filter((option) => option.hasAttribute("data-common") && (isExample || !option.selected))
    .map((option) => buttonFor(option, `Add ${option.value}`, add)));
  example.hidden = !isExample;
  ownBand.hidden = options.length > 0;
  takeBack.hidden = true;
}

function buttonFor(option, whatItDoes, act) {
  const button = document.createElement("button");
  button.type = "button";
  button.textContent = option.value;
  button.setAttribute("aria-label", whatItDoes);
  button.addEventListener("click", () => act(option));
  const item = document.createElement("li");
  item.append(button);
  return item;
}

// Adding and removing.

const tellStart = () => list.dispatchEvent(new Event("change", { bubbles: true }));

function add(option) {
  if (list.hasAttribute("data-example")) for (const other of chosen()) other.selected = false;
  option.selected = true;
  finish(`${option.value} is chosen.`);
}

function remove(option) {
  const position = chosen().indexOf(option);
  option.selected = false;
  finish(`${option.value} is removed.`);
  const buttons = chosenList.querySelectorAll("button");
  if (buttons.length) buttons[Math.min(position, buttons.length - 1)].focus();
}

function finish(said) {
  delete list.dataset.example;
  rememberChoice();
  showChosen();
  news.textContent = said;
  tellStart();
}

// The browser keeps this with the address, so that on Back what somebody chose is not taken for the example, even if it
// is the same place. A link within the page makes a new address.
const rememberChoice = () => history.replaceState({ hasChosen: true }, "");
window.addEventListener("hashchange", () => list.hasAttribute("data-example") || rememberChoice());

// Searching. The list of matches is below the field while it is open; `marked` is the one that Enter takes.

const MOST_MATCHES = 5;
let marked = -1;
const plain = (text) => text.normalize("NFD").replace(/\p{M}/gu, "").toLowerCase().replaceAll("ø", "o").replaceAll("æ", "ae");

// How well a place fits what was typed; smaller is better. Best are places with a name that begins with it, then those in
// which a later word does, then those that have it inside, and last those that begin with nearly the same letters, as
// "Danmarc" for Denmark. Of equals, the shortest name: "nor" is Norway before North America.
function distanceOf(names, typed) {
  return Math.min(...names.filter(Boolean).map(plain).map((name) => {
    const at = name.indexOf(typed);
    if (at >= 0) return 1000 * (at === 0 ? 0 : ` ${name}`.includes(` ${typed}`) ? 1 : 2) + name.length;
    const mistakes = mistakesIn(typed, name);
    return mistakes <= typed.length / 4 ? 1000 * (2 + mistakes) + name.length : Infinity;
  }));
}

// A country is also found by its capital, after the places that fit as well by their own name. `capital` is then the
// one that fits, so that the list can say that the whole country is meant.
function match(option, typed) {
  const own = distanceOf([option.value.replace(/^The /, ""), ...option.dataset.also.split(", ")], typed);
  const found = { option, away: own, capital: "" };
  for (const capital of option.dataset.capitals.split("; ")) {
    const away = distanceOf([capital], typed) + 500;
    if (away < found.away) Object.assign(found, { away, capital });
  }
  return found;
}

// How many letters are wrong, missing or too many in what was typed, against the beginning of a name (the distance of
// Levenshtein). Each round of the loop takes one more letter of the name.
function mistakesIn(typed, name) {
  let row = Array.from({ length: typed.length + 1 }, (_, number) => number);
  let fewest = row.at(-1);
  for (const letter of name) {
    const next = [row[0] + 1];
    for (let at = 1; at <= typed.length; at++) {
      next.push(Math.min(row[at] + 1, next[at - 1] + 1, row[at - 1] + (typed[at - 1] !== letter)));
    }
    row = next;
    fewest = Math.min(fewest, row.at(-1));
  }
  return fewest;
}

function element(role, text, className) {
  const made = document.createElement("div");
  made.setAttribute("role", role);
  made.textContent = text;
  if (className) made.className = className;
  return made;
}

function showMatches() {
  const typed = plain(search.value.trim());
  if (!typed) return hideMatches();
  const found = [...list.options]
    .map((option) => match(option, typed))
    .filter(({ away }) => away < Infinity)
    .sort((one, other) => one.away - other.away)
    .slice(0, MOST_MATCHES);
  matches.replaceChildren(...found.map(({ option, capital }) => {
    const item = element("option", option.value + (capital && `, all of it, with ${capital}`));
    item.id = `place-${option.index}`;
    item.setAttribute("aria-selected", option.selected && !list.hasAttribute("data-example"));
    return item;
  }));
  if (!found.length) matches.append(element("presentation", "This is not in the list. Of the towns, it has only capitals. Type the country instead, for example Greenland, or a sea.", "none"));
  matches.hidden = false;
  search.setAttribute("aria-expanded", "true");
  // On a phone the keyboard covers the lower half, so the field goes to the top.
  if (matches.getBoundingClientRect().bottom > window.visualViewport.height) search.scrollIntoView();
  mark(found.length ? 0 : -1);
}

function hideMatches() {
  matches.hidden = true;
  search.setAttribute("aria-expanded", "false");
  search.removeAttribute("aria-activedescendant");
  marked = -1;
}

function mark(position) {
  const items = matches.querySelectorAll("[role=option]");
  marked = Math.min(Math.max(position, -1), items.length - 1);
  items.forEach((item, at) => item.classList.toggle("marked", at === marked));
  if (marked < 0) return search.removeAttribute("aria-activedescendant");
  search.setAttribute("aria-activedescendant", items[marked].id);
  items[marked].scrollIntoView({ block: "nearest" });
}

function take(item) {
  const option = list.options[Number(item.id.slice("place-".length))];
  search.value = "";
  hideMatches();
  add(option); // which changes nothing if it is chosen already
}

search.addEventListener("input", showMatches);
search.addEventListener("click", () => matches.hidden && showMatches());
search.addEventListener("keydown", (event) => {
  if (event.key === "Enter") {
    event.preventDefault(); // which would send the form
    const items = matches.querySelectorAll("[role=option]");
    if (!matches.hidden && marked >= 0) take(items[marked]);
    search.focus();
  } else if (event.key === "ArrowDown" || event.key === "ArrowUp") {
    event.preventDefault();
    if (matches.hidden) showMatches();
    else mark(marked + (event.key === "ArrowDown" ? 1 : -1));
  } else if (event.key === "Escape" && !matches.hidden) {
    event.preventDefault();
    hideMatches();
  }
});
search.addEventListener("blur", hideMatches);
matches.addEventListener("mousedown", (event) => event.preventDefault()); // so that the field keeps the focus
matches.addEventListener("click", (event) => {
  const item = event.target.closest("[role=option]");
  if (!item) return;
  take(item);
  // On a phone the keyboard goes away, so that the map can be seen.
  if (event.pointerType === "touch") document.activeElement.blur();
  else search.focus();
});
