
# AE Competitive Intelligence Agent

A Python-based workflow that collects marketing analytics and CPG industry news, analyzes signals using Anthropic Claude, and generates a structured weekly competitive intelligence briefing in HTML.
This project demonstrates how LLMs can be used to turn unstructured market signals into actionable, executive-ready insights.


## What it does

- Collects articles from RSS feeds and NewsAPI
- Filters articles for marketing analytics, MMM, retail media, CPG, and competitor keywords
- Stores article signals in a local SQLite database
- Uses Anthropic Claude to classify, score, summarize, and interpret each signal
- Produces a weekly styled HTML competitive intelligence briefing
- Tracks which signals have already been featured to avoid repeat reporting


## Tech used

- Python
- SQLite
- Anthropic Claude API
- NewsAPI
- RSS feeds
- HTML/CSS
- Environment variables

## Project structure

```text
ae-comp-intel/
ingest.py
analyze.py
generate_report.py
setup_database.py
run_agent.py
requirements.txt
.env.example
.gitignore
README.md
output/                # generated reports, not committed
```

## Requirements

- Python 3.10+
- NewsAPI key
- Anthropic API key


## Setup

Clone the repository and move into the project folder.
1. Install dependencies
Open a terminal in the project folder and run:
python -m pip install -r requirements.txt
---
2. Set up environment variables
Create a `.env` file in the root directory:
NEWS_API_KEY=your_newsapi_key_here  
ANTHROPIC_API_KEY=your_anthropic_api_key_here
Use `.env.example` as a template.
Do NOT commit your `.env` file to GitHub.


## How to run

Run the full weekly workflow:

```bash
python run_agent.py --weekly
```
This runs the scripts in order:
1. setup_database.py` creates the local SQLite database if it does not already exist.
2. ingest.py` collects articles from RSS feeds and NewsAPI.
3. analyze.py` uses Claude to classify, score, and summarize competitive intelligence signals.
4. generate_report.py` creates the final HTML briefing.
---
Run individual steps
python run_agent.py --setup  
python run_agent.py --ingest  
python run_agent.py --analyze  
python run_agent.py --report
---


## Output

Reports are saved in the /output folder:
output/competitive_intel_report_YYYY_MM_DD.html
Open the file in a browser to view the briefing.


## Security notes

API keys are stored locally in `.env` and are not included in this repository.
The `.env.example` file is included only as a template.
Recommended `.gitignore` entries:
.env  
competitive_intel.db  
output/  
*.html  
pycache/  
*.pyc


## Current limitations

- The workflow depends on NewsAPI and RSS feed availability.
- Claude outputs are controlled through structured prompts, but generated text should still be reviewed before being shared broadly.
- The keyword list and competitor list are editable directly in `ingest.py` and `analyze.py`.


## Example use case

A team wants a weekly view of relevant competitive and market signals across:
- Marketing Mix Modeling
- Retail media
- CPG analytics
- Measurement and attribution
- Competitor announcements
- Consulting and research firm thought leadership
This tool automates the first draft of that briefing.


## Future improvements

- Add scheduling through Windows Task Scheduler or cron
- Add client-specific keyword sets
- Add CSV export of scored signals
- Add PowerPoint or PDF output
- Add a lightweight web dashboard

## Why this project matters

Competitive intelligence is often manual, inconsistent, and time-consuming. This project demonstrates the ability to combine Python, APIs, RSS feeds, local data storage, LLM-based analysis, and HTML report generation into a useful and repeatable business workflow.


## License
Personal / portfolio project.

