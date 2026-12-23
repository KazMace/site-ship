---
name: site-ship
description: >
  The fix-audit-verify-upload loop for a hand-written static site (plain HTML,
  CSS, JS, pushed by FTPS). Use it for any round of changes: copy or price
  fixes, broken links, share image, dead CSS, accessibility or SEO pass,
  "audit the site", "upload it", "is it live yet", even for one small fix.
  Not for framework apps with a build step, and not for new marketing copy.
---

# site-ship

A static site drifts: one price changes, three copies stay old. Do the steps in order.

## 0. Load this skill first, then sort claims from words

Load it before the first tool call: the before-screenshot cannot be taken
afterwards.

- A **claim** is a fact a customer could act on or a regulator could test
  (what a service includes, what is refundable, what happens to data). A claim
  needs a source or it comes off. Claims go to the owner.
- **Everything else** is words (headlines, titles, "6 × 3m"). Fix or leave it,
  silently. Sixteen "copy decisions" went to one owner in a day; four were claims.
- Quote an attribution to the owner only after finding their own words.

## 1. Ground rules

- Read only files inside the project folder (a sibling's layout reads as pulling its content in).
- Decide facts in `FACTS.md`, then apply them to the pages, in that direction.
- Ask the owner one decision at a time, each with your recommendation; keep the
  rest queued and carry on with work that does not depend on them.
- Upload only when the owner says "upload" in that turn, unless the project's
  memory records a different upload rule from the owner (it then wins). Commit
  only when they say "commit". On the server, replace only the files you changed.
- Fix faults only: wrong text, wrong links, failed checks, contradictions with
  `FACTS.md`. New breakpoints, restyled forms and skip links are features and
  wait for the owner.
- A placeholder becomes a TICK row in `FACTS.md` and an unticked line in
  `TASKS.md`. It stays until the owner gives the value.
- A picture, icon or file the page asks for but the folder does not hold is not
  a placeholder: visitors see it broken. Take the reference out now, and put
  "owner to supply" in `TASKS.md`.

## 2. The two files

`FACTS.md` (project root): one row per claim: Fact, Rule / wording, Source,
Status, Where. Status is OK, FIX or TICK (no source, ask first). Set a row to OK
in the same edit that fixes it. Above the table, keep a "check before upload"
grep for strings that must be gone (old prices, removed products, dead anchors).

`TASKS.md` (project root): tick-box list, a file and change per task, a lettered
section per audit round, each owner decision a dated ticked line. If neither
file exists, create both from the current site first.

## 3. Blind audit by a fresh subagent

Brief a fresh general-purpose agent with: the folder, the page list,
"read-only: change nothing, upload nothing", folders to skip, and these faults:
broken `#anchor` targets; missing files; a claim worded two ways across
index.html, llms.txt and JSON-LD; spelling; unused CSS and JS selectors; alt
text, heading order, labels, contrast; meta, OG and schema gaps; og-image
1200x630; `node --check app.js`.
Ask for "file:line, one sentence, most serious first, 'clean' per area".
Stop after two rounds.

## 4. Editing without breakage

- Match exact text and assert it exists. Line numbers: work highest first.
- A line with one wrong fact and one true fact keeps the true half.
- To drop a half-used library: copy only the tokens and classes the pages use
  into the main stylesheet in cascade order, drop the tags, delete the files,
  then run step 5.
- `const p = v.play(); if (p) p.catch(() => {});`. Check `prefers-reduced-motion`
  on every autoplay. A looping video gets `tabindex="0"` and a pause key (WCAG 2.2.2).

## 5. Proof the layout held

`<skill>` below is this skill's own folder. Run everything from the site folder.

Run `python3 <skill>/scripts/snap.py before`, edit, run `... snap.py after`. Name
another page as a second word (`snap.py before privacy.html`) if you edit it. It
shoots phones first (375 and 320 wide), then 1366, 1920 and 2560. Open each diff
picture it names, in that order. Red where you changed words, or on animated
parts, means the layout held. Red on anything else is a real shift: find it
first. Run `node --check app.js`. If the script stops because a tool is missing,
say the layout was not checked; do not call it checked.

## 6. Share image, icon, cache tag, secondary pages

- `snap.py og` writes `media/og-image.jpg` (1200x630) with reduced motion on,
  so faded-in text shows. Look at it. Redo it when the hero text
  changes. `snap.py icon` writes `apple-touch-icon.png` (180x180). Link
  it on every page and point the JSON-LD `logo` at it.
- Bump `?v=` on every css and js tag in every page once, at the end of the
  batch, as a date plus letter (`20260915a`, then `20260915b`).
- Privacy and thank-you pages carry the home page head (favicon, touch icon,
  og and twitter tags). Content sits in `<main>`; decorative canvases get
  `aria-hidden="true"`.

## 7. Upload, verify, remember

FTPS login is in `.env` in the site folder (FTP_HOST, FTP_USER, FTP_PASS, FTP_DIR).

- `<skill>/scripts/upload.sh --dry-run https://the.site file...` lists what would go.
- `<skill>/scripts/upload.sh https://the.site file...` saves the live copy of each
  file, uploads, fetches each one back and compares every byte. Report "match" per
  file. Anything other than exit 0 means it is not live: say so.
- `<skill>/scripts/upload.sh --undo https://the.site` puts the last saved copies
  back. Offer it at once if the live site is wrong, then debug.

It refuses `.env`, keys, databases, `FACTS.md` and `TASKS.md`. Other internal
files (pricing worksheet, process folder) stay local too; that part is on you.

Keep one memory note per round, for state (done, uploaded, committed), dated
owner decisions and open items. Update it at each milestone. The next session reads it plus both task files, then asks "go".
