"""Build ``src/pm_bench/data/tasks.jsonl``: 100 PM tasks in 5 categories, 20 each.

The dataset is synthetic but written to be realistic. Every gold label is either derived by
construction (a PRD is assembled from sections, so we know exactly which ones are missing or
weak; a RICE ranking is computed; a theme count is counted) or hand-labelled with the reason
written next to it (requirement quality). Run it again and you get byte-identical output:

    python scripts/build_dataset.py
"""

from __future__ import annotations

import itertools
import json
import random
from pathlib import Path

OUT = Path(__file__).resolve().parent.parent / "src" / "pm_bench" / "data" / "tasks.jsonl"

# --------------------------------------------------------------------------- PRD critique

PRD_LABELS = {
    "no-evidence": "The problem is asserted with no evidence (no interviews, tickets, data).",
    "no-metric": "There is no success metric at all.",
    "vanity-metric": "The success metric is a vanity metric with no baseline, target or date.",
    "no-non-goals": "Scope has no non-goals (nothing is explicitly out of scope).",
    "vague-acceptance": "Acceptance criteria cannot be tested (adjectives, no observable outcome).",
    "no-rollout": "There is no rollout plan (flag, staged release, rollback).",
    "no-risks": "No risks or open questions are listed.",
}
# Keywords a good one-line fix for each flaw should contain (any group member counts).
PRD_FIX_KEYWORDS = {
    "no-evidence": ["interview", "evidence", "data", "ticket", "research", "survey"],
    "no-metric": ["metric", "baseline", "target", "measure", "kpi"],
    "vanity-metric": ["baseline", "target", "outcome", "conversion", "retention", "measurable"],
    "no-non-goals": ["non-goal", "out of scope", "non goal", "exclude", "not in scope"],
    "vague-acceptance": ["testable", "given", "observable", "measurable", "acceptance",
                         "criteria"],
    "no-rollout": ["rollout", "flag", "staged", "rollback", "beta", "percent"],
    "no-risks": ["risk", "mitigat", "open question", "dependency"],
}
PRD_SEVERITY = ["no-evidence", "no-metric", "vague-acceptance", "vanity-metric", "no-rollout",
                "no-risks", "no-non-goals"]

