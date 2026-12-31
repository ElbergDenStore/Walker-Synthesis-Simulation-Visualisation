// Loads the page again and shows its new state, without a jump. The part marked data-live says after how many seconds.
// It stops when that part is gone, which is when nothing can change any more: then the whole page is loaded once, as
// the result.
const live = () => document.querySelector("[data-live]");
const nextLook = () => setTimeout(refresh, 1000 * live().dataset.live);

async function refresh() {
  if (document.hidden) return document.addEventListener("visibilitychange", refresh, { once: true });
  try {
    const answer = await fetch(location.href);
    if (answer.status === 429 || answer.status >= 500) throw new Error("busy");
    const page = new DOMParser().parseFromString(await answer.text(), "text/html");
    const now = page.querySelector("[data-live]");
    if (!now) return location.reload();
    live().replaceWith(now);
    document.title = page.title;
  } catch {
    // The server cannot be reached or is busy at the moment. Try again.
  }
  nextLook();
}
nextLook();
