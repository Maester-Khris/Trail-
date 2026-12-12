# How to Protect Yourself From Online Data Leakage (Research Note)

Compiled 2026-12-12 for Trail (`checker/`). Sources verified via search summaries on `priv.gc.ca`, `support.mozilla.org`, `eff.org`, `globalprivacycontrol.org`, `ftc.gov`, plus existing project research in `room/Dox.md` and `room/research/leaked-data-top10-and-where-to-spot.md`.

## 1. Why details leak while browsing
1. **Third-party cookies & pixels**: Embedded ad/analytics scripts set cookies across unrelated websites to build behavioural ad profiles (OPC `priv.gc.ca`; FTC `consumer.ftc.gov`).
2. **Deceptive cookie banners ("dark patterns")**: Sites often make "Accept All" prominent while hiding or complicating reject controls (OPC `priv.gc.ca`).
3. **Hashed email tracking (HEMs)**: When you type an email into a newsletter or login field, scripts can hash it (`MD5`, `SHA-1`, `SHA-256`) and send it to ad networks — sometimes on blur/keystroke before form submission. Regulators such as the FTC and GDPR authorities treat hashed emails as personal data, not anonymous, because low-entropy emails can be matched across lists.
4. **Browser fingerprinting**: Scripts read HTTP headers, timezone, screen size, fonts, Canvas/Audio/WebGL properties to recognize a device even when cookies are cleared or Incognito is used (EFF Cover Your Tracks `coveryourtracks.eff.org`).
5. **Cross-app mobile Ad IDs & location permissions**: Mobile apps share device Advertising IDs and location data with ad networks unless restricted in OS settings.

## 2. Concrete defenses & honest limits
| Defense | What it stops | What it cannot stop | Source |
|---|---|---|---|
| **Firefox Enhanced Tracking Protection (Strict) + Total Cookie Protection** | Cross-site tracking cookies (per-site cookie jars), social trackers, fingerprinters, Disconnect tracker scripts | First-party collection; details you submit in a form; occasional site layout breakage (use Shield icon per site) | [Mozilla Support](https://support.mozilla.org/) |
| **Chrome third-party cookie & Ad Privacy settings** | Most third-party cookie tracking and browser Ad Topics/site-suggested ads | First-party cookies, hashed email leaks, IP address visibility | Chrome Settings (`Privacy and security`) |
| **Content blocker (`uBlock Origin`) + Privacy Badger** | Known tracker/ad beacons before they fire; Privacy Badger also sends GPC | Scripts hosted as first-party (`CNAME` or same-domain proxies); Chrome MV3 restricts full uBlock Origin | [EFF](https://eff.org/) |
| **Global Privacy Control (`Sec-GPC: 1`)** | Signals sites not to sell/share data (native in Brave, DuckDuckGo, Firefox/Edge settings; extension in Chrome/Safari) | Sites/jurisdictions that ignore GPC unless legally enforced | [globalprivacycontrol.org](https://globalprivacycontrol.org/) |
| **Per-site email aliases** | Cross-site hashed email matching (`sha256(alias1) != sha256(alias2)`) and traces spam/leaks to one company | First-party tracking on the site while logged in | Alias pattern (Apple Hide My Email, SimpleLogin, Proton Pass) |
| **Browser fingerprint hygiene** | Reduces uniqueness via EFF Cover Your Tracks check; Firefox Strict / Mullvad / Tor standardize traits | Plain IP address (requires VPN/Tor to hide IP from destination server) | [coveryourtracks.eff.org](https://coveryourtracks.eff.org/) |
| **Mobile OS limits (iOS ATT off / Android Delete Ad ID + location "While Using")** | Cross-app advertising ID linking and background location harvesting | Data you type directly into an app | OS Privacy settings |
| **Self-check & PIPEDA 30-day requests** | Finds existing exposure (search operators, Google Alerts, Have I Been Pwned for breaches) and asks companies what they hold | HIBP removes nothing; opt-out forms sometimes ask for existing info (never give *new* personal details when opting out, per NYT guide) | [priv.gc.ca](https://www.priv.gc.ca/), [haveibeenpwned.com](https://haveibeenpwned.com/), `room/Dox.md` |

## 3. Verification status
- Policy/mechanism claims grounded in OPC, Mozilla, EFF, GPC, and FTC guidance retrieved 2026-12-12.
- Exact UI menu labels across latest OS/browser versions (iOS/Android/Chrome/Firefox) should be spot-checked on a physical device before final public release.
