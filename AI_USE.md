# AI tool disclosure

The syllabus asks us to list the AI tools we used. Each member adds their own rows.

| Member | Tool and model | Used for |
|---|---|---|
| David Reeves | Claude (Claude Fable 5.2), Claude app | Project plan, interface contract, project scaffold, sample data builder, GitHub issues and board, data pipeline and data report, LangGraph workflow and run command, strategy agent and its price check fix, daily progress checks and pull request reviews, upkeep of docs/eval_changelog.md, the script that recorded the demo clip and its on-screen captions, first drafts of David's slides, the architecture diagram (docs/architecture.drawio), the final README, the prompts page (docs/prompts.md), the clean-install check (docs/clean_install_check.md) |
| Narain | Claude (Claude Opus 5.5), Claude app | Pricing model, baselines and temporal backtest (models/), pricing agent (src/agents/pricing.py), pricing tests, held-out backtest, weekend adjustment and nightly rate table (models/weekend.py) |
| Kezia Mally Puteri | OpenAI ChatGPT (GPT-6) | Investment and compliance agent (src/agents/investment.py), Streamlit dashboard (app/dashboard.py), investment scenario calculations, compliance flags, supporting workflow functions, unit tests, and debugging assistance |
| Ji Won Park | ChatGPT (GPT-6 Astra) | Implemented the Market Intelligence agent, added calendar caching and market tests, and interpreted workflow validation results |
| Ziling Yan | Claude (Claude Opus 5.5), Claude app | Checker agent code and its tests, GitHub Actions test workflow, Dockerfile and .dockerignore, checker test set and its results, evaluation table, dashboard test, adversarial tests |
| Xinrui Xu | Codex (GPT-6) | AI-assisted review-module implementation, test execution, labeling guide and 200-review sample, scoring and run scripts, draft report and presentation materials. Prepared locally for Xinrui and David to review before publishing. |
| Xinrui Xu | Claude API (claude-haiku-5-5), through src/common/llm.py | Classifying real guest comments into the configured complaint categories and sentiment labels. 197 rows of the 200-review reference sheet reuse these API predictions as explicitly marked AI drafts. Codex supplied two further AI drafts. Xinrui Xu confirmed human review of all 200 rows on November 19–20, 2026. 199 are included and one is excluded; no independent human annotation is claimed. |
| Xinrui Xu | Codex (GPT-6) and the configured Claude API via src/common/llm.py | Investigated actual rejected review quotes for #31, added bounded correction and regression tests, and recorded unsuccessful and successful development replays. Six new metered correction calls on November 21; AI-assisted reference agreement metrics are unchanged. |
