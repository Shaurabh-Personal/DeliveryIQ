# Security

DeliveryIQ is an experimental portfolio project. It runs on your own computer, listens on `127.0.0.1` only, and is not designed to be exposed to a network or used with confidential data.

## What to know before using it

- **Keys.** API keys are read from a `.env` file that git ignores. Never commit one. `.env.example` shows the format without values.
- **What leaves your computer.** Nothing, unless you pass `--ai`. With `--ai`, your input and the passages found are sent to the provider you choose. Free tiers may use that content to improve their products. Use the sample project only.
- **Access control is a demonstration.** The role (team member or project manager) is picked from a menu. A real deployment would take it from the signed-in user. Do not rely on it to protect real information.
- **Local files.** The app writes a usage log to `app/data/`, which git ignores, because it holds the questions asked.

## Reporting a problem

If you find a security problem, please email shaurabh.0805@gmail.com instead of opening a public issue. I will reply as soon as I can. There is no bounty.
