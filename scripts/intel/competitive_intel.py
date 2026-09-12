#!/usr/bin/env python3
"""
Competitive Intelligence Hook Generator.

For any prospect, generates a hook showing:
1. A peer company in their space that automated X
2. The specific outcome they got (with numbers)
3. The 3-step gap between where the prospect is and where the peer is
4. What it costs to close that gap

Psychology: loss aversion fires harder than gain framing.
"Your competitor automated this last month" hits differently than "you could automate this."

Usage:
  python scripts/competitive_intel.py --niche agency
  python scripts/competitive_intel.py --niche cosmetic_surgery --company "Vigo Aesthetics" --city Dubai
  python scripts/competitive_intel.py --list
  python scripts/competitive_intel.py --all     # show hooks for every niche

Import:
  from scripts.competitive_intel import get_hook, NICHES
"""

import sys
import argparse
from pathlib import Path


# ─── Niche Intelligence Bank ──────────────────────────────────────────────────
# Format:
#   peer_type      : how to describe the competing company without naming them
#   what_they_built: specific system they built
#   step1/2/3      : the 3-step gap (where they started, what they built, where they are now)
#   result         : specific outcome with a number
#   timeline       : how long the build took
#   cost_vs_hire   : cost framing vs what the manual alternative costs
#   pitch_close    : what Emmanuel can do

