import { handover } from '../src/components/common/handover';

const event = (timeStamp, deltaY, cancelable = true, deltaX = 0) => ({ timeStamp, deltaX, deltaY, deltaMode: 0, cancelable, preventDefault: vi.fn() });

test('a swipe for the page scrolls it even right after one that was used elsewhere, and never twice', () => {
  const scroll = vi.spyOn(window, 'scrollBy').mockImplementation(() => {}); const hand = handover();
  const first = event(100, 50); hand.pass(first); expect(first.preventDefault).not.toHaveBeenCalled(); expect(scroll).not.toHaveBeenCalled(); // the browser does it
  hand.use(event(1000, 0)); const soon = event(1300, 50); hand.pass(soon); expect(soon.preventDefault).toHaveBeenCalled(); expect(scroll).toHaveBeenCalledWith({ top: 50, behavior: 'instant' });
  const fixed = event(1400, 50, false); hand.pass(fixed); expect(scroll).toHaveBeenCalledTimes(1); // the browser is already scrolling, so it is left alone
  const late = event(3000, 50); hand.pass(late); expect(late.preventDefault).not.toHaveBeenCalled(); expect(scroll).toHaveBeenCalledTimes(1);
});

test('a swipe down that is a little slanted always moves the page, however long ago the last one was', () => {
  const scroll = vi.spyOn(window, 'scrollBy').mockImplementation(() => {}); scroll.mockClear(); const hand = handover();
  const slanted = event(5000, 50, true, 3); hand.pass(slanted); expect(slanted.preventDefault).toHaveBeenCalled(); expect(scroll).toHaveBeenCalledWith({ top: 50, behavior: 'instant' });
});