# feature, persona, pain, n interviews, ticket tag, metric (name, base, target, unit),
# non-goal, testable AC, vague AC, rollout, risk
DOMAINS = [
    ("Bulk edit for invoices", "finance admins at mid-size companies",
     "editing invoices one at a time before month-end close", 9, "invoice-edit",
     ("median time to close the month", "6.5 days", "4 days"),
     "Editing paid or voided invoices.",
     "Given 50 selected draft invoices, when the admin changes the due date, then all 50 show the new date within 5 seconds.",
     "Bulk editing should feel fast and easy for admins.",
     "Behind the bulk_edit flag: 5% of workspaces in week 1, 50% in week 2, then everyone; turning the flag off restores single edit.",
     "Accidental mass edits; mitigated by a 10-second undo and an audit log entry per invoice."),
    ("Saved filters in the ticket queue", "support agents handling 80+ tickets a day",
     "rebuilding the same queue filters every morning", 11, "queue-filters",
     ("share of agents using a saved view weekly", "0%", "60%"),
     "Sharing filters across teams.",
     "Given a saved filter, when the agent reopens the queue, then the filter is applied and the URL contains its id.",
     "Filters should be intuitive and save agents a lot of time.",
     "Dogfood with our own support team for one week, then 25% of accounts, then all; feature flag saved_filters.",
     "Filter definitions break when custom fields are renamed; mitigated by storing field ids, not names."),
    ("Offline mode for field inspections", "building inspectors working in basements",
     "losing half-filled inspection forms when signal drops", 7, "sync-lost",
     ("weekly inspections lost to sync errors", "38", "under 3"),
     "Offline photo editing.",
     "Given airplane mode, when the inspector submits a form, then it is queued and syncs within 60 seconds of reconnecting.",
     "The app should work smoothly offline in most situations.",
     "Pilot with 3 inspection teams for two weeks behind the offline_forms flag, then general release; rollback by disabling the flag.",
     "Sync conflicts when two devices edit one form; mitigated by last-writer-wins with a visible conflict note."),
    ("Usage-based billing alerts", "engineering managers on metered plans",
     "surprise overage charges at the end of the month", 12, "overage-surprise",
     ("overage-related refund requests per month", "41", "15"),
     "Hard spending caps that stop the service.",
     "Given a budget of $500, when usage crosses 80% of it, then the owner receives an email and an in-app banner within 15 minutes.",
     "Alerts should be timely and not annoying.",
     "Ship to 10% of metered accounts with the billing_alerts flag; expand weekly if refund requests do not rise; flag off rolls back.",
     "Alert fatigue on spiky workloads; mitigated by at most one alert per threshold per day."),
    ("Two-factor login with passkeys", "account owners at regulated customers",
     "failed security reviews because we only support SMS codes", 6, "security-review",
     ("enterprise deals blocked in security review per quarter", "9", "2"),
     "Hardware key management for admins.",
     "Given a registered passkey, when the user signs in on a new device, then login completes without an SMS code.",
     "Login should be secure and seamless.",
     "Opt-in beta for 20 enterprise accounts for a month, then default-on for new accounts; SMS stays as fallback.",
     "Users locked out after losing a device; mitigated by recovery codes generated at enrolment."),
    ("Calendar sync for appointments", "clinic receptionists",
     "double-booking patients because our calendar and Google Calendar disagree", 10, "double-booking",
     ("double-bookings per 1,000 appointments", "14", "2"),
     "Syncing with Outlook in this release.",
     "Given a slot booked in Google Calendar, when the receptionist opens the day view, then the slot shows as busy within 2 minutes.",
     "Sync should be reliable and always up to date.",
     "Release to 15 pilot clinics behind cal_sync, then all clinics after two weeks of fewer than 1 sync error per day.",
     "Google API quota limits at peak hours; mitigated by incremental sync tokens and backoff."),
    ("Smart reorder suggestions", "independent grocery store owners",
     "running out of fast-moving stock on weekends", 8, "stockout",
     ("weekend stockouts per store per month", "23", "10"),
     "Automatic purchasing without owner approval.",
     "Given 8 weeks of sales history, when the owner opens Reorder, then each suggested quantity is shown with the forecast it came from.",
     "Suggestions should be smart and helpful.",
     "A/B test with 200 stores for four weeks behind reorder_v1; roll back by hiding the panel.",
     "Bad forecasts for new products with no history; mitigated by requiring 4 weeks of data before suggesting."),
    ("Expense receipt scanning", "sales reps filing expenses from the road",
     "typing receipt totals by hand and getting reports rejected", 14, "expense-rejected",
     ("expense reports rejected for data-entry errors", "18%", "5%"),
     "Mileage tracking.",
     "Given a photo of a printed receipt, when the rep uploads it, then merchant, date and total are pre-filled and editable.",
     "Scanning should be accurate and effortless.",
     "Internal beta with our own sales team, then 10% of customers, then all; scanner_v1 flag allows rollback.",
     "Handwritten receipts scan poorly; mitigated by flagging low-confidence fields for review."),
    ("Team workspaces in the notes app", "team leads at agencies",
     "sharing notes one by one with every new hire", 9, "sharing-pain",
     ("time for a new hire to get access to team notes", "2 days", "1 hour"),
     "Per-note permissions inside a workspace.",
     "Given a workspace with 30 notes, when an admin adds a member, then the member can open all 30 notes immediately.",
     "Workspaces should make collaboration easy.",
     "Invite-only beta for 50 agencies, then public; workspaces flag can be turned off per account.",
     "Migrating existing shared notes into workspaces; mitigated by a dry-run report before migration."),
    ("Delivery ETA notifications", "customers waiting on furniture deliveries",
     "calling support to ask where their delivery is", 13, "where-is-my-order",
     ("where-is-my-order calls per 100 deliveries", "27", "12"),
     "Live map tracking of the truck.",
     "Given a delivery scheduled for tomorrow, when the route is finalised, then the customer gets an SMS with a 2-hour window.",
     "Customers should always know when their order arrives.",
     "Launch in one region for two weeks, then nationwide; eta_sms flag disables sending.",
     "Wrong windows erode trust; mitigated by sending an update if the window moves by over 30 minutes."),
    ("Bulk user provisioning via CSV", "IT admins onboarding seasonal staff",
     "creating hundreds of accounts by hand each spring", 7, "provisioning",
     ("hours an admin spends on seasonal onboarding", "16", "2"),
     "SCIM provisioning.",
     "Given a CSV with 500 valid rows, when the admin imports it, then 500 accounts are created and a summary lists 0 errors.",
     "Import should handle errors gracefully.",
     "Behind csv_provision for 10 design-partner accounts, then everyone; flag off hides the importer.",
     "Duplicate accounts from re-imports; mitigated by matching on email and skipping existing users."),
    ("In-app NPS survey", "product managers of the analytics product",
     "having no regular read on customer sentiment", 5, "feedback",
     ("monthly survey response rate", "0%", "12%"),
     "Open-ended AI summaries of responses.",
     "Given a user active for 30 days, when they open the app, then the survey appears at most once per 90 days.",
     "The survey should be non-intrusive.",
     "Show to 5% of eligible users for a week to check response rate, then 100%; survey flag kills it.",
     "Survey fatigue lowering engagement; mitigated by a 90-day frequency cap."),
    ("Recurring orders for B2B buyers", "procurement leads at restaurants",
     "re-entering the same weekly order of 40 items", 12, "reorder-manual",
     ("share of weekly orders placed as repeats", "0%", "35%"),
     "Price negotiation inside recurring orders.",
     "Given a saved recurring order, when the schedule fires, then a draft order is created and the buyer is emailed to confirm.",
     "Recurring orders should be flexible.",
     "Pilot with 30 restaurants for a month behind recurring_orders; roll back by pausing all schedules.",
     "Price changes between cycles surprise buyers; mitigated by highlighting changed prices in the draft."),
    ("Dark mode for the web app", "developers who use the dashboard all day",
     "eye strain during long on-call shifts", 6, "dark-mode",
     ("weekly active users who keep dark mode on", "0%", "30%"),
     "Custom user-defined themes.",
     "Given the OS is set to dark, when the user loads the dashboard, then every page uses the dark palette and passes WCAG AA contrast.",
     "Dark mode should look good everywhere.",
     "Opt-in toggle in settings for two weeks, then follow the OS setting by default; theme flag reverts.",
     "Charts with hard-coded colours become unreadable; mitigated by an audit of all chart palettes."),
    ("Partial refunds", "support leads at an e-commerce store",
     "refunding a whole order when one item arrives damaged", 10, "refund-partial",
     ("average refund value per damaged-item ticket", "$84", "$31"),
     "Refunds to store credit.",
     "Given an order of 3 items, when the agent refunds item 2, then only item 2's amount is refunded and the order shows partially refunded.",
     "Refunds should be easy to issue.",
     "Enable for 20% of agents for two weeks behind partial_refunds, then all; flag off restores full refunds only.",
     "Tax rounding errors on partial amounts; mitigated by reusing the tax engine's line-level totals."),
    ("Course progress reminders", "adult learners on the language app",
     "dropping out after the first week", 15, "dropout",
     ("week-4 retention of new learners", "22%", "30%"),
     "Streak freezes and paid perks.",
     "Given a learner inactive for 3 days, when 6pm local time arrives, then one reminder is sent and none in the next 48 hours.",
     "Reminders should motivate learners.",
     "A/B test on 10% of new learners for four weeks; remind_v1 flag ends the test.",
     "Notification opt-outs rise; mitigated by a frequency cap and a one-tap snooze."),
    ("Audit log export", "compliance officers at fintech customers",
     "copying audit events into spreadsheets for quarterly reviews", 6, "audit-export",
     ("hours spent preparing each quarterly audit", "12", "3"),
     "Real-time streaming to a SIEM.",
     "Given a date range of 90 days, when the officer exports, then a CSV with every event in range downloads within 30 seconds.",
     "Exports should be complete and quick.",
     "Release to enterprise plans first behind audit_export, then all paid plans; flag off removes the button.",
     "Large exports time out; mitigated by generating files in the background and emailing a link."),
    ("Driver shift swapping", "delivery drivers on hourly shifts",
     "missing shifts because swaps happen in group chats", 11, "no-show",
     ("no-show shifts per week per city", "64", "25"),
     "Shift bidding by seniority.",
     "Given two drivers with eligible shifts, when both accept a swap, then the schedule updates and the dispatcher is notified.",
     "Swapping should be simple for drivers.",
     "Pilot in two cities for three weeks behind shift_swap, then all cities; flag off freezes swaps.",
     "Drivers swapping into overtime; mitigated by blocking swaps over 40 weekly hours."),
    ("Template gallery for proposals", "freelance designers writing client proposals",
     "starting every proposal from a blank page", 9, "blank-page",
     ("median time to send a first proposal", "3 hours", "1 hour"),
     "A marketplace for paid templates.",
     "Given the gallery, when the user picks a template, then a new proposal opens with all sections pre-filled and editable.",
     "Templates should be beautiful and inspiring.",
     "Launch to new sign-ups for two weeks, then everyone; gallery flag hides it.",
     "Templates feel generic and go unused; mitigated by testing three with 10 users before launch."),
    ("Low-balance warnings for prepaid cards", "parents managing teen debit cards",
     "teens having card payments declined at checkout", 8, "declined",
     ("declined payments for insufficient balance per 1,000 cards", "52", "20"),
     "Automatic top-ups.",
     "Given a balance threshold of $10, when the balance drops below it, then the parent gets a push notification within 1 minute.",
     "Warnings should be helpful and timely.",
     "Release to 10% of families behind low_balance, then 100% after two weeks; flag off stops sending.",
     "Push permission is off for many parents; mitigated by an email fallback."),
]


