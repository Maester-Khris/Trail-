# Trail: know who gets your data

A local web app that follows a made-up Torontonian through websites, records what their browser sends, and shows
which companies received their details, with the Canadian route to ask each company what it holds.

## Context

Built in one day at the **AI for Digital Rights** hackathon, hosted at the Toronto Public Library (North York
Central Library), Saturday 12 December 2026.

- **Hackathon theme:** AI for Digital Rights
- **Our sub-theme:** data privacy

## The problem

When you visit a website, your browser can quietly send your details, often your email turned into a code (a
hash), to companies you never see. Canadians can ask any company what personal information it holds (PIPEDA, an
answer is due within 30 days), but almost nobody does, because they do not know who to ask and the letter is a
chore.

## Scope (v1, built today)

- **Live test:** a made-up persona (name, email, phone, address, date of birth, all fake) visits allowlisted sites
  in Chrome. Every outgoing request is recorded and searched for the persona's details, as typed, URL-encoded,
  base64, or hashed (MD5, SHA-1, SHA-256).
- **Evidence chain:** each finding shows site, receiving domain, company, and where to ask. Each link is labelled
  `observed`, `sourced` or `unverified`. We prove details were **sent to** a domain. Whether a company stored or
  sold them is always `unverified`.
- **Directory:** sourced Canadian data brokers and people-search sites with their domains and routes to ask
  (self-service page, privacy officer email, form, or none found).
- **Checkup and letter:** a private page that drafts a PIPEDA access request, with a 30-day due date. Nothing
  typed leaves the browser.
- **Tutorials:** browser, phone and email settings that reduce leakage.
- **Safe demo:** a local test page that always leaks, and a replay of a recorded run that works offline.

Not in v1: a browser extension (next step), tracking letter replies, accounts or logins, anything about real
people.

## Run it locally

You need: Python 3.12 or newer, Google Chrome, and the Playwright Python package. The server and the checks use
only the Python standard library. Live runs use Playwright to drive your installed Chrome, so no separate browser
download is needed.

1. **Open a terminal in this folder** (`checker/`).
2. **Make a virtual environment and install Playwright** (once):
   ```
   python3 -m venv .venv
   source .venv/bin/activate          # Windows: .venv\Scripts\activate
   pip install playwright
   ```
   `.venv/` is not part of the project. Any virtual environment that has Playwright works.
3. **Check the finder works** (no browser needed):
   ```
   python selftest.py
   ```
   Expected: `selftest OK` with the expected hits and 0 false positives.
4. **Start the app** (from the same activated environment, because runs start with the same Python):
   ```
   python app.py                  # another port: python app.py --port 9000
   ```
5. **Open http://127.0.0.1:8765/** in any browser. The badge at the top right should say "Local server ready".
6. **Try it:** go to **Live Test**, turn on **Sniffer armed**, choose **Local Tracker Test Page**, click
   **Launch browsing check**. It always leaks a hashed email, so you should see a finding within seconds. Choose a
   public site from the list to run on a real site. The **Chrome window** button shows or hides the browser.
7. **Offline or no wifi:** click **Replay recorded run**. It loads `last-run/report.json` and needs no network.

The server listens on this computer only (127.0.0.1) and visits only sites listed in `sites.json`. Pages from
`../room/mockup/` are served too when that folder exists.

Troubleshooting:
- "Local server ready" does not appear: the server is not running, or you opened another port.
- A live run fails to start: Chrome is not installed, or the Python running `app.py` does not have Playwright
  (activate the virtual environment, then restart `app.py`).
- A site shows `blocked` or times out: some sites refuse automated browsers. That is a result, not an error.
- The address is in use: start with `--port` and a different number.

## Files

| Path | What it does |
| --- | --- |
| `app.py` | local server and API |
| `runner.py`, `run_job.py` | Playwright browsing and request capture |
| `persona.py` | made-up persona with unique values per run |
| `finder.py` | finds the persona's details in requests |
| `matcher.py` | maps domains to companies and routes to ask |
| `sites.json` | the allowlist of sites to visit |
| `data/` | broker directory, tutorials, privacy guide |
| `ui/` | the web app |
| `testpage/` | local page that simulates a tracker |
| `last-run/` | recorded run for replay |
| `screenshots/` | screenshots of the app |

## Rules we kept

- Made-up people and made-up data only. The app never searches for or tests a real person.
- Only sites on the allowlist are visited. No logins, no accounts, no forms submitted on real sites.
- The wording is "sent to", never "sold to". The letter follows the Privacy Commissioner's sample and is not legal
  advice.
- Findings on real sites are observations from one run, not conclusions about those companies.

## Team

| Name | Role |
| --- | --- |
| Nk | Builder |
| Tucker | Researcher |
| Maedeh | Designer |
| Peter | Storyteller |

## Next step: a Chrome extension for live runs

Today a test runs from this app, on a made-up persona, on an allowlist of sites. The next step is the same check
running live in the browser a person already uses, so anyone can turn it on.

- **Turn it on:** install the extension and enter your email once. It is stored only inside the extension
  (`chrome.storage.local`) and never sent anywhere.
- **See leaks as they happen:** while you browse, it watches outgoing requests and searches them for your email,
  as typed or hashed (MD5, SHA-1, SHA-256), with the same logic as `finder.py` ported to JavaScript. The icon shows
  a count, and a line like "this site sent your email to <company>".
- **Name the company:** the broker directory (`data/directory.json`) ships inside the extension, so matching
  needs no network call.
- **Keep the evidence:** each leak is saved on your computer with the date, site, receiving domain and what was
  sent, trimmed.
- **Build the letter:** one button per company turns that evidence into a PIPEDA access request with the 30-day
  reminder. You review it and send it yourself.
- **Trust:** open source, as few permissions as possible, no network calls of its own, nothing leaves the computer.

To check before we promise it: what Chrome's current extension rules (Manifest V3) let an extension observe in
outgoing requests, including request bodies; whether the extension itself is a privacy risk and how to show users
it is not; and whether the letter wording should be reviewed by a privacy lawyer or clinic. The check above that
decides if it is possible is a one-hour spike: log requests with a minimal extension and see whether hashed values
in URLs and bodies are visible.
