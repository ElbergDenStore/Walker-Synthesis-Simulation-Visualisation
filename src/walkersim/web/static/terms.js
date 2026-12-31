// A link to an entry of "Orbital mechanics 101" opens the section, which is closed until somebody asks for it. Without
// this script the link still leads there, and the visitor opens the section where the browser does not.
function openEntry() {
  const entry = document.getElementById(location.hash.slice(1));
  const section = entry && entry.closest(".mechanics");
  if (!section) return;
  section.open = true;
  entry.scrollIntoView();
}

window.addEventListener("hashchange", openEntry);
// The address does not change when somebody follows the same link again.
document.addEventListener("click", (event) => {
  const link = event.target.closest("a[href^='#']");
  if (link && link.hash === location.hash) openEntry();
});
openEntry();