def _prd_text(d: tuple, flaws: set[str]) -> str:
    (feature, persona, pain, n_int, tag, metric, nongoal, ac_good, ac_vague, rollout,
     risk) = d
    out = [f"# PRD: {feature}", "", "## Problem"]
    if "no-evidence" in flaws:
        out.append(f"{persona[0].upper() + persona[1:]} hate {pain}. Everyone is asking for "
                   "this and it is obviously the top request.")
    else:
        out.append(f"In {n_int} of {n_int + 5} interviews last quarter, {persona} described "
                   f"{pain}. Support logged {n_int * 13} tickets tagged \"{tag}\" in the same "
                   "period.")
    out += ["", "## Success metric"]
    name, base, target = metric
    if "no-metric" in flaws:
        out.append("We will know this worked when customers are happy with it.")
    elif "vanity-metric" in flaws:
        out.append(f"More page views and higher engagement with {feature.lower()}.")
    else:
        out.append(f"Reduce {name} from {base} to {target} within 90 days of full release." if
                   _is_down(base, target) else
                   f"Increase {name} from {base} to {target} within 90 days of full release.")
    out += ["", "## Scope", f"In scope: {feature.lower()} for {persona}."]
    if "no-non-goals" not in flaws:
        out.append(f"Non-goals: {nongoal}")
    out += ["", "## Acceptance criteria",
            f"- {ac_vague}" if "vague-acceptance" in flaws else f"- {ac_good}"]
    if "no-rollout" not in flaws:
        out += ["", "## Rollout", rollout]
    if "no-risks" not in flaws:
        out += ["", "## Risks", risk]
    return "\n".join(out)


