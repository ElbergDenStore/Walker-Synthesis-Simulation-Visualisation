// The places on the first page: a field to search for one, and the chosen ones as buttons that take them away again.
//
// What is chosen is kept in the plain list, the <select> that a page without scripts shows, so the form sends it either
// way. Whenever a visitor adds or removes a place, the list gets the event "change", which start.js listens to.

const list = document.getElementById("places");
const picker = document.getElementById("place-picker");
const search = document.getElementById("place-search");
const matches = document.getElementById("place-matches");
const chosenList = document.getElementById("chosen-places");
const ownStrip = document.getElementById("own-strip");
const takeBack = ownStrip.querySelector("button");
const example = document.getElementById("place-example");
const news = document.getElementById("place-news");
const chosen = () => [...list.selectedOptions];

document.getElementById("plain-places").hidden = true;
picker.hidden = false;

// What start.js uses.

// The strip that the chosen places need, as strips.py works it out: distances from the equator, because satellites serve
// both sides of it alike. Null if none is chosen.
export function stripOfPlaces() {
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

// The visitor has set a strip of their own, so the places no longer count. One click brings them back.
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
  chosenList.replaceChildren(...options.map((option) => {
    const button = document.createElement("button");
    button.type = "button";
    button.textContent = option.value;
    button.setAttribute("aria-label", `Remove ${option.value}`);
    button.addEventListener("click", () => remove(option));
    const item = document.createElement("li");
    item.append(button);
    return item;
  }));
  if (options.some((option) => !option.defaultSelected)) delete list.dataset.example;
  example.hidden = !(list.hasAttribute("data-example") && options.length);
  ownStrip.hidden = options.length > 0;
  takeBack.hidden = true;
}

// Adding and removing.

const tellStart = () => list.dispatchEvent(new Event("change", { bubbles: true }));

function add(option) {
  if (list.hasAttribute("data-example")) for (const other of chosen()) other.selected = false;
  delete list.dataset.example;
  option.selected = true;
  finish(`${option.value} is added.`);
}

function remove(option) {
  const position = chosen().indexOf(option);
  delete list.dataset.example;
  option.selected = false;
  finish(`${option.value} is removed.`);
  const buttons = chosenList.querySelectorAll("button");
  if (buttons.length) buttons[Math.min(position, buttons.length - 1)].focus();
}

function finish(said) {
  showChosen();
  news.textContent = said;
  tellStart();
}

// Searching. The list of matches is below the field while it is open; `marked` is the one that Enter takes.

let marked = -1;
const plain = (text) => text.normalize("NFD").replace(/\p{M}/gu, "").toLowerCase();

// How well a place fits what was typed; smaller is better. Best are names that begin with it, then those in which a
// later word does, then those that have it somewhere inside. Of equals, the shortest: "nor" is Norway before North America.
function distance(option, typed) {
  const names = [option.value.replace(/^The /, ""), ...option.dataset.also.split(", ")].map(plain);
  return Math.min(...names.map((name) => {
    const at = name.indexOf(typed);
    if (at < 0) return Infinity;
    const kind = at === 0 ? 0 : ` ${name}`.includes(` ${typed}`) ? 1 : 2;
    return 1000 * kind + name.length;
  }));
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
  let found = [...list.options];
  if (typed) {
    const distances = new Map(found.map((option) => [option, distance(option, typed)]));
    found = found.filter((option) => distances.get(option) < Infinity).sort((one, other) => distances.get(one) - distances.get(other));
  }
  const shown = [];
  let group = "";
  for (const option of found) {
    // All places stand under their headings; those that match what was typed, best first.
    if (!typed && option.parentElement.label !== group) shown.push(element("presentation", group = option.parentElement.label, "group"));
    const item = element("option", option.value);
    item.id = `place-${option.index}`;
    item.setAttribute("aria-selected", option.selected);
    shown.push(item);
  }
  if (!found.length) shown.push(element("presentation", "There is no such place in the list. Try a country, a sea or a larger area.", "group"));
  matches.replaceChildren(...shown);
  matches.hidden = false;
  matches.scrollTop = 0;
  search.setAttribute("aria-expanded", "true");
  mark(typed && found.length ? 0 : -1);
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
  if (option.selected) remove(option);
  else add(option);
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
