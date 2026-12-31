import { render, screen, waitFor } from '@testing-library/react';
import userEvent from '@testing-library/user-event';
import { MemoryRouter } from 'react-router-dom';
import App from '../src/App';
import { staff } from '../src/api/client';
import { STEPS } from '../src/components/tour/steps';

const open = (path = '/dashboard') => { staff.saveSession({ access_token: 'a1', refresh_token: 'r1', role: 'admin', name: 'Asha' }); return render(<MemoryRouter initialEntries={[path]}><App /></MemoryRouter>); };
const step = (name) => screen.findByRole('dialog', { name });
const press = async (name) => userEvent.click(await screen.findByRole('button', { name }));

test('the tour is offered on the first visit, and never again once it is turned down', async () => {
  const first = open(); await press('Not now');
  expect(document.querySelector('.tour-offer')).toBeNull();
  first.unmount(); open(); await screen.findByText('187'); expect(document.querySelector('.tour-offer')).toBeNull();
});

test('it opens the page each step is about, goes back too, and ends where it says', async () => {
  open(); await press('Start the tour');
  for (const [i, s] of STEPS.entries()) {
    expect(await step(s.title)).toHaveTextContent(`${i + 1} of ${STEPS.length}`);
    if (s.page) await waitFor(() => expect(document.querySelector('.side-link[aria-current="page"]')).toHaveAttribute('href', s.page));
    if (i === 2) { await press('Back'); await step(STEPS[1].title); await press('Next'); await step(s.title); }
    await press(i === STEPS.length - 1 ? 'Finish' : 'Next');
  }
  await waitFor(() => expect(screen.queryByRole('dialog')).toBeNull()); expect(localStorage.getItem('gk.tour')).toBe('seen');
});

test('it can be started again from the menu, and works with the keyboard alone', async () => {
  localStorage.setItem('gk.tour', 'seen'); open(); await screen.findByText('187');
  const starter = screen.getByRole('button', { name: 'Take the tour' }); await userEvent.click(starter);
  await step(STEPS[0].title); await waitFor(() => expect(screen.getByRole('button', { name: 'Next' })).toHaveFocus());
  await userEvent.keyboard('{ArrowRight}'); await step(STEPS[1].title); await userEvent.keyboard('{ArrowLeft}'); await step(STEPS[0].title);
  await userEvent.tab(); await userEvent.tab(); await userEvent.tab(); await userEvent.tab(); expect(screen.getByRole('dialog')).toContainElement(document.activeElement);
  await userEvent.keyboard('{Escape}'); expect(screen.queryByRole('dialog')).toBeNull(); expect(starter).toHaveFocus();
});

test('the command palette can start it', async () => {
  localStorage.setItem('gk.tour', 'seen'); open(); await screen.findByText('187');
  await userEvent.keyboard('{Control>}k{/Control}'); await userEvent.type(await screen.findByRole('combobox'), 'tour{Enter}');
  expect(await step(STEPS[0].title)).toBeInTheDocument();
});