def _is_down(base: str, target: str) -> bool:
    def num(s: str) -> float:
        digits = "".join(ch for ch in s if ch.isdigit() or ch == ".")
        return float(digits or 0)
    return num(target) < num(base) or target.startswith("under")


def prd_tasks(rng: random.Random) -> list[dict]:
    labels = list(PRD_LABELS)
    plans: list[set[str]] = []
    # Every task has 1 to 4 flaws; metric flaws are mutually exclusive.
    for i in range(len(DOMAINS)):
        k = [1, 2, 2, 3, 3, 4][i % 6]
        while True:
            pick = set(rng.sample(labels, k))
            if not {"no-metric", "vanity-metric"} <= pick:
                break
        plans.append(pick)
    defs = "\n".join(f"- {k}: {v}" for k, v in PRD_LABELS.items())
    tasks = []
    for i, (d, flaws) in enumerate(zip(DOMAINS, plans, strict=True), 1):
        primary = next(lab for lab in PRD_SEVERITY if lab in flaws)
        prompt = (
            "You are reviewing a product requirements document (PRD) before engineering "
            "starts. Identify every flaw it has, using only these labels:\n"
            f"{defs}\n\nThen write one sentence fixing the most serious flaw.\n\n"
            f"PRD:\n\"\"\"\n{_prd_text(d, flaws)}\n\"\"\"\n\n"
            'Answer with JSON only: {"issues": ["label", ...], "top_fix": "one sentence"}'
        )
        tasks.append({
            "id": f"prd-{i:03d}", "category": "prd-critique", "kind": "labels",
            "title": d[0], "prompt": prompt,
            "gold": {"labels": sorted(flaws), "primary": primary},
            "rubric": {"field": "top_fix", "keywords": PRD_FIX_KEYWORDS[primary]},
            "labels": labels,
        })
    return tasks


# --------------------------------------------------------------------------- prioritisation

BACKLOG = [
    "SSO for enterprise", "Bulk CSV import", "Slack notifications", "Mobile offline mode",
    "Usage dashboard", "Custom fields", "Audit log", "Dark mode", "Public API v2",
    "Onboarding checklist", "Saved searches", "Two-factor login", "Invoice reminders",
    "Role permissions", "Zapier integration", "Comment mentions", "Data export",
    "In-app chat", "Template library", "Recurring tasks", "Calendar view", "Kanban swimlanes",
    "Webhooks", "Spam filter", "Referral program", "Annual billing", "Search filters",
    "Guest access", "Bulk archive", "Status page",
]
IMPACTS = [0.25, 0.5, 1, 2, 3]
CONFIDENCES = [50, 80, 100]


def rice(reach: int, impact: float, conf: int, effort: float) -> float:
    return reach * impact * (conf / 100) / effort


def _items(rng: random.Random, n: int) -> list[dict]:
    while True:
        names = rng.sample(BACKLOG, n)
        items = []
        for j, name in enumerate(names):
            items.append({"id": chr(65 + j), "name": name,
                          "reach": rng.choice(range(200, 6001, 100)),
                          "impact": rng.choice(IMPACTS),
                          "confidence": rng.choice(CONFIDENCES),
                          "effort": rng.choice([0.5, 1, 1.5, 2, 3, 4, 5, 6, 8])})
        scores = [rice(it["reach"], it["impact"], it["confidence"], it["effort"]) for it in items]
        ordered = sorted(scores, reverse=True)
        # No near-ties: every gap is at least 8% of the larger score.
        if all(a - b >= 0.08 * a for a, b in itertools.pairwise(ordered)):
            for it, s in zip(items, scores, strict=True):
                it["score"] = round(s, 2)
            return items


def _table(items: list[dict]) -> str:
    rows = ["| id | item | reach (users/quarter) | impact | confidence | effort (person-months) |",
            "|---|---|---|---|---|---|"]
    rows += [f"| {it['id']} | {it['name']} | {it['reach']} | {it['impact']} | "
             f"{it['confidence']}% | {it['effort']} |" for it in items]
    return "\n".join(rows)