NICHES = {
    "agency": {
        "peer_type":       "A digital agency in their market",
        "what_they_built": "automated client reporting pipeline",
        "step1":           "They were producing monthly reports manually — GA, Meta, LinkedIn data pulled by hand and formatted per client. One team member spent 3 days per month on this.",
        "step2":           "They built an n8n pipeline that pulls data from all platforms automatically, formats it per client, and emails it every Monday at 6AM.",
        "step3":           "That team member now handles 2 new accounts. The reporting still runs. No one touches it.",
        "result":          "Recovered 3 days per month per account manager. Added 2 new clients without adding headcount.",
        "timeline":        "2-week build",
        "cost_vs_hire":    "The build cost less than one month of a junior ops hire",
        "pitch_close":     "I can build the same pipeline for your accounts in 2 weeks.",
    },
    "cosmetic_surgery": {
        "peer_type":       "A cosmetic clinic in the same city",
        "what_they_built": "automated patient follow-up and rebooking system",
        "step1":           "Their front desk was manually tracking Botox appointments and calling patients around week 10 to rebook. Half the calls went unanswered. Patients booked elsewhere.",
        "step2":           "They built an n8n workflow that sends a WhatsApp reminder at week 10 for Botox, month 5 for filler, month 3 for skin treatments. Reminder personalised with the patient's name and treatment.",
        "step3":           "Patients rebook without calling. The front desk handles more complex cases. Repeat patient rate went up.",
        "result":          "35-40% more repeat bookings from existing patients. Front desk time on rebooking dropped by half.",
        "timeline":        "3-week build",
        "cost_vs_hire":    "The build cost less than 2 months of an additional front desk coordinator",
        "pitch_close":     "I can build this for your clinic in under 3 weeks. Botox, filler, skin — each treatment gets its own sequence.",
    },
    "dental": {
        "peer_type":       "A dental group with multiple locations",
        "what_they_built": "automated patient recall and review collection system",
        "step1":           "They were sending recall reminders manually — a coordinator at each location calling and texting patients who hadn't been in for 6+ months. Inconsistent. Location-dependent.",
        "step2":           "Built one n8n system that pulls patients overdue for checkups from their CMS, sends personalised WhatsApp/SMS recalls, and triggers a Google review request after each completed visit.",
        "step3":           "All 4 locations run on the same system. One person monitors it. Recall rate increased. Review count up significantly at all locations.",
        "result":          "Recall rate improved by 28% across locations. Google reviews grew 3x in 90 days. One coordinator now manages what 4 used to do.",
        "timeline":        "4-week build",
        "cost_vs_hire":    "Replaced the work of 3 location-specific coordinators",
        "pitch_close":     "For a multi-location practice, one centralised system handles all locations consistently. I can build that.",
    },
    "saas": {
        "peer_type":       "A SaaS company at similar scale",
        "what_they_built": "automated onboarding and churn-signal detection system",
        "step1":           "Their CS team was manually watching new signups and reaching out when accounts went quiet. With 200+ new signups per month, this didn't scale. Churn was high in weeks 3-6.",
        "step2":           "Built n8n workflows triggered by product events: day 3 no-login alert to CS, day 7 engagement score update to Slack, day 14 automated check-in email if no key action taken.",
        "step3":           "CS team now focuses on accounts with real signals. Automated emails handle standard touchpoints. Churn in the 90-day window dropped.",
        "result":          "14% reduction in 90-day churn. CS team capacity doubled without hiring.",
        "timeline":        "3-week build",
        "cost_vs_hire":    "Less than 2 months of one CS hire",
        "pitch_close":     "I can build the same event-triggered onboarding and churn detection for your product in 3 weeks.",
    },
    "ecommerce": {
        "peer_type":       "An e-commerce brand in a similar category",
        "what_they_built": "post-purchase and abandoned cart automation system",
        "step1":           "They had basic abandoned cart emails from Klaviyo but no behavioural logic — everyone got the same 3-email sequence regardless of cart value, product type, or customer history.",
        "step2":           "Built a multi-branch Klaviyo + n8n flow: high-value cart gets a personalised email within 30 min + a WhatsApp follow-up. First-time buyer gets a different sequence than a repeat customer. Product-specific recovery content based on what was left.",
        "step3":           "Abandoned cart recovery rate went from 8% to 21%. Average order value on recovered carts increased because of personalised product recommendations.",
        "result":          "Recovery rate 8% to 21%. Revenue from recovered carts alone covered the build cost in the first month.",
        "timeline":        "2-week build",
        "cost_vs_hire":    "Paid for itself in the first recovered-cart month",
        "pitch_close":     "I can build the same segmented flow for your store in 2 weeks.",
    },
    "startup": {
        "peer_type":       "A post-funding startup at similar stage",
        "what_they_built": "internal ops automation after their Series A",
        "step1":           "After raising $3M, they had a team of 12 and 5 different tools — Notion, Slack, Airtable, HubSpot, and their product. Data lived in silos. Status updates required meetings. Nothing talked to anything else.",
        "step2":           "Built n8n workflows to connect everything: new customer in HubSpot fires a Slack alert with context, Notion status updates sync to Airtable, weekly ops report auto-generated and posted to Slack every Monday.",
        "step3":           "Team of 12 operates without a dedicated ops coordinator. Weekly ops meeting cut from 90 min to 15 min. Everyone has context without having to ask.",
        "result":          "Eliminated the need to hire an ops coordinator at $70k/year. Reduced weekly meeting time by 60%. Faster decision-making across the team.",
        "timeline":        "2-week build",
        "cost_vs_hire":    "Saved one full ops hire",
        "pitch_close":     "I can build the same connected ops layer for your team in 2 weeks. Which tools do you need talking to each other first?",
    },
    "real_estate": {
        "peer_type":       "A real estate brokerage in the same market",
        "what_they_built": "automated lead follow-up and listing alert system",
        "step1":           "They were responding to listing enquiries manually. Agents had to remember to follow up. Hot leads went cold because response time was 12-24 hours and there was no system for nurturing cold leads.",
        "step2":           "Built n8n + ActiveCampaign flows: new enquiry gets an auto-response within 3 minutes with relevant listings. No-reply after 24h triggers a follow-up. Buyer preferences trigger new listing alerts automatically.",
        "step3":           "Response time: 12 hours to 3 minutes. Agents focus on warm leads. Cold leads stay in automated nurture instead of disappearing.",
        "result":          "Lead-to-viewing conversion rate increased 40%. Agents spend 30% less time on cold follow-up.",
        "timeline":        "3-week build",
        "cost_vs_hire":    "Less than one month of an additional sales coordinator",
        "pitch_close":     "I can build the same lead response and nurture system for your brokerage in 3 weeks.",
    },
    "law_firm": {
        "peer_type":       "A law firm of similar size",
        "what_they_built": "automated client intake and document request system",
        "step1":           "New client intake was done manually — receptionist calls, email chains, scanning documents, chasing signatures. Partners spent 2-3 hours per week on intake administration.",
        "step2":           "Built an n8n workflow triggered by a new contact form: auto-sends intake questionnaire, collects responses, creates client folder in their DMS, sends DocuSign for engagement letter, alerts the responsible partner.",
        "step3":           "Intake takes 15 minutes of partner time instead of 2-3 hours. Nothing falls through. Documents arrive organised.",
        "result":          "Reduced intake admin by 80%. Partners recovered 2 hours per week per partner.",
        "timeline":        "2-week build",
        "cost_vs_hire":    "Less than 2 months of an additional paralegal",
        "pitch_close":     "I can build the same automated intake for your firm in 2 weeks. What's your current intake form?",
    },
    "restaurant": {
        "peer_type":       "A restaurant group with multiple locations",
        "what_they_built": "automated review response and reservation reminder system",
        "step1":           "New Google reviews were going unresponded for days. Reservation no-shows were running at 15-20% with no reminder system. Both were killing online reputation and revenue.",
        "step2":           "Built n8n to monitor new Google reviews and draft responses for manager approval (30-second approval, not 30 minutes of writing). Added WhatsApp reservation reminders 24h and 2h before bookings.",
        "step3":           "Review response time: 3 days to same day. No-show rate dropped. Rating improved.",
        "result":          "No-show rate from 18% to 7%. Google rating improved from 4.1 to 4.6 in 60 days. Revenue from recovered tables paid for the build in week two.",
        "timeline":        "2-week build",
        "cost_vs_hire":    "Recovered the build cost in reduced no-shows within 2 weeks",
        "pitch_close":     "I can build this for all your locations from one central system in 2 weeks.",
    },
    "coaching": {
        "peer_type":       "A coaching practice at similar scale",
        "what_they_built": "automated lead nurture and session booking system",
        "step1":           "Leads from Instagram and their website were falling through the cracks. No follow-up system. People who showed interest 2 weeks ago were forgotten. Discovery calls were booked inconsistently.",
        "step2":           "Built n8n workflows: new lead from any source gets a personalised welcome sequence over 5 days, gets a Calendly booking link on day 3, gets a reminder 2h before the discovery call. No-shows get a 48h re-engagement email.",
        "step3":           "Conversion from lead to discovery call improved. Coach spends no time on admin follow-up. Calendar fills from the system.",
        "result":          "Lead-to-call conversion rate up 55%. Discovery call capacity grew from 6 to 14 per week without additional admin time.",
        "timeline":        "2-week build",
        "cost_vs_hire":    "Less than one month of a virtual assistant",
        "pitch_close":     "I can build the same lead nurture and booking system for your practice in 2 weeks.",
    },
}


