# WA Driving Law Quiz

Single-file web app (`index.html`) for practicing Washington State driving laws.

- Four levels: Easy (direct rule questions, 54), Medium (short situations, 34), Hard (scenarios, 183 incl. 52 with road diagrams)
- Situations (200 real-life traffic cases, every one with a road diagram)
- 20 randomized questions per session, shuffled answers, pass mark 20/20
- Level selector, Restart, Log in / Log out; works on mobile and desktop
- Sources: Washington State Driver Guide (DOL) and RCW Title 46

## Access

`index.html` checks the email against `ALLOWED` (alekkantor@gmail.com, spikekantor11@gmail.com).
That check runs in the browser and is not real security. For enforced access, host on
Cloudflare Pages and protect it with Cloudflare Access (free for up to 50 users):

1. Cloudflare dashboard → Workers & Pages → Create → Pages → Connect to Git → select this repo. Build command: none. Output directory: `/`.
2. Zero Trust → Access → Applications → Add → Self-hosted → domain `<project>.pages.dev`.
3. Policy: Allow → Include → Emails → `alekkantor@gmail.com`, `spikekantor11@gmail.com`. Login method: One-time PIN.

Every push to `main` redeploys automatically; each commit is a stored version.

## Tests

- Unit tests (question banks, diagrams, non-repeating draws): `node --test tests/unit.test.js`
- Regression tests (full browser flows with Playwright; backend mocked, dummy admin key): `python3 tests/regression_test.py`

Retakes: every level can be retaken any number of times. Each retake draws 20 new questions and repeats none until that level's whole pool has been used.
