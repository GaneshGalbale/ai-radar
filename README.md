# AI Radar

**AI Radar is an AI-powered tool that collects important updates from the AI industry and turns them into concise, easy-to-read newsletters.**

[Watch Demo Video](https://drive.google.com/file/d/1I8C7AnMUiGxkN8jf84BPMtkO24odVGk6/view?usp=sharing)

## What Does It Do?

AI Radar keeps track of the latest developments in the AI ecosystem so you don't have to follow multiple websites and news sources manually.

It:

- Collects AI news and updates from RSS feeds and websites.
- Organizes updates into relevant categories.
- Removes duplicate news.
- Identifies the most important developments.
- Uses AI to summarize news and explain why it matters.
- Generates concise newsletters.
- Delivers newsletters directly to subscribers through email.

## Categories Covered

AI Radar tracks updates across eight categories:

- AI Models and LLMs
- AI Agents and Chatbots
- RAG and AI Infrastructure
- Video Generation
- Image Generation
- Open Source AI
- AI Industry News
- Generative Engine Optimization (GEO)

## What Does the Newsletter Include?

Each newsletter provides:

- **Key Developments:** Important AI announcements and updates.
- **What Happened:** A simple explanation of the development.
- **Why It Matters:** Its potential impact on the AI industry.
- **Key Takeaway:** The main insight worth remembering.

The goal is to help readers stay informed about the AI ecosystem without spending hours browsing multiple sources.

## Features

- Automated collection of AI news.
- Duplicate news detection.
- Categorization of updates.
- AI-powered news summarization.
- Identification of important industry developments.
- Email newsletter delivery.
- Detailed briefs, slide-ready reports, and one-page summaries.

## Tech Stack

- **Language:** Python
- **AI Models:** Anthropic Claude / OpenAI GPT
- **Web Scraping:** ScrapeGraphAI, Mistral
- **Data Sources:** RSS Feeds and Websites
- **Database:** SQLite

## Getting Started

### 1. Clone the Repository

```bash
git clone https://github.com/you/ai-radar.git
cd ai-radar
```

### 2. Create a Virtual Environment

```bash
python -m venv venv
source venv/bin/activate
```

### 3. Install Dependencies

```bash
pip install -r requirements.txt
playwright install chromium
```

### 4. Configure API Keys

Create a `.env` file using `.env.example` and add your API keys:

```env
ANTHROPIC_API_KEY=your_api_key
MISTRAL_API_KEY=your_api_key
```

### 5. Run AI Radar

```bash
python main.py
```

Generated reports are saved in the `outputs/` folder.

## Future Improvements

- Slack and Notion integration.
- Web dashboard to explore previous newsletters.
- User feedback to improve news relevance.
- Support for more news sources and languages.

## License

MIT License.
