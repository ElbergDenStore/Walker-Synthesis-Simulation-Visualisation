// Loads the page again and shows what has changed, without a jump. The part marked data-live says after how many seconds,
// and when no part says so any more, nothing can change. The parts marked data-part are exchanged one by one, so that
// what a visitor has opened stays open. If the new page has other parts, such as the result in place of the queue, all
// of it is shown.
const live = () => document.querySelector("[data-live]");
const nextLook = () => live() && setTimeout(refresh, 1000 * live().dataset.live);
const partsOf = (page) => [...page.querySelectorAll("[data-part]")];
const namesOf = (page) => partsOf(page).map((part) => part.dataset.part).join();

async function refresh() {
  if (document.hidden) return document.addEventListener("visibilitychange", refresh, { once: true });
  try {
    const answer = await fetch(location.href);
    if (answer.status === 429 || answer.status >= 500) throw new Error("busy");
    show(new DOMParser().parseFromString(await answer.text(), "text/html"));
  } catch {
    // The server cannot be reached or is busy at the moment. Try again.
  }
  nextLook();
}

function show(page) {
  const main = document.querySelector("main"), newMain = page.querySelector("main");
  const hadFocus = main.contains(document.activeElement);
  const headline = main.querySelector("h1").textContent;
  if (namesOf(page) === namesOf(document)) {
    const newParts = partsOf(page);
    partsOf(document).forEach((part, number) => {
      if (part.outerHTML !== newParts[number].outerHTML) part.replaceWith(newParts[number]);
    });
  } else {
    main.replaceWith(newMain);
  }
  document.title = page.title;
  const now = document.querySelector("main");
  if (now.querySelector("h1").textContent !== headline) {
    // For those who listen to the page: the new headline is read out.
    document.getElementById("news").textContent = now.querySelector("h1").textContent;
  }
  if (hadFocus && !now.contains(document.activeElement)) now.focus({ preventScroll: true });
}
nextLook();
