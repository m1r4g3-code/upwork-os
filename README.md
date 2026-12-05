<div align="center">

```
██╗   ██╗██████╗ ██╗    ██╗ ██████╗ ██████╗ ██╗  ██╗     ██████╗ ███████╗
██║   ██║██╔══██╗██║    ██║██╔═══██╗██╔══██╗██║ ██╔╝    ██╔═══██╗██╔════╝
██║   ██║██████╔╝██║ █╗ ██║██║   ██║██████╔╝█████╔╝     ██║   ██║███████╗
██║   ██║██╔═══╝ ██║███╗██║██║   ██║██╔══██╗██╔═██╗     ██║   ██║╚════██║
╚██████╔╝██║     ╚███╔███╔╝╚██████╔╝██║  ██║██║  ██╗    ╚██████╔╝███████║
 ╚═════╝ ╚═╝      ╚══╝╚══╝  ╚═════╝ ╚═╝  ╚═╝╚═╝  ╚═╝    ╚═════╝ ╚══════╝
```

**An agent-operated freelancing business system built on Claude Code.**
Job qualification, proposal engineering, client lifecycle, outreach and branded rendering, run by a persistent
strategic engine with its own memory.

[![Engine](https://img.shields.io/badge/Engine-Claude%20Code-blueviolet?style=flat-square)](https://claude.ai/code)
[![Intelligence](https://img.shields.io/badge/Intelligence-IRIS-E8FF3A?style=flat-square&labelColor=080808)](#4-iris-the-intelligence-engine)
[![Tier 3](https://img.shields.io/badge/Tier%203-Autonomous%20Daemons-E8FF3A?style=flat-square&labelColor=080808)](#10-tier-3-autonomous-daemons)
[![Python](https://img.shields.io/badge/Python-3.11%2B-3776AB?style=flat-square)](requirements.txt)

</div>

---

## Contents

1. [What this is](#1-what-this-is)
2. [Design principles](#2-design-principles)
3. [Architecture](#3-architecture)
4. [IRIS: the intelligence engine](#4-iris-the-intelligence-engine)
5. [The brain: persistent memory](#5-the-brain-persistent-memory)
6. [Repository layout](#6-repository-layout)
7. [Script library](#7-script-library)
8. [Commands](#8-commands)
9. [Core subsystems](#9-core-subsystems)
10. [Tier 3: autonomous daemons](#10-tier-3-autonomous-daemons)
11. [Persistence and autosave](#11-persistence-and-autosave)
12. [Setup](#12-setup)
13. [Configuration and secrets](#13-configuration-and-secrets)
14. [Security model](#14-security-model)
15. [The learning loop](#15-the-learning-loop)
16. [Extending the system](#16-extending-the-system)

---

## 1. What this is

Most AI freelancing tools automate mass-applying. This system does the opposite: it enforces selectivity.

It scores every job before a single connect is spent. It writes proposals as diagnoses of the client's business,
then audits them against twelve layers of AI-generated-text residue so they read like a person wrote them. It
tracks every client through a state machine across platforms, runs background daemons that watch the inbox and
draft follow-ups for one-tap approval, prospects agencies and local businesses, and renders branded PDFs, cards and
video from code.

Claude Code is the runtime. There is no web app and no hosted backend: the agent reads `CLAUDE.md` (the operating
manual), calls deterministic Python scripts for anything mechanical, and keeps all state in a private,
git-versioned knowledge base.

---

## 2. Design principles

| Principle | Implementation |
|---|---|
| **Judgment in the model, mechanics in code** | Scoring, scraping, rendering, analytics and messaging are deterministic scripts. The agent interprets their output; it never re-implements them in prose. |
| **Hard gates beat good intentions** | The bid gate (composite score under 65 = skip, red flags = skip) is enforced by the scorer and the manual, so a bad day cannot turn into a bad contract. |
| **Memory is files, not context** | Every decision, outcome and lesson is written to the brain as it happens. A new session starts from files, never from an empty context. |
| **Approve, then act** | Anything that leaves the machine (emails, follow-ups, bids) is queued and approved by a person on Telegram first. |
| **Outcomes feed back** | Every proposal is a data point. Replies, wins and ghosts are logged; three matching outcomes become a written pattern that changes the playbooks. |
| **Public code, private data** | This repository holds the engine. Client data, proposals and memory live in a separate private repository. |

---

## 3. Architecture

```
╔══════════════════════════════════════════════════════════════════════════╗
║  IRIS: PERSISTENT SELF  (Claude Code project memory, loads first)        ║
║  self-model · held opinions · decisions · predictions · narrative log    ║
╠══════════════════════════════════════════════════════════════════════════╣
║  TIER 1: REACTIVE  (Claude Code slash commands, on demand)               ║
║  /job-qualify  /write-proposal  /prep-call  /quote  /close-contract      ║
║  /profile-audit  /roast-proposal  /gap-audit  /strategy-review  ...      ║
╠══════════════════════════════════════════════════════════════════════════╣
║  TIER 2: EVENT-DRIVEN  (state machine, always active)                    ║
║  heartbeat.py  → #1 action at every session start                       ║
║  pulse.py      → system vitals on demand                                 ║
║  _QUEUE.md     → priority queue, typed events with state                 ║
║  _PIPELINE.md  → client state machine across all platforms               ║
╠══════════════════════════════════════════════════════════════════════════╣
║  TIER 3: AUTONOMOUS  (Windows Task Scheduler daemons)                    ║
║  every 30 min  → email_watcher.py   inbox scan, job alerts, client replies║
║  every 15 min  → job_watcher.py     Telegram bid approvals               ║
║  every 15 min  → follow_up.py       Telegram follow-up approvals         ║
║  every 6 h     → follow_up.py       draft follow-ups for 72 h+ proposals  ║
║  on login      → heartbeat.py       session initialisation               ║
╠══════════════════════════════════════════════════════════════════════════╣
║  PERSISTENCE  (Claude Code hooks)                                        ║
║  Stop / PreCompact / SessionEnd → vault_autosave.py → private brain repo ║
╚══════════════════════════════════════════════════════════════════════════╝
            │ reads / writes                         │ approvals
            ▼                                        ▼
   ┌──────────────────────┐                ┌──────────────────────┐
   │  brain (private git) │                │  Telegram bot        │
   │  hephzibah-brain     │                │  one-tap approve/skip│
   └──────────────────────┘                └──────────────────────┘
```

**Control plane.** Every autonomous action surfaces as a Telegram card (a job score card or a draft follow-up).
The operator taps Approve or Skip; the next 15-minute tick processes the callback, logs it and updates the brain.
Nothing outbound fires without that tap.

---

## 4. IRIS: the intelligence engine

IRIS is the named strategic engine: a persistent self-model the agent loads before any operational file, so judgment
carries across sessions instead of resetting.

```
iris_self.md          self-model: purpose, continuity, known limits
iris_opinions.md      held opinions, each with a confidence level and a falsification condition
iris_decisions.md     settled positions that are not re-derived every session
iris_predictions.md   forecasts with confidence, basis, outcome and calibration delta
iris_narrative.md     temporal log: what happened, what surprised it, what changed its mind
```

**Self-check, run internally before every strategic output:**
```
Mirror test     → "Am I saying this because it is true, or because it is what the operator wants to hear?"
Falsification   → "What specific evidence would change this position?"
Uncertainty     → "What am I least confident about here?"
```

**Opinions are hypotheses.** Each states its confidence and the evidence that would falsify it. Opinions change
from evidence, never from pushback alone; every change is logged with the old position, the evidence and the new
position.

**Predictions are calibration data.** Each forecast records its confidence and basis. When it resolves, the
outcome and the delta are logged, so the system learns whether it systematically over- or under-estimates.

**Temporal framing.** IRIS quantifies time ("17 days since the last post", "4 days past the expected window"),
never "overdue" or "pending". Concrete numbers resist deferral.

---

## 5. The brain: persistent memory

The brain is a separate **private** git repository, cloned locally as `hephzibah-brain-temp/` (git-ignored here).
It is a typed knowledge graph of Markdown nodes with frontmatter, shared across several systems built on the same
architecture.

```
hephzibah-brain-temp/
├── _SESSION.md          session checkpoint (read first, written at session end)
├── _QUEUE.md            priority queue, typed events, state-tracked
├── _PIPELINE.md         every active client, every platform, off-platform contacts
├── _CONTEXT.md          operator profile
├── upwork/
│   ├── identity/        profile, niche, pricing, voice
│   ├── market/          intelligence, niches, confirmed patterns
│   ├── jobs/            evaluated job cards
│   ├── proposals/       sent proposals, outcomes, best-performing corpus
│   ├── clients/         client quality nodes
│   ├── playbooks/       proposal framework, client archetypes, Loom strategy
│   ├── performance/     metrics and weekly insights
│   └── concepts/        platform mechanics, pricing, discovery, positioning frameworks
├── outreach/            cold outreach domain, prospect nodes
├── fiverr/              second-platform domain (separate fees, separate risks)
└── concepts/            cross-domain concepts and protocols
```

**Rules.** Pull before push. Append only: nodes are never deleted. New nodes default to `sensitivity: private`.
Every significant command output is summarized into the relevant node, and the full artifact is written to
`outputs/`.

---

## 6. Repository layout

```
Upwork OS/
├── CLAUDE.md                  operating manual: load order, principles, procedures, commands
├── README.md
├── requirements.txt           pinned Python dependencies
├── config.example.py          template for config.py (Telegram, paths); real file is git-ignored
├── .env.example               template for .env; real file is git-ignored
├── skills-lock.json           HyperFrames skill versions
├── .claude/
│   ├── settings.json          permissions + vault autosave hooks
│   ├── commands/              19 slash commands (/job-qualify, /write-proposal, ...)
│   └── skills/                video, motion and rendering skills
├── .agents/skills/            HyperFrames skill sources
├── scripts/                   the script library (section 7)
│   ├── acquisition/           job intake, scraping, scoring, job watcher
│   ├── intel/                 market, competitive, profile and Loom intelligence
│   ├── ops/                   heartbeat, pulse, analytics, notify, vault, Gmail drafts
│   ├── outreach/              prospector, outreach engine, email watcher, follow-ups
│   ├── rendering/             PDF proposals, portfolio cards, carousels, thumbnails
│   ├── tools/                 proposal engine, voice check, quote, call prep, handoff
│   ├── yt/                    Shorts research and forecasting tools
│   ├── *.py                   compatibility shims (old paths keep working)
│   ├── vault_autosave.py      hook target: commit + push the private brain
│   └── setup_scheduler.ps1    registers Tier 3 daemons
├── tests/
├── outputs/                   human-readable artifacts: proposals, intel, strategy, roasts, briefs
├── sources/                   raw inputs (git-ignored)
├── data/                      local database and state (git-ignored)
├── logs/                      daemon and hook logs (git-ignored)
└── hephzibah-brain-temp/      private brain (separate repo, git-ignored)
```

---

## 7. Script library

Scripts are grouped by domain under `scripts/<domain>/`. The flat `scripts/<name>.py` files are one-line shims that
re-export the real module, so every documented command (`python scripts/qualify.py ...`) keeps working after the
reorganization.

### Acquisition
| Script | Purpose |
|---|---|
| `scraper.py` | Playwright scraper for job posts and client profiles; falls back to clipboard capture when blocked |
| `intake.py` | Structures a pasted job into the standard job JSON |
| `qualify.py` | Deterministic five-dimension scoring, composite 0 to 100, hard disqualifiers |
| `calibrate.py` | Re-tunes scoring weights against logged outcomes |
| `job_watcher.py` | Qualifies jobs from email alerts; processes Telegram bid approvals |

### Intelligence
| Script | Purpose |
|---|---|
| `market_intel.py` | Keyword pulse, niche report, Google Trends, Hacker News and GitHub activity signals |
| `competitive_intel.py` | Competitive hook generation from top-earner profiles |
| `profile_audit.py` | Seven-section weighted profile audit with exact replacement text |
| `profile_scraper.py`, `upworkmrr_scraper.py` | Profile and leaderboard capture for competitor research |
| `project_radar.py` | Ranks portfolio projects by demand, proof power, uniqueness and build time |
| `loom_coach.py` | Speech (WPM, fillers, pauses) and visual (framing, eye contact, light) coaching for a recorded Loom |
| `yt_transcript.py` | Saves a YouTube transcript to `sources/` |

### Tools
| Script | Purpose |
|---|---|
| `proposal_engine.py` | Extracts budget, stack and flags from a job; validates drafts |
| `voice.py` | AI-residue detector: scores a draft and flags exact phrases |
| `quote.py` | Tiered pricing, 40/30/30 payment schedule, SOW investment block, per-run automation cost |
| `call_prep.py` | Pre-call brief: question stack (SPIN), red flags, close script |
| `handoff.py` | Delivery brief and contract-close sequence |

### Outreach
| Script | Purpose |
|---|---|
| `prospector.py` | Multi-source lead finder (Google Maps, agency directories, Reddit and Hacker News pain signals); site analysis and personalized first email |
| `outreach.py` | Queue, approve and send cold email; follow-up scheduling |
| `signal_hunter.py` | Maps job-posting intent signals to outreach angles |
| `email_watcher.py` | Gmail daemon: job alerts and reply detection |
| `follow_up.py` | Drafts follow-ups for proposals 72 h+ without reply; processes approvals |

### Operations
| Script | Purpose |
|---|---|
| `heartbeat.py` | Session start: the #1 action, queue, stale clients, overdue follow-ups |
| `pulse.py` | Vitals: pipeline, proposals (view and reply rates), account, queue |
| `analytics.py` | SQLite proposal and outcome log, weekly report |
| `notify.py` | Telegram messages and inline approval buttons |
| `vault.py` | Brain read, write and git sync |
| `draft.py`, `reauth_gmail.py` | Gmail drafts without sending; token scope upgrade |
| `daily_tracker.py` | Daily outreach rhythm tracker |

### Rendering
| Script | Purpose |
|---|---|
| `proposal_renderer.py` | Branded multi-page PDF proposals from JSON (Playwright) |
| `portfolio_renderer.py`, `portfolio_batch_renderer.py`, `portfolio_card.py` | Portfolio slides and cards |
| `carousel_renderer.py`, `render_card.py` | LinkedIn carousels and post cards |
| `thumbnail_renderer.py` | YouTube thumbnails |
| `handoff_renderer.py` | System handoff documents |

---

## 8. Commands

Slash commands live in `.claude/commands/`; the manual defines the rest.

| Command | Output |
|---|---|
| `/heartbeat` | #1 action, top queue items, overdue follow-ups, stale clients (runs at every session start) |
| `/pulse` | System vitals and diagnostics (view rate under 30% = profile suppression, not proposal quality) |
| `/job-qualify <url>` | Score card, red and green flags, timing window, bid / skip / watchlist, job card |
| `/prep-job <url>` | Intelligence brief and three possible diagnosis frames |
| `/write-proposal <job>` | Full proposal pipeline with voice check, red team gate and Loom script |
| `/proposal-pdf` | Branded PDF proposal for complex or high-budget bids |
| `/roast-proposal <file>` | Line-by-line AI-residue audit and rewrite |
| `/client-intel <client>` | Client quality score and archetype |
| `/analyze-conversation` | Where the frame shifted in a client chat, and the next message |
| `/prep-call <context>` | Opening observation, SPIN question stack, three-scenario map, close script |
| `/quote <project>` | Pricing tiers and SOW investment block |
| `/close-contract <client>` | Delivery brief and close sequence engineered for a 9 to 10 private rating |
| `/log-outcome <file> <result>` | Outcome, learning and metrics update; pattern promotion at three matches |
| `/profile-audit` | Weighted profile audit with exact text |
| `/project-radar` | Ranked portfolio projects with build specs |
| `/reputation-brief` | Profile, portfolio and content gaps |
| `/niche-radar <niche>` | Demand, competition and positioning read for a niche |
| `/gap-audit` | Skip-pattern diagnosis and root cause |
| `/strategy-review` | Weekly: what works, what fails, three concrete changes |
| `/daily-brief` | Morning pipeline status and priority actions |
| `/war-room <situation>` | All five strategy frameworks, one recommended move |

Every significant output is written to `outputs/<type>/YYYY-MM-DD-<client>-<slug>.md` with a standard header, and
summarized into the brain.

---

## 9. Core subsystems

### 9.1 Job qualification gate

```
composite = job_quality    × 0.30    scope clarity, budget realism, defined deliverables
          + client_quality × 0.30    spend history, hire rate, review score
          + fit_score      × 0.25    stack match, niche alignment, budget level
          + urgency        × 0.08
          + competition    × 0.07

< 65   → SKIP, no exceptions
65-79  → bid only with strong niche fit
80+    → priority bid inside the first two hours
```

Hard skips regardless of score: unverified payment, no spend history, open-ended scope ("as needed", "other duties"),
micromanagement signals. A forced bid below the gate is allowed but flagged `forced_bid: true` so its outcome is
tracked separately.

### 9.2 Proposal pipeline

```
Step 0   classify: no-context job (short Loom asking for context) / context job (Loom + short text)
         / complex high-budget (PDF proposal) / top-tier (text + Loom + PDF)
Step 1   mechanical prep (proposal_engine.py)
Pass 1   intel: the specific gap visible from the client's own site or post
Pass 2   psychology: archetype, real fear, what they need to believe
Pass 3   strategy: opening observation, proof point, closing question
Pass 4   draft: starts with their situation, binary closing question, banned phrases enforced
Pass 5   voice check (voice.py)
Pass 5.5 inversion + red team gate: read as the tired client on proposal #47; fix every hesitation
Pass 6   Loom script (60 to 90 s, opens on their site, names the finding, one portfolio piece, the question)
```

**Twelve AI-residue layers audited:** slop vocabulary, formal grammar (passives, nominalizations), structural tells
(equal bullets, neat wrap-ups), missing human texture, generic claims, parallel-construction count (max one triplet),
universal-pattern openers, quotable aphorisms, fake-specific proof, over-binding coherence, corporate phrasing in a
casual wrapper, and too few register shifts.

### 9.3 Client lifecycle

Off-platform contact capture is mandatory at the first client message and filed in `_PIPELINE.md`, so a platform
suspension can never make a client unreachable. Contracts close through a scripted sequence (delivery summary, an
unexpected extra, client-initiated close) designed for top private satisfaction scores, followed by a 7-day
retainer conversion sequence.

### 9.4 Strategy frameworks

Five frameworks run internally on every strategic output and explicitly on `/war-room`: **Chess** (map what each
party knows and what each move signals), **Inversion** (list what guarantees failure, remove it), **OODA** (speed of
orientation on time-sensitive opportunities), **Red Team** (attack the plan as the adversary), **Three Worlds**
(pre-decide best, base and worst case responses).

### 9.5 Video and rendering

HyperFrames skills (`.claude/skills/`) render HTML compositions to MP4: talking-head graphic overlays, captions,
motion graphics, product launch and explainer videos. Python renderers produce branded PDFs, portfolio slides,
carousels and thumbnails from JSON, all on one design token set.

---

## 10. Tier 3: autonomous daemons

Registered as Windows scheduled tasks under `\UpworkOS\` by `scripts/setup_scheduler.ps1` (Administrator
PowerShell; `-Uninstall` removes them).

```
event detected (qualifying job / proposal 72 h+ without reply)
        ↓
Telegram card: score card or draft text with ✅ / ❌ buttons
        ↓
next 15-minute tick processes the tap
   bid approved       → queued in _QUEUE.md, brain committed
   follow-up approved → status followup_sent, text logged, "send this now" confirmation
   skipped            → logged, no action
```

Follow-ups are approved on Telegram and sent by hand on the platform. Daemon output goes to `logs/` (`Get-Content
logs\emailwatcher.log -Tail 50`).

---

## 11. Persistence and autosave

Context windows end; files do not. Two mechanisms keep the brain current:

1. **The manual.** `CLAUDE.md` requires the session checkpoint, queue, IRIS files and outcome logs to be written as
   events happen, and the brain to be committed at session end.
2. **Hooks** (`.claude/settings.json`). On `Stop` (after every reply), `PreCompact` and `SessionEnd`,
   `scripts/vault_autosave.py` commits any brain changes, rebases onto the remote and pushes. It skips while a
   rebase is in progress, aborts and keeps local commits if the pull fails, logs to `logs/vault_autosave.log`, and
   always exits 0, so a network failure never interrupts a session.

The autosave targets the private brain only. This repository is never committed automatically: its commits are
deliberate and reviewed.

---

## 12. Setup

Prerequisites: Windows 10/11 (daemons use Task Scheduler; the rest is cross-platform), Python 3.11+, Node.js 18+,
git, Claude Code, ffmpeg (Loom coaching and video).

```bash
# 1. engine
git clone https://github.com/m1r4g3-code/upwork-os.git "Upwork OS" && cd "Upwork OS"
pip install -r requirements.txt
playwright install chromium

# 2. brain (private: bring your own repository with the structure in section 5)
git clone <your-private-brain-repo> hephzibah-brain-temp

# 3. local database
python scripts/analytics.py --init

# 4. configuration
cp config.example.py config.py      # Telegram token, chat id, paths
cp .env.example .env                # API keys
```

**Gmail API (Tier 3).** Google Cloud Console → enable Gmail API → OAuth client (Desktop) → save as
`credentials.json` → `python scripts/email_watcher.py --dry-run --since 24h` (authorizes once; `token.json` is
saved).

**Telegram (Tier 3).** Create a bot with @BotFather, put the token in `config.py`, message the bot, then
`python scripts/notify.py --get-chat-id` and `python scripts/notify.py --test`.

**Daemons.** Administrator PowerShell: `.\scripts\setup_scheduler.ps1`, then
`Get-ScheduledTask -TaskPath "\UpworkOS\"`.

**Verify.**
```bash
python scripts/heartbeat.py
python scripts/pulse.py
python scripts/follow_up.py --scan
python scripts/email_watcher.py --dry-run --since 24h
```

Then run `claude` in the folder. The agent loads the IRIS files and the brain, runs the heartbeat and reports the
#1 action.

---

## 13. Configuration and secrets

| File | Purpose | Tracked |
|---|---|---|
| `config.py` | Telegram token and chat id, paths | no (template: `config.example.py`) |
| `.env` | API keys | no (template: `.env.example`) |
| `credentials.json` | Google OAuth client | no |
| `token.json`, `.gmail_token.json`, `.yt_token.json` | OAuth tokens | no |
| `cookies.txt`, `yt_cookies.txt`, `data/*cookies*`, `data/*session*` | browser sessions for scraping | no |
| `data/*.db` | analytics database | no |

All of these are git-ignored. Never commit them, and scan staged files for secrets before every commit.

---

## 14. Security model

- **Separation of code and data.** This public repository holds the engine. Client records, proposals, pipeline
  state and memory live in the private brain repository.
- **Human approval on outbound actions.** Emails, follow-ups and bids pass through a Telegram approval step.
- **Credentials stay local.** Tokens and keys are git-ignored; templates document their shape without values.
- **Deliberate commits.** Commits to this repository stage named files only (never `git add -A`), after a secrets
  scan. Only the private brain is autosaved.

---

## 15. The learning loop

```
proposal sent        → upwork/proposals/sent/
reply / win / ghost  → /log-outcome
learning extracted   → appended to the proposal node, metrics updated
3 matching outcomes  → written to market/patterns/
playbooks recalibrate→ next proposals start from real data
weekly               → /strategy-review
```

The scorer can be re-tuned against logged outcomes (`calibrate.py`), and IRIS logs the gap between each forecast
and its outcome, so both the mechanical and the judgment layers improve from the same data.

---

## 16. Extending the system

- **Tool first.** Before doing any repeatable task by hand (rendering, transformation, data processing), check
  `scripts/`. If no tool exists, build it, then use it.
- **New script:** put the implementation in the right `scripts/<domain>/` package with a docstring that documents
  usage; add a flat shim only if a documented command path needs it.
- **New command:** add `.claude/commands/<name>.md` describing the role, pipeline, output format and where results
  are saved; reference it from `CLAUDE.md`.
- **New principle or procedure:** add it to `CLAUDE.md` with the reason it exists (usually the failure that proved
  it necessary).

---

<div align="center">

Built by [m1r4g3-code](https://github.com/m1r4g3-code) · Runs on [Claude Code](https://claude.ai/code)

</div>
