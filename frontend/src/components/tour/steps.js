/** The guided tour: the page each step opens, and the part of it to light up. A step without a part stands in the middle. */
export const STEPS = [
  { page: '/dashboard', title: 'Welcome to GigKavach', text: 'When bad weather stops delivery riders from working, GigKavach pays them for the hours they lost. This tour shows how, in about a minute.' },
  { page: '/dashboard', part: '.city-now', title: 'Your riders, as a city', text: 'Each building is one registered rider. The colour is how risky their area is right now. Choose a city to look closer.' },
  { page: '/heatmap', part: '[aria-label="Map of covered areas"]', title: 'Every area gets a score', text: 'Real weather, air quality, news and government alerts are checked every five minutes. At 65 out of 100, payouts start by themselves.' },
  { page: '/fraud', part: 'main .card', title: 'Claims check themselves', text: 'Riders never fill in a form. Honest claims go straight through, and only the doubtful ones wait here for you, each with its reason.' },
  { page: '/payouts', part: '[aria-label="Latest payouts, newest first"]', title: 'Follow the money', text: 'Each square is one payout. Open it to see the receipt and every step it took. No real money moves in this demo.' },
  { page: '/analytics', part: 'main .panel', title: 'Is the cover paying its way?', text: 'What riders pay in, next to what goes out. Drag the ends of the strip below the chart to look at a shorter time.' },
  { page: '/simulator', part: '[data-tour="chat"], main .card', title: 'What a rider sees', text: 'Riders only need a chat. Choose New worker, then Sign up in one click, and you are a rider too. The same bot runs on Telegram.' },
  { page: '/demo', part: 'main .card', title: 'Make it rain', text: 'Start a pretend storm and watch it all happen in about ten seconds: score, claims, fraud checks, payouts and messages.' },
  { part: '.palette-open', title: 'Find anything', text: 'Search for a rider, an area, a payment or a page from here. You can also press Ctrl K, or ⌘ K on a Mac.' },
  { title: 'Your turn', text: 'Press Start on this page to see your first storm. To see the tour again, choose Take the tour in the menu.' },
];
