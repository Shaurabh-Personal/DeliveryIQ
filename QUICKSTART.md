# Quick start: five minutes

You need Python 3.9 or later. Nothing else is installed, and no API key is needed.

```
git clone https://github.com/Shaurabh-Personal/DeliveryIQ.git
cd DeliveryIQ
python tools/run_demo.py
python app/deliveryiq.py
```

On macOS or Linux, type `python3` in place of `python`. The last command opens `http://127.0.0.1:8765` in your browser. Press Ctrl+C in the terminal to stop it.

Everything you see is an invented sample project. Nothing is sent anywhere.

## A five-minute walkthrough

1. **Dashboard.** Project health on one screen. Click any figure to open the report that calculated it.
2. **Reports, then "Weekly brief".** The control room pulls the tools into one page.
3. **Reports, then "Scope change".** A late change request with four options and a recommendation.
4. **Ask.** Type: `Why was the pilot reduced from five sites to two?` You get the passages that answer it, with their sources.
5. **Ask again**, as a team member: `What is the day rate for an AI engineer?` It declines, because the rate card is restricted. Switch the simulated role to project manager and ask again.
6. **Incident review.** What happened when one access control was switched off on purpose.
7. **Evaluation.** Every recorded evaluation run, including the two AI providers, and the release gate's verdict on each.

## Check it yourself

```
python -m unittest discover -s tools/tests
python -m unittest discover -s app/tests
```

## Optional: use a real AI model

The app works without one. To add written answers:

1. Copy `.env.example` to `.env` and put in a key for one provider.
2. Run `python tools/check_ai.py` to confirm it works.
3. Run `python app/deliveryiq.py --ai gemini` (or `--ai nvidia`).

Your `.env` is ignored by git. With `--ai`, what you type and the passages found are sent to that provider. Use the sample project only.

## Optional: the portfolio website

```
python website/build.py
```

Then open `docs/index.html`.