# ─── Hook generator ───────────────────────────────────────────────────────────

def get_hook(niche: str, company: str = "", city: str = "") -> str:
    """
    Generate a competitive intelligence hook for a prospect.
    Returns a 3-4 sentence hook ready to paste into an email.
    """
    intel = NICHES.get(niche)
    if not intel:
        return ""

    peer     = intel["peer_type"]
    what     = intel["what_they_built"]
    result   = intel["result"]
    timeline = intel["timeline"]
    close    = intel["pitch_close"]

    # Personalise peer reference if city is provided
    if city:
        peer = peer.replace("in the same city", f"in {city}").replace("in their market", f"in {city}")

    hook = (
        f"{peer} recently built a {what}. "
        f"{result} "
        f"{timeline} build. "
        f"{close}"
    )
    return hook


def get_full_brief(niche: str, company: str = "", city: str = "") -> str:
    """Full competitive brief including 3-step gap breakdown."""
    intel = NICHES.get(niche)
    if not intel:
        return f"No intel available for niche: {niche}"

    peer     = intel["peer_type"]
    what     = intel["what_they_built"]
    step1    = intel["step1"]
    step2    = intel["step2"]
    step3    = intel["step3"]
    result   = intel["result"]
    timeline = intel["timeline"]
    cost     = intel["cost_vs_hire"]
    close    = intel["pitch_close"]

    if city:
        peer = peer.replace("in the same city", f"in {city}").replace("in their market", f"in {city}")

    target = f" for {company}" if company else ""

    return f"""COMPETITIVE INTELLIGENCE — {niche.replace('_', ' ').upper()}{f" — {company}" if company else ""}

PEER TYPE: {peer}
WHAT THEY BUILT: {what}

THE 3-STEP GAP:
  Step 1 (where they were): {step1}
  Step 2 (what they built): {step2}
  Step 3 (where they are now): {step3}

RESULT: {result}
TIMELINE: {timeline}
COST FRAMING: {cost}

EMAIL HOOK (paste-ready):
{get_hook(niche, company, city)}

PITCH CLOSE: {close}
"""


# ─── CLI ──────────────────────────────────────────────────────────────────────

def main():
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8")

    parser = argparse.ArgumentParser(description="Competitive Intelligence Hook Generator")
    parser.add_argument("--niche",   default="",  help=f"Niche: {', '.join(NICHES)}")
    parser.add_argument("--company", default="",  help="Target company name")
    parser.add_argument("--city",    default="",  help="City for peer reference (e.g. Dubai)")
    parser.add_argument("--hook",    action="store_true", help="Output hook only (for email paste)")
    parser.add_argument("--list",    action="store_true", help="List all available niches")
    parser.add_argument("--all",     action="store_true", help="Show hooks for all niches")
    args = parser.parse_args()

    if args.list:
        print("\nAvailable niches:\n")
        for key, val in NICHES.items():
            print(f"  {key:<20} {val['what_they_built']}")
        print()
        return

    if args.all:
        for key in NICHES:
            print(f"\n{'='*60}")
            print(get_hook(key))
        print()
        return

    if not args.niche:
        parser.print_help()
        return

    if args.niche not in NICHES:
        print(f"Unknown niche: {args.niche}. Use --list to see options.")
        sys.exit(1)

    if args.hook:
        print(get_hook(args.niche, args.company, args.city))
    else:
        print(get_full_brief(args.niche, args.company, args.city))


if __name__ == "__main__":
    main()