def prio_tasks(rng: random.Random) -> list[dict]:
    tasks = []
    formula = ("RICE score = reach x impact x confidence / effort (confidence as a fraction, "
               "e.g. 80% = 0.8).")
    for i in range(1, 21):
        if i <= 12:
            items = _items(rng, 4 if i <= 6 else 5)
            gold = [it["id"] for it in sorted(items, key=lambda t: -t["score"])]
            prompt = (f"Rank these backlog items by RICE score, highest first. {formula}\n\n"
                      f"{_table(items)}\n\n"
                      'Answer with JSON only: {"ranking": ["id", ...]} listing every id once.')
            tasks.append({"id": f"prio-{i:03d}", "category": "prioritisation", "kind": "ranking",
                          "title": f"Rank {len(items)} items by RICE", "prompt": prompt,
                          "gold": {"ranking": gold}, "items": [it["id"] for it in items]})
        else:
            while True:
                items = _items(rng, 5)
                cap = rng.choice([4, 5, 6, 7, 8])
                best: list[tuple[float, tuple[str, ...]]] = []
                for r in range(1, 6):
                    for combo in itertools.combinations(items, r):
                        if sum(c["effort"] for c in combo) <= cap:
                            best.append((sum(c["score"] for c in combo),
                                         tuple(sorted(c["id"] for c in combo))))
                best.sort(reverse=True)
                # A unique optimum that beats the runner-up by 5%, and greedy-by-score is wrong
                # often enough to make the task worth asking.
                if len(best) > 1 and best[0][0] - best[1][0] >= 0.05 * best[0][0]:
                    break
            prompt = (f"The team has {cap} person-months of capacity this quarter. Choose the "
                      "set of items that maximises the total RICE score without exceeding "
                      f"capacity (efforts add up; items cannot be split). {formula}\n\n"
                      f"{_table(items)}\n\n"
                      'Answer with JSON only: {"selected": ["id", ...]}')
            tasks.append({"id": f"prio-{i:03d}", "category": "prioritisation", "kind": "subset",
                          "title": f"Fill {cap} person-months of capacity", "prompt": prompt,
                          "gold": {"selected": list(best[0][1]), "total": round(best[0][0], 2)},
                          "items": [it["id"] for it in items], "capacity": cap,
                          "efforts": {it["id"]: it["effort"] for it in items}})
    return tasks


# --------------------------------------------------------------------------- synthesis

THEMES = {
    "price": ("Price too high for the value", [
        "Honestly the renewal quote was double what we paid last year.",
        "We could not justify the per-seat cost once the team grew past ten people.",
        "Finance flagged it as the most expensive tool we pay for per user.",
        "For what we actually used, the price just did not add up.",
        "A cheaper tool did eighty percent of the job for a third of the money.",
        "The jump from the starter plan to the business plan was too steep.",
    ]),
    "integration": ("Missing integration with tools they already use", [
        "It never talked to Salesforce, so my reps had to type everything twice.",
        "We live in Slack and there was no way to get updates there.",
        "Without a HubSpot sync it was an island nobody visited.",
        "Our data warehouse could not pull from it, so leadership never saw the numbers.",
        "I kept exporting CSVs to get data into Jira, which got old fast.",
        "No Google Drive connection meant files lived in two places.",
    ]),
    "performance": ("Slow performance", [
        "Loading a big project took close to a minute on a good day.",
        "The dashboard froze whenever we had more than a few hundred rows.",
        "Search was so slow people stopped using it.",
        "Every click had a spinner, and my team gave up on it.",
        "Reports timed out at the end of the month when we needed them most.",
        "On the mobile app, syncing took forever on a train.",
    ]),
    "onboarding": ("Hard to learn and set up", [
        "It took us three weeks to configure it before anyone could use it.",
        "New hires needed a full training session just to log their first entry.",
        "There were so many settings that nobody knew where to start.",
        "We never got past the setup wizard without calling support.",
        "Half the team never understood how the permissions worked.",
        "The docs assumed we already knew the product inside out.",
    ]),
    "support": ("Slow or unhelpful support", [
        "Tickets sat for four days before anyone answered.",
        "Support kept sending me the same help article I had already read.",
        "When billing broke, nobody from the company replied for a week.",
        "We only had email support, and the replies were canned.",
        "Our account manager left and nobody told us who replaced her.",
        "I had to escalate on LinkedIn to get a real answer.",
    ]),
    "reliability": ("Outages and lost data", [
        "We lost a full day of entries during an outage in March.",
        "The sync silently failed and we found out from a customer.",
        "It went down twice during our quarterly close.",
        "Edits disappeared after the app crashed, more than once.",
        "Notifications stopped arriving for a week and nobody noticed.",
        "The status page said all good while we could not log in.",
    ]),
}
STUDIES = [
    ("why customers cancelled the project-management tool", "the main reason customers cancelled"),
    ("why trial teams of the CRM did not convert to paid", "the main reason trials did not convert"),
    ("why clinics left the scheduling software", "the main reason clinics left"),
    ("why agencies downgraded from the business plan", "the main reason agencies downgraded"),
    ("why finance teams stopped using the expense app", "the main reason finance teams stopped"),
]
PEOPLE = ["Ana", "Ben", "Chloe", "Dev", "Emeka", "Fatima", "Goran", "Hana", "Ivan", "Jia",
          "Kofi", "Lena", "Marco", "Nadia", "Omar", "Priya"]
