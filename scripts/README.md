# scripts/

All entry-point commands live at this level (shims). Implementation lives in domain subdirectories.

## Domain Map

### acquisition/ — Job sourcing and scoring
| Script | Purpose |
|--------|---------|
| qualify.py | Score a job JSON file (rules-based, no LLM) |
| scraper.py | Scrape job + client data from Upwork URL |
| job_watcher.py | Process job alert emails + Telegram approvals |
| intake.py | Interactive job intake (paste job text) |
| calibrate.py | Log calibration data for scoring model |

### outreach/ — Cold email and follow-up
| Script | Purpose |
|--------|---------|
| prospector.py | Multi-source prospect finder (Maps, DesignRush, Reddit, HN) |
| outreach_runner.py | Send personalized cold emails via Gmail |
| follow_up.py | Scan 72h+ proposals, draft follow-ups, process approvals |
| email_watcher.py | Monitor Gmail for Upwork alerts and client replies |
| signal_hunter.py | Hunt for pain signals across platforms |

### rendering/ — PDF and HTML artifact generators
| Script | Purpose |
|--------|---------|
| proposal_renderer.py | Render proposal JSON to branded PDF |
| portfolio_renderer.py | Render portfolio card to PDF |
| portfolio_batch_renderer.py | Batch render multiple portfolio items |
| portfolio_card.py | Single portfolio card renderer |
| portfolio_ai_lead_renderer.py | AI lead generation portfolio piece renderer |
| carousel_renderer.py | LinkedIn carousel renderer |
| thumbnail_renderer.py | Thumbnail generator |
| handoff_renderer.py | Client handoff document renderer |
| generate_proposal_pdf.py | Proposal PDF generation utility |
| render_card.py | Generic card renderer |

### ops/ — System operations
| Script | Purpose |
|--------|---------|
| heartbeat.py | Session start health check — surfaces #1 action |
| pulse.py | System vitals on demand |
| notify.py | Telegram notification and approval utility |
| vault.py | Brain node read/write/commit |
| analytics.py | Performance reports |
| daily_tracker.py | Daily activity tracker |
| draft.py | Draft management utility |
| reauth_gmail.py | Re-authorize Gmail OAuth token |

### intel/ — Market and profile research
| Script | Purpose |
|--------|---------|
| market_intel.py | Google Trends, HN, GitHub signal analysis |
| profile_audit.py | Deep algorithmic profile audit |
| project_radar.py | Portfolio project ROI ranking |
| competitive_intel.py | Competitor analysis |
| profile_scraper.py | Upwork profile data scraper |
| upworkmrr_scraper.py | UpworkMRR data scraper |
| loom_coach.py | Loom video speech and visual analysis |
| yt_transcript.py | YouTube transcript extractor |

### tools/ — Proposal and client tools
| Script | Purpose |
|--------|---------|
| call_prep.py | Pre-call brief generator |
| quote.py | Pricing calculator and SOW investment block |
| handoff.py | Contract close and handoff sequence |
| voice.py | Proposal voice/AI-slop checker |
| proposal_engine.py | Proposal prep and voice check pipeline |

## Usage

All commands still work from the project root using the original paths:

```bash
python scripts/qualify.py sources/jobs/2026-09-12-slug.json
python scripts/prospector.py --source dr --category social-media --limit 15 --auto
python scripts/heartbeat.py
python scripts/voice.py "proposal text here"
```

The shim files at `scripts/*.py` forward execution to the domain implementations.
