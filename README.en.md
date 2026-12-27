# Jornal das Seis

[Português](README.md) · **English**

*"Jornal das Seis"* means *"The Six O'Clock Paper"*: a personal newspaper delivered every day by **6:00 AM (Brasília time)**, currently on Telegram. Public news and government decisions are summarized by an LLM, then assembled and sent by **GitHub Actions**, with no server of its own and **at zero cost**.

Portfolio project for an AI Engineer track. The goal is to learn cloud automation, responsible data collection, messaging API integration and evaluated LLM usage, recording every decision along the way.

> **Status:** finished and in daily use. Stages 0 to 9 are done; see the [progress](#progress) and the [lessons](#lessons).

> The code, commit history and detailed docs (`docs/`) are in Portuguese; commit messages are in English.

## Edition sections
1. AI news
2. AI models: launches and changes to existing models, across companies (title and link only)
3. Computers
4. Technology
5. Business: startups and companies
6. Brazil: federal government and Congress decisions (laws, provisional measures, decrees, votes)
7. Justice: Supreme Court, Federal Police and court rulings
8. World: international news
9. São Paulo State: state government and legislative assembly (Alesp)
10. Cities: news and official acts from 5 cities chosen by the owner (the list is kept out of the repository)
11. Economy: Central Bank of Brazil indicators + news (the Ibovespa index comes from the market-close news story)
12. Culture: film, streaming, music and books
13. Deals: only promotions valid in Brazil (price in R$ or a store that sells here), headline and link only. A deal on the Nintendo Switch 2 console becomes an alert at the top of the edition
14. Football: yesterday's results and today's fixtures from 10 competitions on the football-data.org free plan, with "where to watch" links (ge schedule and Cazé TV live streams) on match days

On Sundays, **The week** arrives as a separate message: one paragraph per area (Brazil, Justice, World, São Paulo State, Economy, Culture, AI), built from the daily summaries that already passed the faithfulness checks, with Gemini only picking the highlights among the news that may go through the LLM; the week's Computers, Technology and Business headlines; and the economy figures at the start and end of the week. The Cities section is left out.

## How it works
```
GitHub Actions (triggered at 05:50 by cron-job.org; GitHub cron as backup)
  → one collector per source (RSS and public APIs)
  → normalization (Pydantic) → deduplication against stored state
  → summary (Gemini Flash-Lite, free tier; no quota left → source excerpt)
  → assembly by section
  → delivered by 06:00: WhatsApp (CallMeBot, no quota since 25/11) → Telegram → e-mail
```
- **Summarizer** (`Resumidor`) and **Channel** (`Canal`) are interfaces (`typing.Protocol`); implementations are swappable and tested with fakes.
- Summaries may only use the source text, and the output is validated with Pydantic. A faithfulness test on a fixed sample of news is planned.
- Economic figures come only from the Central Bank of Brazil API.

### Diagram
```mermaid
flowchart TD
    A["cron-job.org 05:50<br/>(workflow_dispatch)"] --> W
    B["GitHub cron 06:00 and 06:20<br/>(backup)"] --> W
    W["GitHub Actions: edicao.yml"] --> T{"today's edition already sent?<br/>or a leftover run from yesterday?"}
    T -- yes --> FIM["nothing to do"]
    T -- no --> C["collectors: RSS, Central Bank,<br/>Senate, Hacker News, football-data.org APIs"]
    C --> D["deduplication against state<br/>(estado branch: hashes and dates only)"]
    D --> F["deal filter: Brazilian deals go to Deals,<br/>foreign ones are dropped"]
    F --> S["selection: 3 per section"]
    S --> G["Gemini Flash-Lite + faithfulness checks<br/>(failing summary falls back to the source excerpt)"]
    G --> M["assembly and message splitting"]
    M --> Z["WhatsApp (CallMeBot)"]
    Z -- "failure, 403, queue or no quota" --> TG["Telegram, full edition with a notice"]
    TG -- failure --> E["e-mail"]
    Z --> R["save state"]
    TG --> R
    E --> R
```

## Zero cost
No service requires a credit card, and each one was checked against its official documentation before being adopted.

| Service | Use | Why it is free |
|---|---|---|
| GitHub Actions | scheduling, CI | free quota; with no payment method on file, GitHub blocks usage when it runs out instead of charging |
| CallMeBot | WhatsApp | free API for personal use, only to your own number. The free quota is a total: it ran out on 25/11, and since then the API answers "Message not sent" and asks you to subscribe. Subscribing breaks the zero-cost rule, so the edition goes to Telegram |
| Telegram Bot API | delivery channel since 25/11 | free |
| cron-job.org | triggers the workflow at 05:50 | free, donation-funded, no card |
| Gemini API | summaries (Stage 6) | free tier; Google may use submitted content, so only public news is sent |
| football-data.org | football (Stage 4) | free plan ("Free Forever", 10 calls/min); 10 of the 12 free competitions are used |

## Privacy and secrets
- Keys, phone number and `chat_id` live in a local `.env` (template in [`.env.example`](.env.example)) and in GitHub secrets. They never enter the repository or the logs.
- Logs go through a filter that removes secrets, including URL-encoded forms that slip past GitHub's masking.
- Pre-commit hooks: **gitleaks** and a **personal data guard** that compares every commit against the real `.env` values. CI also runs gitleaks over the full history.

## Progress
- [x] **Stage 0: foundation.** uv, Ruff, network-free pytest, CI, `Canal` and `Resumidor` interfaces, first messages on WhatsApp and Telegram, personal data guard. In progress: a one-week test of CallMeBot limits ([protocol](docs/callmebot-teste.md), in Portuguese). First finding: a 1,000-character message arrived cut at character 767, despite HTTP 200.
- [x] **Stage 1: source survey.**
  - 31 candidates tested with a reproducible checker (`robots.txt` per RFC 9309, one request per source), with their terms of use read.
  - 8 sources excluded: by `robots.txt`, by terms that forbid scraping or AI use, or for lacking a feed.
  - Sources whose terms could not be found are included as headline + link only, never sent to the LLM.
  - Details in [`docs/fontes.md`](docs/fontes.md) (in Portuguese).
- [x] **Stage 2: technology and economy collectors.**
  - `Coletor` interface plus RSS/Atom, Hacker News (official API) and Central Bank (SGS) collectors, with per-source failure isolation.
  - Normalization: stable id without tracking parameters, HTML stripped, 36-hour window, duplicates removed.
  - "Headline-only" sources don't even store their content.
  - Tests use synthetic fixtures. The first real collection exposed two bugs (Selic rate with a future date, BBC tracking parameters), and both became tests.
  - `python -m jornal_das_seis coletar` shows a collection without sending anything.
- [x] **Stage 3: Brazil, São Paulo and city collectors.**
  - Official agencies (Agência Brasil, Chamber, Senate and São Paulo State) plus Senate votes through the new API (the old one was shut down in 2026).
  - Cities as **private sources**: their configuration lives outside the repository (a secret in Actions), public logs show only "city N", and the personal data guard blocks a city name in a commit.
  - Recorded limitations: no stable source for official gazettes, the state legislature only through the state news agency, and an unstable Chamber API.
- [x] **Stage 4: football for the 10 competitions.**
  - One request to football-data.org with the token in a header; yesterday's results and today's fixtures are decided by the Brasília date.
  - Scores only for finished matches (a missing score never becomes 0-0), and no football data goes through the LLM.
  - Testing against the real API revealed that `dateTo` is exclusive, so the first version would have missed late-night matches.
- [x] **Stage 5: deduplication, state and edition assembly.**
  - Deduplication by link or normalized headline against a 30-day state that stores only hashes and dates, never headlines.
  - 3 items per section, rotating across sources; WhatsApp formatting; messages of at most 700 characters, never splitting an item.
  - An `edicao` command and a `/edicao-teste` Claude Code command build today's edition locally without sending.
- [x] **Stage 6: Gemini summaries, faithfulness test and quota tracking.**
  - Free-tier Gemini Flash-Lite over plain HTTP (Interactions API), with structured output validated by Pydantic.
  - Local checks: every number and proper name in a summary must appear in the source; a failing summary falls back to the source excerpt. On the first real edition this caught a character the model had corrupted.
  - A short source subtitle (up to 150 characters, in Portuguese) is used as is, with no LLM call (D-048, Dec 22). A prompt asking for "one fact beyond the title" was tested and rejected in the faithfulness review.
  - Fixed sample: 10/10 on the checks; the reviewer subagent rated 9 ok and 1 mild overstatement ([report](docs/avaliacao.md), in Portuguese).
  - Quota exhaustion or errors never break the edition. Measured usage: ~1.3k input tokens per edition against a 500 requests/day quota.
  - Promotional posts are filtered out before selection.
- [x] **Stage 7: delivery with automatic fallback.**
  - WhatsApp → Telegram → e-mail (Gmail SMTP). On the first failure, the whole edition goes to the next channel with a notice.
  - Each channel gets the edition re-split to its own limit (700, 4,096, one message). On Telegram, formatting is converted to HTML.
  - State is saved only after a complete delivery; `enviar` only sends with `--confirmar`.
  - **The HTTP 403 mystery** ([log](docs/callmebot-teste.md), in Portuguese): from 12 to 18/11, WhatsApp refused one part of every edition, at any interval (10 s to 10 min). The rate-limit and daily-quota hypotheses failed one by one. Content probes (bisecting the refused text) found the cause: CallMeBot's security filter blocks `R$ (`, which was in the dollar line. The dollar is now written as `R$ 5,79`, the channel neutralizes `$ (`, replaces `'` and `"` (which CallMeBot deletes) with typographic ones, and a refused part is skipped without dropping the rest (D-036).
  - Result: on 18/11 the full edition (8 parts) arrived complete on WhatsApp, with no fallback. Measured size limit: 768 characters, cut even with HTTP 200.
- [x] **Stage 8: scheduled delivery and 14 days of measurements.**
  - `edicao.yml` workflow with state kept on the `estado` branch. GitHub's cron ran 2 to 11 hours late, so the main trigger became external (cron-job.org, at 05:50) and the cron stayed as a backup at 06:00 and 06:20.
  - CallMeBot's free quota ran out on 25/11, after which it answered HTTP 200 without delivering. The code now reads "Message not sent" in the response and sends the full edition to Telegram with a notice.
  - Deals section: promotions valid in Brazil stay, foreign ones are dropped. The filter was adjusted for each real case (Black Friday, Cyber Monday, "Best … deals").
  - Summaries: new checks for impossible spellings ("-ãncia") and decoding of HTML entities written by the model.
  - 14-day result ([measurements](docs/entrega-agendada.md), in Portuguese): 11 complete days before 06:00, 1 late (before the external trigger), 1 incomplete (CallMeBot quota) and 1 early (a backup run from the day before, now fixed). The external trigger started 0 minutes late on all 13 days.
- [x] **Stage 9: final documentation and publishing.**
  - Full diagram, lessons section and final READMEs.
  - Final history scan (personal data guard and gitleaks), with no findings.
  - Published from a new repository with the already-clean history. The original, with the old PRs, stayed private and archived (D-044).

## Lessons
- **HTTP 200 does not mean "delivered".** CallMeBot cut messages at 768 characters, queued parts (HTTP 210) and, out of quota, answered 200 without sending. Only reading the response body ("Message not sent") made it possible to fall back to Telegram (D-038, D-043).
- **A 403 can be about content, not volume.** CallMeBot's security filter blocked `R$ (` and `’Or (`. Probes that bisected the text found the cause after the rate-limit hypotheses failed (D-036, D-038).
- **Cloud scheduling runs late.** GitHub's cron ran up to 11 hours late and dropped runs. The external trigger started 0 minutes late on 13 days, and the cron became a backup guarded by "one edition per day" and "leftover from yesterday" checks (D-037, D-040, [measurements](docs/entrega-agendada.md), in Portuguese).
- **LLM output needs deterministic checks.** Numbers or names missing from the source, impossible spellings ("-ãncia"), HTML entities and empty summaries showed up in real editions. Cheap checks fall back to the source excerpt instead of publishing the error ([evaluation](docs/avaliacao.md), in Portuguese).
- **Heuristics grow with real cases.** The deal filter was adjusted for every headline that slipped through, and each real case became a test before the fix (D-042).

Decisions, with alternatives and trade-offs, are in [`docs/decisions.md`](docs/decisions.md) (in Portuguese).

## Run locally
Requires [uv](https://docs.astral.sh/uv/), which installs the project's Python 3.14.

```bash
uv sync                      # dependencies
uv run pytest                # tests (network blocked)
uv run ruff check .          # lint
uv run pre-commit install    # hooks (gitleaks + personal data guard + Ruff)
```

Real collection and today's edition, without sending anything:
```bash
uv run python -m jornal_das_seis coletar --secao ia
uv run python -m jornal_das_seis edicao
```
In Claude Code, `/edicao-teste` does the same and summarizes the result.

Test message (copy `.env.example` to `.env` and fill it in first):
```bash
uv run python -m jornal_das_seis enviar-teste --canal console
uv run python -m jornal_das_seis enviar-teste --canal whatsapp --tamanho 500
```

## Stack
Python 3.14 · uv · httpx · Pydantic / pydantic-settings · pytest · Ruff · pre-commit · gitleaks · GitHub Actions

## Built with Claude Code
Developed with [Claude Code](https://claude.com/claude-code) in learning mode: plan before code, recorded decisions, and every commit reviewed and approved by the author.

## License
[MIT](LICENSE)
