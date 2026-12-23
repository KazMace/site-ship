# site-ship

A skill for Claude Code that looks after a hand-written static site: plain HTML, CSS and JavaScript, uploaded by FTPS.

Small sites drift. A price changes on the page and stays old in the search-engine data. A section goes and three links still point at it. This skill gives Claude an order of work: write down the facts, audit with fresh eyes, fix, prove the layout held, upload, prove the upload landed.

I am Kaiser Mace. I directed this and decided what went in. The skill, scripts and tests were written and run by Claude Code under my direction. Nobody outside the project has reviewed it.

## What is in it

- **`SKILL.md`**: the method.
- **`scripts/snap.py`**: full-page screenshots at five widths before and after an edit, with changes in red. Also makes the share image and the touch icon.
- **`scripts/upload.sh`**: saves the live copy of each file, uploads the new one, fetches it back and compares every byte. `--undo` puts the saved copies back. It refuses `.env`, keys, databases and internal notes.

## What I measured

Two made-up sites with faults put in on purpose. Claude Sonnet, three sessions each way, 23 December 2026. A script scores the finished files on what a visitor or a search engine would get.

| Job | | Site checks | Cost | Time |
|---|---|---|---|---|
| Change two prices, get it ready to ship | no skill | 5.7 of 7 | $0.20 | 81 s |
| | **with the skill** | **7.0 of 7** | $0.45 | 140 s |
| Audit the site and fix what you find | no skill | 6.0 of 9 | $0.22 | 172 s |
| | **with the skill** | **8.0 of 9** | $0.44 | 146 s |

So it did a more complete job, for about twice the cost. Without the skill Claude still got the main request right. What it missed was mostly the things around it: cache tags, share images, icons, dead CSS.

What you should know about these numbers:

- Three runs each is a small sample.
- The skill rows are a second round. In the first (7.0 of 7 and 8.3 of 9) two sessions left a missing picture on the page, so I added a rule about that and ran the skill sessions again. None left it the second time. The no-skill rows are from the first round and were not rerun.
- I dropped one check after the first round, because it asked a page to link to itself. Every session had failed it, with and without the skill.
- The team photo check is debatable. The test picture is a plain rectangle, and some sessions changed its description for that reason. They still lose the point.
- One skill session left two different boiler prices in place and asked the owner which was right, as the skill tells it to for facts. It loses that point too.
- Checks for the skill's own paperwork are scored apart and are not in this table.

Costs are what Claude Code reports at API prices.

## Limits

- Two small made-up sites, one model, one machine. I built both the skill and the test, and the faults are the kind the skill is for.
- FTPS only. No SFTP, no sites with a build step.
- `--undo` puts replaced files back. It does not delete files that were new.
- A visitor can see a half-finished upload for a few seconds. Files go up one at a time.
- Linux is tested. macOS should work but has not been tried. Windows needs WSL.

## Install

You need Claude Code, Python 3.8 or newer, Pillow (`pip install pillow`), curl, and Chrome or Chromium.

```
cp -r skills/site-ship ~/.claude/skills/
```

To upload, the site folder needs a `.env` with `FTP_HOST`, `FTP_USER`, `FTP_PASS` and `FTP_DIR`. Keep it out of git.

Start a new session in the site folder:

```
/site-ship the call-out fee is now £60, update it everywhere
```

Claude uploads only when you say so.

## Run the tests

```
pip install pyftpdlib pyopenssl
python3 tests/test_upload.py     # a real FTPS and HTTPS server on your own machine
python3 tests/test_snap.py
test-kit/run.sh results 3        # 12 Claude Code sessions, so it uses your plan or credit
```

## Licence

MIT. See [LICENSE](LICENSE).
