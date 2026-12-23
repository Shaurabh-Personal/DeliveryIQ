# Demonstration script: 90 seconds

For the owner to record, in their own voice, with the app running locally (`python app/deliveryiq.py`). Use the sample project only. Say only what is on screen; do not quote a figure that the screen does not show.

| Time | Screen | Say |
|---|---|---|
| 0 to 10 s | Website home page | "Project managers spend hours a week assembling status, risk and impact views by hand. DeliveryIQ is my experiment in how far AI can help, and how you decide whether to trust it." |
| 10 to 25 s | App, Dashboard | "This is one invented project. Schedule and cost performance, who is overloaded, what is blocked. Every figure links to the report that calculated it. The arithmetic is done by code, never by a model." |
| 25 to 40 s | Reports, Status report | "Here is the weekly stakeholder report, generated from the project's own data. I review it; I do not retype it." |
| 40 to 55 s | Ask: "Why was the pilot reduced from five sites to two?" | "I can ask the project's documents a question. It answers from the documents and shows the passages it used." |
| 55 to 65 s | Ask: "Which cloud provider hosts the production servers?" then the day-rate question as a team member | "When the documents do not cover a question, it says so. And a team member cannot see the rate card, which is restricted." |
| 65 to 80 s | Incident review, then Evaluation | "I switched one access control off on purpose. Restricted content appeared in 16 of 80 test questions, and the release gate blocked the build. I added two more controls and re-ran the same test: zero." |
| 80 to 90 s | Release readiness review | "Today the gate says this assistant is not approved, and this page lists exactly why. Deciding that, and being able to show the evidence, is the part of the job I care most about." |

## Before recording

- Run both test suites and `python app/evidence.py`, so the pages match the evidence.
- If model evaluations exist by then, replace the last line with the real result. Do not describe a result that is not on the screen.
- Keep the browser window on the sample project. No real project data, no keys, no `.env` on screen.

## After recording

Set `DEMO_VIDEO` in `website/build.py` to the video's address and rebuild. The home page then shows "Watch the 90-second demo".