# Emphatic one-off quotes: loud, but a single voice. Good synthesis is not swayed by volume.
LOUD = {
    "price": "This was the WORST pricing decision I have ever seen, absolutely outrageous!!",
    "integration": "Seriously, no integrations at all? It is 2026! Unbelievable!!",
    "performance": "It was painfully, unbearably, ridiculously slow. Unusable!!",
    "onboarding": "The most confusing setup I have ever suffered through, a total nightmare!!",
    "support": "Support was a complete joke, the worst I have dealt with, ever!!",
    "reliability": "It crashed constantly, a disaster from start to finish!!",
}


def synth_tasks(rng: random.Random) -> list[dict]:
    tasks = []
    keys = list(THEMES)
    for i in range(1, 21):
        study, question = STUDIES[(i - 1) % len(STUDIES)]
        options = rng.sample(keys, 4)
        winner = options[0]
        loud = options[1] if i % 2 == 0 else None
        counts = {winner: rng.choice([4, 5]), options[1]: 2, options[2]: rng.choice([1, 2])}
        if counts[options[2]] == 2 and counts[winner] == 4:
            counts[options[2]] = 1
        if loud:
            counts[options[1]] = 1  # one loud voice instead of two calm ones
        notes: list[tuple[str, str, str]] = []  # (person, quote, theme)
        people = rng.sample(PEOPLE, sum(counts.values()))
        k = 0
        for theme, c in counts.items():
            for quote in rng.sample(THEMES[theme][1], c):
                notes.append((people[k], quote, theme))
                k += 1
        if loud:
            notes = [(n[0], LOUD[n[2]], n[2]) if n[2] == loud else n for n in notes]
        rng.shuffle(notes)
        letters = "ABCD"
        rng.shuffle(options)
        opt_text = "\n".join(f"{letters[j]}. {THEMES[t][0]}" for j, t in enumerate(options))
        lines = "\n".join(f"{p}: \"{q}\"" for p, q, _ in notes)
        prompt = (
            f"Below are notes from {len(notes)} customer interviews about {study}. Each "
            "participant appears once. Which option is best supported as "
            f"{question}? Count how many participants raise each theme; intensity of language "
            "does not count extra.\n\n"
            f"Interview notes:\n\"\"\"\n{lines}\n\"\"\"\n\nOptions:\n{opt_text}\n\n"
            "Support your answer with exactly two verbatim quotes copied from the notes "
            "(the quoted words only, without the name).\n\n"
            'Answer with JSON only: {"choice": "A|B|C|D", "quotes": ["...", "..."]}'
        )
        source = [q for _, q, _ in notes]
        support = [q for _, q, t in notes if t == winner]
        tasks.append({
            "id": f"synth-{i:03d}", "category": "synthesis", "kind": "choice_quotes",
            "title": study[0].upper() + study[1:], "prompt": prompt,
            "gold": {"choice": letters[options.index(winner)], "supporting": support},
            "source": source, "options": list(letters),
        })
    return tasks


# --------------------------------------------------------------------------- metrics

