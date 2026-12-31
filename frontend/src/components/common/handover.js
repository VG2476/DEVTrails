/**
 * Chrome counts swipes that follow each other within half a second as one. If something has just used a swipe for itself,
 * the next one up or down would then move nothing. A swipe down that is a little slanted, as fingers are, it gives to whatever
 * is under the pointer. So in both cases the page is scrolled from here. A mouse wheel stays with the browser, which smooths it.
 */
export function handover() {
  let used = -1e4;
  return {
    /** This event moved something else than the page. */
    use(e) { e.preventDefault(); used = e.timeStamp; },
    /** This event is for the page. */
    pass(e) { if (!e.cancelable || (e.timeStamp - used > 700 && !e.deltaX)) return; e.preventDefault(); used = e.timeStamp; window.scrollBy({ top: e.deltaY * (e.deltaMode ? 16 : 1), behavior: 'instant' }); },
  };
}
