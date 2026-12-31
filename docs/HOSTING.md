# Hosting it

The website lives on Vercel and is always on. The rest runs on one Azure server that is switched on only for demos. While the server is off, the website offers a recorded run.

**Website:** https://gigkavach-live.vercel.app, published on 31 Dec 2026.

**Server:** https://gigkavach-demo.indiasouthcentral.cloudapp.azure.com, created on 31 Dec 2026 and kept off between demos.

## Cost

`scripts/azure.sh price` prints today's price. On 31 Dec 2026 a `Standard_E2as_v4` server in Hyderabad was $0.13 an hour, charged only while it is on. The disk (about $2.60 a month) and the web address (about $3.65 a month) are charged even while it is off. `azure.sh delete` ends all charges.

The student account allows no other region in India. Of the sizes it can run there, this is the only one with a public price.

## First time

1. `az login`
2. `scripts/azure.sh create`. It asks before creating anything, opens only the web ports, and lets SSH in only from the network you are on.
3. `scripts/azure.sh deploy`
4. Connect the website, from `frontend/`:

```bash
vercel link --project gigkavach-live
echo https://gigkavach-demo.indiasouthcentral.cloudapp.azure.com | vercel env add VITE_API_URL --environment production
../scripts/azure.sh ssh "sed -n 's/^DEMO_PASSWORD=//p' gigkavach/.env" | tr -d '\n' | vercel env add VITE_VISITOR_PASSWORD --environment production --type config --yes
vercel deploy --prod
```

Visitors are meant to know the visitor password: it lets them look around, but not change settings. Delete the `.env.local` that `vercel link` makes.

The server uses the built-in chat, not the Telegram bot. Two servers can't answer for one bot, and yours runs on your own computer.

## Demo day

```bash
scripts/azure.sh start     # a few minutes before; ready in about a minute
scripts/azure.sh stop      # straight after
```

If someone forgets, the server switches itself off at 11:30 PM Indian time. Each start replaces the demo data with fresh data.

The admin password for the public site is not the one on your computer. To see it: `scripts/azure.sh ssh "grep ADMIN_PASSWORD gigkavach/.env"`

After changing the code: `scripts/azure.sh deploy`, then `vercel deploy --prod` in `frontend/`. To run the browser tests against the public site, set `SITE` and `API` to the two addresses above, and `ADMIN_PASSWORD` and `DEMO_PASSWORD` to the server's.

## If Azure doesn't work

Run it on any laptop with `sh scripts/setup.sh`. The website's recorded run also works with no server at all. To make a new recording: `cd frontend && npm run record`. This starts a demo storm in Koramangala on the running system, and riders there who joined on Telegram get a message.