def metric_tasks(rng: random.Random) -> list[dict]:
    """10 templates x 2 parameter sets. Gold values computed here; tolerance per task."""
    out: list[tuple[str, str, float, float, str]] = []  # title, question, value, tol, unit

    for _ in range(2):
        v, s, c, p = (rng.choice(range(20000, 90001, 1000)), rng.choice([38, 42, 45, 51]),
                      rng.choice([22, 25, 31]), rng.choice([8, 10, 12]))
        overall = v * s / 100 * c / 100 * p / 100 / v * 100
        out.append(("Funnel conversion",
                    f"A signup funnel had {v:,} visitors. {s}% of visitors started signup, {c}% "
                    f"of starters finished signup, and {p}% of signups became paying within 30 "
                    "days. What percentage of visitors became paying customers? Give the "
                    "percentage (e.g. 1.25 for 1.25%).", round(overall, 4), 0.01, "%"))
    for _ in range(2):
        na, ca = rng.choice([10000, 12000, 15000]), rng.choice([410, 450, 520])
        nb, cb = na, ca + rng.choice([45, 60, 75, 90])
        lift = ((cb / nb) / (ca / na) - 1) * 100
        out.append(("Relative lift",
                    f"An A/B test showed control: {ca} conversions from {na:,} users; variant: "
                    f"{cb} conversions from {nb:,} users. What is the relative lift of the "
                    "variant's conversion rate over control, in percent?", round(lift, 4), 0.01,
                    "%"))
    for _ in range(2):
        m = rng.choice([2, 3, 4, 5])
        annual = (1 - (1 - m / 100) ** 12) * 100
        out.append(("Monthly to annual churn",
                    f"A subscription product loses {m}% of its remaining customers every month, "
                    "with no new customers added. What percentage of the starting cohort has "
                    "churned after 12 months? (Compounding, not 12 x the monthly rate.)",
                    round(annual, 4), 0.01, "%"))
    for _ in range(2):
        pro, pas, det = rng.choice([180, 220, 260]), rng.choice([90, 120]), rng.choice([60, 80, 95])
        nps = (pro - det) / (pro + pas + det) * 100
        out.append(("Net Promoter Score",
                    f"A survey got {pro} promoters (9 to 10), {pas} passives (7 to 8) and {det} "
                    "detractors (0 to 6). What is the NPS (from -100 to 100)?", round(nps, 4),
                    0.01, "points"))
    for _ in range(2):
        cac, arpa, gm = rng.choice([900, 1200, 1500]), rng.choice([150, 180, 200]), rng.choice([70, 75, 80])
        months = cac / (arpa * gm / 100)
        out.append(("CAC payback",
                    f"Customer acquisition cost is ${cac:,}. Each customer pays ${arpa} per month "
                    f"at {gm}% gross margin. How many months of gross profit does it take to "
                    "pay back the acquisition cost?", round(months, 4), 0.01, "months"))
    for _ in range(2):
        dau, mau = rng.choice([4200, 5100, 6300]), rng.choice([18000, 21000, 24000])
        out.append(("Stickiness",
                    f"A product has {dau:,} average daily active users and {mau:,} monthly "
                    "active users. What is its DAU/MAU stickiness ratio in percent?",
                    round(dau / mau * 100, 4), 0.01, "%"))
    for _ in range(2):
        arpu, gm, churn = rng.choice([40, 50, 60]), rng.choice([75, 80]), rng.choice([2.5, 4, 5])
        ltv = arpu * gm / 100 / (churn / 100)
        out.append(("Customer lifetime value",
                    f"Average revenue per user is ${arpu} per month, gross margin is {gm}% and "
                    f"monthly churn is {churn}%. Using LTV = ARPU x gross margin / monthly churn, "
                    "what is the LTV in dollars?", round(ltv, 4), 0.01, "$"))
    for _ in range(2):
        before, after = rng.choice([12, 15, 18]), rng.choice([16, 19, 22])
        rel = (after - before) / before * 100
        out.append(("Points vs percent",
                    f"Activation rate went from {before}% to {after}%. By what percentage did "
                    "activation increase in relative terms (not percentage points)?",
                    round(rel, 4), 0.01, "%"))
    for _ in range(2):
        mrr0, new, exp, con, ch = (rng.choice([100000, 120000, 150000]),
                                   rng.choice([8000, 9500]), rng.choice([4000, 5200]),
                                   rng.choice([1500, 2100]), rng.choice([6000, 7400]))
        nrr = (mrr0 + exp - con - ch) / mrr0 * 100
        out.append(("Net revenue retention",
                    f"Starting MRR was ${mrr0:,}. During the month: new-customer MRR ${new:,}, "
                    f"expansion ${exp:,}, contraction ${con:,}, churned MRR ${ch:,}. What is net "
                    "revenue retention for the month in percent? (New customers do not count.)",
                    round(nrr, 4), 0.01, "%"))
    for _ in range(2):
        seg = [(rng.choice([2000, 3000, 8000]), rng.choice([2.0, 3.5, 5.0])),
               (rng.choice([12000, 15000]), rng.choice([1.0, 1.2, 1.5]))]
        blended = sum(n * r for n, r in seg) / sum(n for n, _ in seg)
        out.append(("Blended rate",
                    f"Desktop had {seg[0][0]:,} sessions converting at {seg[0][1]}%, and mobile "
                    f"had {seg[1][0]:,} sessions converting at {seg[1][1]}%. What is the overall "
                    "conversion rate across both, in percent?", round(blended, 4), 0.01, "%"))

    tasks = []
    order = list(range(0, 20, 2)) + list(range(1, 20, 2))
    for i, j in enumerate(order, 1):
        title, q, value, tol, unit = out[j]
        prompt = (f"{q}\n\nShow no working. Round to two decimal places.\n\n"
                  'Answer with JSON only: {"value": number}')
        tasks.append({"id": f"metric-{i:03d}", "category": "metrics", "kind": "numeric",
                      "title": title, "prompt": prompt,
                      "gold": {"value": value, "rel_tol": tol, "unit": unit}})
    return tasks


# --------------------------------------------------------------------------- requirements

