// Loads the page again every two seconds and shows its new state, without a jump. It stops when the part marked
// data-live is gone, which is when nothing can change any more: then the whole page is loaded once, as the result.
async function refresh() {
  try {
    const answer = await fetch(location.href);
    const page = new DOMParser().parseFromString(await answer.text(), "text/html");
    const now = page.querySelector("[data-live]");
    if (!now) return location.reload();
    document.querySelector("[data-live]").replaceWith(now);
    document.title = page.title;
  } catch {
    // The server cannot be reached at the moment. Try again.
  }
  setTimeout(refresh, 2000);
}
setTimeout(refresh, 2000);
