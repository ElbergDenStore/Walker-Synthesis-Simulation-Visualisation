// The first page: the map, and the form and the text that follow each other. Without this script the page still
// works: a place is chosen from the list, and each of the two buttons sends what stands above it.

const form = document.getElementById("search");
const map = document.getElementById("map");
const field = (name) => form.elements[name];
const choose = (name, value) => {
  for (const option of field(name)) option.checked = option.value === value;
};

// The map. One unit in it is one degree, and y points south.

function drawStrip() {
  const south = Number(field("south_deg").value), north = Number(field("north_deg").value);
  const strip = map.querySelector(".strip");
  strip.setAttribute("y", -north);
  strip.setAttribute("height", Math.max(north - south, 0));
  for (const handle of map.querySelectorAll(".handle")) {
    const x = handle.dataset.edge === "north_deg" ? 60 : -60;
    handle.setAttribute("transform", `translate(${x} ${-Number(field(handle.dataset.edge).value)})`);
  }
  const place = field("place").selectedOptions[0].dataset;
  const mark = map.querySelector(".place");
  mark.toggleAttribute("hidden", place.latitude === undefined);
  if (place.latitude !== undefined) {
    mark.setAttribute("cx", place.longitude);
    mark.setAttribute("cy", -place.latitude);
  }
}

function usePlace() {
  const place = field("place").selectedOptions[0].dataset;
  if (place.south !== undefined) {
    field("south_deg").value = place.south;
    field("north_deg").value = place.north;
  }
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
    field("place").value = "";
    drawStrip();
  });
  handle.addEventListener("pointerup", () => follow("answers"));
}

// The form and the text. The server turns one into the other, with the rules by which it runs them.

async function follow(changed) {
  const body = new URLSearchParams(new FormData(form));
  body.set("changed", changed);
  const answer = await fetch("/two-views", { method: "POST", body }).catch(() => null);
  if (!answer || !answer.ok) return;
  const now = await answer.json();
  const formProblem = document.getElementById("form-problem");
  formProblem.hidden = !(now.problem && changed === "answers");
  formProblem.textContent = formProblem.hidden ? "" : now.problem;
  document.getElementById("text-note").textContent = (changed === "text" && now.problem) || now.note || "";
  if (now.problem) return;
  if (changed === "answers") field("text").value = now.text;
  if (changed === "text" && now.answers) showAnswers(now.answers);
}

function showAnswers(answers) {
  for (const [name, value] of Object.entries(answers)) {
    if (field(name) instanceof RadioNodeList) choose(name, value);
    else field(name).value = value;
  }
  drawStrip();
}

form.addEventListener("change", (event) => {
  const name = event.target.name;
  if (name === "text") return follow("text");
  if (name === "place") usePlace();
  if (name === "south_deg" || name === "north_deg") field("place").value = "";
  drawStrip();
  follow("answers");
});

// When a visitor comes back with the browser's button, the browser fills in the fields again but not the map. The
// text follows too, unless they had changed it.
window.addEventListener("pageshow", () => {
  usePlace();
  drawStrip();
  if (field("text").value === field("text").defaultValue && !document.querySelector(".problem[role=alert]")) follow("answers");
});