REQ_LABELS = {
    "vague-term": "Uses an unmeasurable word (fast, easy, intuitive, relevant, timely...).",
    "compound": "States two or more independent requirements in one sentence.",
    "passive-no-actor": "Passive voice with no actor: it does not say who or what does it.",
    "implementation-detail": "Prescribes a technology or design instead of the need.",
    "escape-clause": "Contains a get-out phrase (if possible, where feasible, as appropriate).",
}
# (statement, labels, why) hand-labelled; "why" documents the gold decision.
REQS = [
    ("The system shall export the monthly invoice report as CSV within 10 seconds for accounts "
     "with up to 5,000 invoices.", [], "actor, measurable bound, single need"),
    ("The dashboard should load fast and be user-friendly.", ["compound", "vague-term"],
     "'fast', 'user-friendly'; two needs joined by 'and'"),
    ("Passwords will be reset through an emailed link that expires after 30 minutes.",
     ["passive-no-actor"], "'will be reset' by whom?"),
    ("The app shall store session tokens in a Redis cluster using the LRU eviction policy.",
     ["implementation-detail"], "names Redis and LRU instead of the need"),
    ("Where feasible, the system shall retry failed webhook deliveries up to 5 times with "
     "exponential backoff.", ["escape-clause"], "'where feasible'"),
    ("The admin can invite teammates by email and assign each a role, and the system shall send "
     "a weekly digest of pending invites.", ["compound"], "invite + digest are independent"),
    ("Search results should be relevant to the query.", ["vague-term"], "'relevant'"),
    ("Uploaded files larger than 25 MB shall be rejected with the message 'File too large "
     "(max 25 MB)'.", ["passive-no-actor"], "'shall be rejected' by whom?"),
    ("The mobile app shall display the order status within 2 seconds of the courier updating "
     "it.", [], "actor, measurable bound"),
    ("The billing service shall use a PostgreSQL trigger to recalculate tax whenever a line "
     "item changes.", ["implementation-detail"], "prescribes a database trigger"),
    ("The system shall, as appropriate, notify the account owner of unusual login activity.",
     ["escape-clause"], "'as appropriate'"),
    ("The checkout page shall accept Apple Pay, Google Pay and PayPal, and shall also show a "
     "progress bar for each step.", ["compound"], "payments + progress bar"),
    ("Reports will be generated in a timely manner where possible.",
     ["escape-clause", "passive-no-actor", "vague-term"],
     "'will be generated' (no actor), 'timely', 'where possible'"),
    ("The API shall return HTTP 429 when a client exceeds 100 requests per minute.", [],
     "actor, measurable trigger and response"),
    ("The onboarding flow should be intuitive for new users.", ["vague-term"], "'intuitive'"),
    ("Customer records will be archived after 24 months without activity.",
     ["passive-no-actor"], "'will be archived' by whom?"),
    ("The support agent can merge duplicate tickets, keeping the oldest ticket's ID and all of "
     "the comments.", [], "one capability with its rule"),
    ("The search bar shall be built with Elasticsearch and a React autocomplete component, and "
     "results shall be cached for 5 minutes.", ["compound", "implementation-detail"],
     "names technologies; search + caching"),
    ("If possible, the export should be quick and include all relevant fields.",
     ["escape-clause", "vague-term"], "'if possible', 'quick', 'relevant'"),
    ("The system shall lock an account for 15 minutes after 5 consecutive failed login "
     "attempts.", [], "actor, measurable rule"),
]


def req_tasks() -> list[dict]:
    defs = "\n".join(f"- {k}: {v}" for k, v in REQ_LABELS.items())
    tasks = []
    for i, (text, labels, why) in enumerate(REQS, 1):
        prompt = (
            "Review this software requirement for quality defects. Use only these labels:\n"
            f"{defs}\n\nIf the requirement has none of these defects, return an empty list.\n\n"
            f"Requirement: \"{text}\"\n\n"
            'Answer with JSON only: {"issues": ["label", ...]}'
        )
        tasks.append({"id": f"req-{i:03d}", "category": "requirements", "kind": "labels",
                      "title": text if len(text) <= 60 else text[:57].rstrip() + "...",
                      "prompt": prompt, "gold": {"labels": sorted(labels), "why": why},
                      "labels": list(REQ_LABELS)})
    return tasks


def build() -> list[dict]:
    rng = random.Random(32)  # tool 32
    return (prd_tasks(rng) + prio_tasks(rng) + synth_tasks(rng) + metric_tasks(rng)
            + req_tasks())


def main() -> None:
    tasks = build()
    OUT.parent.mkdir(parents=True, exist_ok=True)
    with OUT.open("w", encoding="utf-8", newline="\n") as fh:
        for t in tasks:
            fh.write(json.dumps(t, ensure_ascii=False, sort_keys=True) + "\n")
    print(f"wrote {len(tasks)} tasks to {OUT}")


if __name__ == "__main__":
    main()
