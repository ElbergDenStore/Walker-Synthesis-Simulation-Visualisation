// The first page: the map, and the form and the text that follow each other. Without this script the page still
// works: places are chosen from a plain list, and each of the two buttons sends what stands above it.

import { choosePlaces, dropPlaces, pointsOfPlaces, showChosen, bandOfPlaces } from "./places.js";

const form = document.getElementById("search");
const map = document.getElementById("map");
const field = (name) => form.elements[name];
const choose = (name, value) => {
  for (const option of field(name)) option.checked = option.value === value;
};

// The map. One unit in it is one degree, and y points south.

const latitudeText = (latitude) =>
  `${Math.abs(Math.round(latitude * 10) / 10)}° ${latitude > 0 ? "N" : latitude < 0 ? "S" : ""}`.trim();

function drawBand() {
  const edges = [field("south_deg").value, field("north_deg").value];
  const [south, north] = edges.map(Number);
  // While a field is empty or not finished, the band stays where it was.
  if (edges.every((edge) => edge.trim() !== "") && Math.abs(south) <= 90 && Math.abs(north) <= 90) {
    const [mirrored, band] = map.querySelectorAll(".band");
    band.setAttribute("y", -north);
    mirrored.setAttribute("y", south);
    for (const drawn of [band, mirrored]) drawn.setAttribute("height", Math.max(north - south, 0));
    mirrored.classList.toggle("asked", Boolean(bandOfPlaces()?.isOnBothSides));
    for (const handle of map.querySelectorAll(".handle")) {
      const [x, latitude] = handle.dataset.edge === "north_deg" ? [60, north] : [-60, south];
      handle.setAttribute("transform", `translate(${x} ${-latitude})`);
      handle.querySelector("text").textContent = latitudeText(latitude);
    }
  }
  map.querySelector(".marks").replaceChildren(...pointsOfPlaces().map(([longitude, latitude]) => {
    const mark = document.createElementNS("http://www.w3.org/2000/svg", "circle");
    for (const [name, value] of Object.entries({ class: "place", r: 2.5, cx: longitude, cy: -latitude })) mark.setAttribute(name, value);
    return mark;
  }));
}

function useBandOfPlaces() {
  const band = bandOfPlaces();
  if (!band) return;
  field("south_deg").value = band.south;
  field("north_deg").value = band.north;
}

function latitudeAt(event) {
  const box = map.getBoundingClientRect();
  return Math.round(90 - (180 * (event.clientY - box.top)) / box.height);
}

for (const handle of map.querySelectorAll(".handle")) {
  const edge = handle.dataset.edge;
  handle.addEventListener("pointerdown", (event) => {
    handle.setPointerCapture(event.pointerId);
    event.preventDefault();
  });
  handle.addEventListener("pointermove", (event) => {
    if (!handle.hasPointerCapture(event.pointerId)) return;
    const south = Number(field("south_deg").value), north = Number(field("north_deg").value);
    const latitude = latitudeAt(event);
    field(edge).value = edge === "north_deg"
      ? Math.min(Math.max(latitude, south), 90)
      : Math.max(Math.min(latitude, north), -90);
    dropPlaces();
    drawBand();
  });
  handle.addEventListener("pointerup", () => follow("answers"));
}

// The form and the text. The server turns one into the other, with the rules by which it runs them.

let latest = 0;

async function follow(changed) {
  const number = ++latest;
  const body = new URLSearchParams(new FormData(form));
  body.set("changed", changed);
  const answer = await fetch("/two-views", { method: "POST", body }).catch(() => null);
  if (!answer || !answer.ok) return;
  const now = await answer.json();
  if (number !== latest) return; // something else has been changed meanwhile
  const formProblem = document.getElementById("form-problem");
  formProblem.hidden = !(now.problem && changed === "answers");
  formProblem.textContent = formProblem.hidden ? "" : now.problem;
  showSaid(document.getElementById("limit"), [now.limit || ""]);
  document.getElementById("limit").hidden = !now.limit;
  document.getElementById("usual-time").hidden = Boolean(now.limit);
  document.getElementById("text-note").textContent = (changed === "text" && now.problem) || now.note || "";
  if (now.problem) return;
  if (now.about_band) showSaid(document.getElementById("about-band"), now.about_band);
  if (changed === "answers") field("text").value = now.text;
  if (changed === "text" && now.answers) showAnswers(now.answers);
}

// What the server says, a paragraph for each text, with links to the words.
function showSaid(element, texts) {
  element.replaceChildren(...texts.map((text) => {
    const said = document.createElement("p");
    said.append(...new DOMParser().parseFromString(text, "text/html").body.childNodes);
    return said;
  }));
}

function showAnswers(answers) {
  for (const [name, value] of Object.entries(answers)) {
    if (name === "places") choosePlaces(value);
    else if (field(name) instanceof RadioNodeList) choose(name, value);
    else field(name).value = value;
  }
  drawBand();
}

form.addEventListener("change", (event) => {
  const name = event.target.name;
  if (name === "text") return follow("text");
  if (!name) return; // the field in which one searches for a place
  if (name === "places") useBandOfPlaces();
  if (name === "south_deg" || name === "north_deg") dropPlaces();
  drawBand();
  follow("answers");
});

// The two questions are also links at the top of every page. Here they keep the answers that were given.
for (const link of document.querySelectorAll("header [data-question]")) {
  link.addEventListener("click", (event) => {
    event.preventDefault();
    choose("question", link.dataset.question);
    follow("answers");
    window.scrollTo({ top: 0 });
  });
}

// When a visitor comes back with the browser's button, the browser fills in the answers again but not the map and the
// text. On any other arrival the server has made them all fit, or says that the questions cannot show the text.
const isAsItCame = (input) =>
  input.type === "radio" ? input.checked === input.defaultChecked
    : input.tagName === "SELECT" ? [...input.options].every((option) => option.selected === option.defaultSelected)
    : input.value === input.defaultValue;

window.addEventListener("pageshow", () => {
  const isTextChanged = !isAsItCame(field("text"));
  const areAnswersChanged = [...form.querySelectorAll("input[name], select[name]")].some((input) => !isAsItCame(input));
  showChosen();
  if (areAnswersChanged) useBandOfPlaces();
  drawBand();
  if (areAnswersChanged && !isTextChanged && !document.querySelector(".problem[role=alert]")) follow("answers");
});
