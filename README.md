# 🤖 AI Radar

**A production-style Python pipeline that collects high-signal AI updates and generates a ready brief twice a week.**

[📺 Watch the Demo Video](https://drive.google.com/file/d/1I8C7AnMUiGxkN8jf84BPMtkO24odVGk6/view?usp=sharing)

AI Radar monitors the AI ecosystem across 8 categories, deduplicates and scores every update, then uses an LLM to synthesize only the most relevant items into a clean, opinionated brief — readable in under 5 minutes.

---

## What It Does

```
RSS Feeds ──┐
            ├──▶ Normalize ──▶ Dedup ──▶ Categorize ──▶ Score ──▶ Summarize ──▶ Brief
Webpages ───┘
```

1. **Collects** from RSS feeds (feedparser) and webpages (ScrapeGraphAI + Mistral)
2. **Normalizes** everything into a unified schema
3. **Deduplicates** using URL match, title match, and fuzzy similarity
4. **Categorizes** using keyword rules with source-level defaults
5. **Scores** each item 0–10 across novelty, strategy, business relevance, and source credibility
6. **Summarizes** only the top items via LLM — batched to minimize cost
7. **Generates** a brief in Markdown (+ slide deck + one-page radar)

---

## Output Example

```markdown
# 🤖 AI Radar — Brief
Date: March 07, 2025 | Coverage: Last 4 days

## 📡 This Week's Signal
> The competitive moat is shifting from raw model quality to workflow integration —
> capabilities are commoditizing faster than most professionals anticipated.

### 🧠 AI Models / LLMs
*Frontier model capabilities keep compressing into cheaper tiers.*

#### [Anthropic releases Claude X with extended context]
**What Happened:** Anthropic launched a new Claude model with 500K token context
and improved reasoning benchmarks, available immediately via API.

**Why It Matters:** Extended context at this price point changes what's possible
for document-heavy workflows without fine-tuning.

**Takeaway:** Re-evaluate any pipeline that currently chunks documents
— you may be adding complexity that's no longer necessary.
```

---

## Tracked Categories

| Category | Coverage |
|---|---|
| 🧠 AI Models / LLMs | Claude, GPT, Gemini, Mistral, Llama, research papers |
| 🤖 AI Agents / Chatbots | Agentic workflows, tool use, multi-agent systems |
| 🏗 RAG / Infrastructure | Vector DBs, retrieval, embeddings, MLOps |
| 🎬 Video Generation | Runway, Pika, Sora, text-to-video |
| 🖼 Image Generation | Stable Diffusion, Midjourney, DALL-E, Flux |
| 🔓 Open Source AI | HuggingFace releases, open weights, community models |
| 💼 AI Industry News | Funding, launches, acquisitions, partnerships |
| 🔍 GEO | Generative Engine Optimization (configurable) |

---

## Project Structure

```
ai_radar/
├── config/
│   └── sources.yaml          # Source registry (RSS + webpage sources)
│
├── collectors/
│   ├── rss_collector.py      # feedparser-based RSS fetching
│   └── webpage_collector.py  # ScrapeGraphAI + Mistral scraping
│
├── processing/
│   ├── normalizer.py         # Raw dict → NormalizedItem
│   ├── deduplicator.py       # URL + title + fuzzy dedup
│   ├── categorizer.py        # Keyword-based categorization + tags
│   └── scorer.py             # Rule-based 0–10 scoring
│
├── summarization/
│   ├── summarizer.py         # Batched LLM summarization
│   └── trend_analyzer.py     # Macro trend synthesis via LLM
│
├── reporting/
│   ├── brief.py              # Full brief (Markdown)
│   ├── slide_formatter.py    # Slide-ready format
│   └── radar_formatter.py    # One-page compact radar
│
├── storage/
│   ├── models.py             # Pydantic schemas (NormalizedItem, ScoredItem, etc.)
│   └── database.py           # SQLite persistence layer
│
├── utils/
│   ├── logger.py             # Colored console + file logging
│   └── helpers.py            # Date parsing, retry decorator, config loader
│
├── outputs/                  # Generated briefs, DB, logs (auto-created)
├── main.py                   # Pipeline entry point + CLI
├── requirements.txt
├── .env.example
└── README.md
```

---

## Setup

### 1. Clone and create a virtual environment

```bash
git clone https://github.com/you/ai-radar.git
cd ai-radar
python -m venv venv
source venv/bin/activate    # Windows: venv\Scripts\activate
```

### 2. Install dependencies

```bash
pip install -r requirements.txt
```

### 3. Install Playwright (required by ScrapeGraphAI)

```bash
playwright install chromium
```

### 4. Configure environment variables

```bash
cp .env.example .env
```

Edit `.env` and add your keys:

| Variable | Required | Description |
|---|---|---|
| `ANTHROPIC_API_KEY` | Yes (default) | For LLM summarization |
| `MISTRAL_API_KEY` | Yes | For ScrapeGraphAI webpage scraping (free tier at console.mistral.ai) |
| `LLM_PROVIDER` | No | `anthropic` (default) or `openai` |
| `OPENAI_API_KEY` | If using OpenAI | Alternative summarization LLM |

### 5. Configure sources (optional)

Edit `config/sources.yaml` to enable/disable sources or add new ones:

```yaml
- source_name: "My Custom Source"
  source_type: rss           # or "webpage"
  url: "https://example.com/feed.xml"
  default_category: "AI Industry News"
  enabled: true
  extraction_hint: null      # Optional custom prompt for webpage sources
```

---

## Running

### Standard run (brief, last 4 days)

```bash
python main.py
```

### Look back further

```bash
python main.py --days 7
```

### Generate all output formats

```bash
python main.py --mode all
```

### Slide deck only

```bash
python main.py --mode slide
```

### One-page radar only

```bash
python main.py --mode radar
```

### Dry run — fetch and score without LLM calls

```bash
python main.py --dry-run
```
Use this to test your source setup and see what would be scored before spending LLM tokens.

### RSS sources only

```bash
python main.py --sources rss
```

### Webpage sources only

```bash
python main.py --sources web
```

### Adjust scoring threshold

```bash
python main.py --min-score 6.0 --top-n 8
```

### Debug mode (verbose logging)

```bash
python main.py --verbose
```

### Full example

```bash
python main.py --days 4 --mode all --min-score 5.5 --top-n 10
```

---

## Output Files

All outputs are saved to `outputs/`:

| File | Description |
|---|---|
| `brief_YYYYMMDD_HHMMSS_run_id.md` | Full brief |
| `slide_deck_YYYYMMDD_HHMMSS_run_id.md` | Slide-ready format |
| `radar_onepage_YYYYMMDD_HHMMSS_run_id.md` | One-page compact radar |
| `ai_radar.db` | SQLite database (all items, runs, logs) |
| `ai_radar.log` | Full pipeline log |

---

## Data Models

### NormalizedItem (core schema)
```python
{
  "source_name": "Anthropic News",
  "source_type": "rss",
  "source_url": "https://anthropic.com/rss.xml",
  "article_url": "https://anthropic.com/news/...",
  "title": "Claude releases new model",
  "published_at": "2025-03-05T14:00:00+00:00",   # ISO 8601
  "raw_summary": "...",
  "raw_content": null,
  "category": "AI Models / LLMs",
  "tags": ["llm", "foundation-model"],
  "fetched_at": "2025-03-07T08:00:00",
  "hash_id": "a3f9b2c1d4e5"
}
```

### ScoredItem — adds scoring fields
```python
{
  "novelty_score": 8.5,
  "strategic_score": 9.0,
  "business_score": 7.5,
  "credibility_score": 10.0,
  "total_score": 8.8,
  "score_reason": "Standard scoring"
}
```

### SummarizedItem — adds LLM output
```python
{
  "brief_title": "Anthropic launches Claude with 500K context",
  "what_happened": "...",
  "why_it_matters": "...",
  "takeaway": "...",
  "summarized": true
}
```

---

## Scoring Logic

Each item is scored across four dimensions (0–10):

| Dimension | Weight | What it measures |
|---|---|---|
| Novelty | 30% | Is this a genuine new development? |
| Strategic | 35% | Does this affect the competitive landscape? |
| Business | 25% | Is there direct business relevance? |
| Credibility | 10% | How authoritative is the source? |

**Score interpretation:**
- 8–10: Top brief item (flagship launch, major model release, significant funding)
- 5–8: Brief candidate (notable feature, solid research, relevant product update)
- 3–5: Watchlist (worth monitoring, may become significant)
- 0–3: Filtered out (tutorials, listicles, repeated news)

---

## Deduplication

Three-stage dedup in order:

1. **Cross-run hash dedup** — Items already in the DB from recent runs are skipped
2. **Exact URL match** — Duplicate URLs within the current run are removed
3. **Fuzzy title match** — Titles with ≥88% similarity are treated as duplicates (uses rapidfuzz, falls back to difflib)

Disable fuzzy matching with `--no-fuzzy` if you want stricter dedup.

---

## Adding New Sources

### RSS Source
```yaml
- source_name: "New Source Name"
  source_type: rss
  url: "https://example.com/feed.xml"
  default_category: "AI Industry News"
  enabled: true
  extraction_hint: null
```

### Webpage Source
```yaml
- source_name: "New Blog"
  source_type: webpage
  url: "https://example.com/blog"
  default_category: "AI Agents / Chatbots"
  enabled: true
  extraction_hint: >
    Extract the latest blog post titles and summaries.
    Focus on product announcements and technical releases.
    Ignore navigation, footer, and promotional content.
    Return: title, date, url, summary per item.
```

The `extraction_hint` is passed directly to SmartScraperGraph as the prompt — tailor it per source for better extraction accuracy.

---

## Scheduling (Twice a Week)

The pipeline is designed to be triggered externally. Do not hardcode scheduling into the code.

### Cron (Linux/macOS)
```bash
# Run every Monday and Thursday at 8am
0 8 * * 1,4 cd /path/to/ai-radar && /path/to/venv/bin/python main.py --mode all
```

### GitHub Actions
```yaml
# .github/workflows/radar.yml
name: AI Radar
on:
  schedule:
    - cron: "0 8 * * 1"   # Monday
    - cron: "0 8 * * 4"   # Thursday
  workflow_dispatch:        # Manual trigger

jobs:
  run:
    runs-on: ubuntu-latest
    steps:
      - uses: actions/checkout@v4
      - uses: actions/setup-python@v5
        with:
          python-version: "3.11"
      - run: pip install -r requirements.txt
      - run: playwright install chromium
      - run: python main.py --mode all
        env:
          ANTHROPIC_API_KEY: ${{ secrets.ANTHROPIC_API_KEY }}
          MISTRAL_API_KEY: ${{ secrets.MISTRAL_API_KEY }}
      - uses: actions/upload-artifact@v4
        with:
          name: ai-radar-brief
          path: outputs/*.md
```

---

## LLM Cost Estimate

| Run frequency | Items summarized | Anthropic (claude-sonnet-4-5) | OpenAI (gpt-4o-mini) |
|---|---|---|---|
| Twice a week | ~15 items | ~$0.05–0.15/run | ~$0.01–0.05/run |
| Daily | ~15 items | ~$0.35–1.05/week | ~$0.07–0.35/week |

Mistral (for scraping) is **free tier** — well within limits for 6 webpage sources twice a week.

---

## Troubleshooting

**`MISTRAL_API_KEY not set`**
→ Add `MISTRAL_API_KEY=...` to your `.env` file. Get a free key at [console.mistral.ai](https://console.mistral.ai/).

**Playwright not found**
→ Run `playwright install chromium` after `pip install -r requirements.txt`.

**Source returns 0 items**
→ Use `--dry-run --verbose` to see what each source is returning. The source may have changed its feed URL or HTML structure.

**Fuzzy dedup is too aggressive**
→ Run with `--no-fuzzy` to disable fuzzy title matching.

**LLM JSON parsing fails**
→ The LLM occasionally returns malformed JSON. The pipeline falls back gracefully — those items pass through without summaries and appear in the DB but not the brief.

**Rate limit from Mistral**
→ Increase `SCRAPE_DELAY_SECONDS=3` or `4` in your `.env`.

---

## Future Improvements

| Priority | Improvement |
|---|---|
| High | Email delivery of the brief (SendGrid / Resend) |
| High | LLM-based categorization as a fallback to keyword rules |
| Medium | Semantic dedup using embedding similarity |
| Medium | ScrapeGraphAI upgrade for JS-heavy pages (Playwright mode) |
| Medium | Slack / Notion integration for automatic posting |
| Low | Web dashboard for browsing past briefs |
| Low | Feedback loop — mark items as useful/not useful to improve scoring |
| Low | Multi-language source support |

---

## Tech Stack

| Component | Library |
|---|---|
| RSS parsing | feedparser |
| Webpage extraction | ScrapeGraphAI (SmartScraperGraph) + Mistral |
| Data validation | Pydantic v2 |
| Fuzzy dedup | rapidfuzz (falls back to difflib) |
| LLM summarization | Anthropic Claude / OpenAI GPT |
| Storage | SQLite (via sqlite3) |
| Config | PyYAML |
| Env management | python-dotenv |

---

## License

MIT — use freely, extend as needed.

---

*Built to give professionals a weekly intelligence edge on the AI ecosystem — signal only, no noise.*
