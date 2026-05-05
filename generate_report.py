import sqlite3
import anthropic
from datetime import datetime, timedelta
import os
from dotenv import load_dotenv

load_dotenv()

ANTHROPIC_API_KEY = os.getenv("ANTHROPIC_API_KEY")
OUTPUT_DIR = "output"

if not ANTHROPIC_API_KEY:
    raise ValueError("Missing ANTHROPIC_API_KEY. Add it to your .env file.")

client = anthropic.Anthropic(api_key=ANTHROPIC_API_KEY)

REPORT_PROMPT = """You are preparing a weekly intelligence briefing for senior client engagement leaders at a marketing analytics firm that provides MMM, price elasticity, and synthetic audience testing to CPG brands globally.

Your role is trusted thought leadership partner to your clients — not a sales alert system. This report helps your team stay informed so they can have smarter, more valuable conversations with clients and prospects. The tone is calm, informed, and advisory. You are helping clients navigate complexity, not alarming them.

STRATEGIC FRAMING:
When platforms like Google, Meta, or retail media networks launch new attribution or measurement tools, this is not a threat — it is complexity that creates value for independent MMM. More measurement signals mean more reconciliation work, more questions from clients, and more opportunity to be the trusted independent voice. Frame everything through the lens of: how does this affect our clients' businesses, what questions will they have, and how can we help them think about it?

Here are this week's scored competitive signals:

{signals}

Write the briefing following these rules exactly:

OPENING LINE (no section header):
Write exactly: "This week we found [X] signals worth your attention." where X is the total number of signals above threshold.

SECTION: SIGNALS BY CATEGORY
Group signals into these categories (only include a category if signals exist for it):

Platforms & Tech
(Google, Meta, Amazon, CTV platforms, ad tech)

Competitor Intelligence
(Analytic Partners, Fractal, NielsenIQ, Circana, Kantar, Ipsos, direct MMM competitors)

Consulting & Research
(McKinsey, Bain, BCG, Deloitte, PwC, Forrester, Gartner, HBR, academic research)

CPG Industry News
(pricing trends, retail dynamics, consumer behavior, market research affecting CPG brands)

Brand Signals
(specific brand moves, CMO decisions, marketing strategy changes at major brands)

For each signal within a category:
- Number it sequentially across the whole report (1, 2, 3... not restarting per category)
- Bold the company or brand name
- One sentence: what happened
- One sentence: what it means for the marketing analytics landscape
- Score and hyperlinked source on same line

SECTION: WHAT THIS MEANS FOR YOUR CLIENTS
This section replaces both "Opportunities & Risks" and "Sales Talking Points."
Tone: calm, collegial, advisory. You are a knowledgeable colleague helping the team prepare for client conversations.

Write two subsections:

Client Questions & How We'd Respond:
3-4 questions a CMO or VP of Marketing at a CPG brand would genuinely be asking after seeing this week's news. For each question, immediately follow it with our response. Use this format for each pair:

Q: [question written as the client would ask it, in first person]
A: [one concise, genuinely helpful response that positions us as the informed, balanced advisor — not a sales pitch]

Where We Can Help:
2-3 specific ways our capabilities (MMM, price elasticity, synthetic audience testing) are directly relevant to what clients are navigating this week. Framed as help, not a sales opportunity. One sentence each.

CRITICAL RULES:
- Each insight appears exactly once
- No repeated points across sections
- Hyperlink all URLs: <a href="URL">Source Name</a>
- No threat language, no urgency theater, no ALL CAPS emphasis
- No generic consulting phrases
- Every point answers: how does this help our clients be better at their jobs?
- Use clear professional American English only"""

def get_week_range():
    today = datetime.now()
    days_since_monday = today.weekday()
    monday = today - timedelta(days=days_since_monday)
    friday = monday + timedelta(days=4)
    start = monday.strftime("%a %B %d")
    end = friday.strftime("%a %B %d, %Y")
    return f"{start} - {end}"

def get_weekly_signals():
    conn = sqlite3.connect('competitive_intel.db')
    c = conn.cursor()
    c.execute("""
        SELECT title, url, source, weighted_score, priority,
               summary, so_what, company, category
        FROM signals
        WHERE weighted_score >= 10
        AND priority != 'Ignore'
        AND (featured IS NULL OR featured = 0)
        ORDER BY weighted_score DESC
    """)
    signals = c.fetchall()
    conn.close()
    return signals

def mark_signals_as_featured(signals):
    conn = sqlite3.connect('competitive_intel.db')
    c = conn.cursor()
    for s in signals:
        url = s[1]
        c.execute("UPDATE signals SET featured = 1 WHERE url = ?", (url,))
    conn.commit()
    conn.close()
    print(f"Marked {len(signals)} signals as featured.")

def format_signals_for_prompt(signals):
    if not signals:
        return "No signals above threshold this week."
    formatted = []
    for i, s in enumerate(signals, 1):
        title, url, source, score, priority, summary, so_what, company, category = s
        formatted.append(f"""
SIGNAL {i}:
Title: {title}
Company: {company}
Category: {category}
Score: {score}/20
Priority: {priority}
Source URL: {url}
Source Name: {source}
Summary: {summary}
So What: {so_what}
""")
    return "\n---\n".join(formatted)

def build_html(content, week_range, signal_count):
    html = f"""<!DOCTYPE html>
<html lang="en">
<head>
<meta charset="UTF-8">
<meta name="viewport" content="width=device-width, initial-scale=1.0">
<title>Competitive Intelligence Report</title>
<style>
  body {{
    font-family: Aptos, Arial, sans-serif;
    max-width: 900px;
    margin: 0 auto;
    padding: 0 0 60px 0;
    color: #222;
    line-height: 1.6;
    background: #f5f5f3;
  }}
  .header-bar {{
    background: #1a1a2e;
    color: white;
    padding: 28px 48px;
    margin-bottom: 32px;
  }}
  .header-bar h1 {{
    color: white;
    margin: 0 0 6px 0;
    font-size: 24px;
    font-weight: 600;
    font-family: Aptos, Arial, sans-serif;
  }}
  .header-bar .week {{
    color: #aaaaaa;
    font-size: 14px;
  }}
  .opening {{
    background: white;
    border-radius: 8px;
    padding: 20px 32px;
    margin: 0 48px 20px 48px;
    border: 1px solid #e8e8e4;
    font-size: 16px;
    color: #1a1a2e;
    font-weight: 500;
  }}
  .content {{
    padding: 0 48px;
  }}
  .section {{
    background: white;
    border-radius: 8px;
    padding: 28px 32px;
    margin-bottom: 20px;
    border: 1px solid #e8e8e4;
  }}
  .section-title {{
    font-size: 13px;
    font-weight: 700;
    text-transform: uppercase;
    letter-spacing: 0.08em;
    color: #e63946;
    margin: 0 0 20px 0;
    padding-bottom: 10px;
    border-bottom: 1px solid #f0f0ec;
  }}
  .category-title {{
    font-size: 14px;
    font-weight: 700;
    color: #1a1a2e;
    margin: 24px 0 12px 0;
    padding: 6px 12px;
    background: #f0f0ec;
    border-radius: 4px;
    display: inline-block;
  }}
  .signal-card {{
    border-left: 3px solid #e8e8e4;
    padding: 10px 16px;
    margin: 12px 0;
    background: #fafaf8;
    border-radius: 0 6px 6px 0;
  }}
  .signal-card:hover {{
    border-left-color: #e63946;
  }}
  .signal-number {{
    display: inline-block;
    background: #1a1a2e;
    color: white;
    font-size: 11px;
    font-weight: 700;
    width: 20px;
    height: 20px;
    line-height: 20px;
    text-align: center;
    border-radius: 50%;
    margin-right: 8px;
  }}
  .signal-title {{
    font-weight: 600;
    font-size: 15px;
    color: #1a1a2e;
    display: inline;
  }}
  .signal-body {{
    font-size: 14px;
    color: #444;
    margin: 6px 0 4px 28px;
  }}
  .signal-meta {{
    font-size: 12px;
    color: #999;
    margin-left: 28px;
  }}
  .score-badge {{
    display: inline-block;
    font-size: 11px;
    font-weight: 600;
    padding: 2px 8px;
    border-radius: 10px;
    margin-right: 6px;
  }}
  .score-high {{
    background: #fff0f0;
    color: #c1121f;
  }}
  .score-mid {{
    background: #f0f0f8;
    color: #1a1a2e;
  }}
  h3 {{
    font-size: 15px;
    color: #1a1a2e;
    margin: 24px 0 10px 0;
    font-weight: 600;
    border-bottom: 1px solid #f0f0ec;
    padding-bottom: 6px;
  }}
  p {{
    margin: 8px 0;
    font-size: 15px;
    color: #333;
  }}
  ul {{
    margin: 8px 0;
    padding-left: 20px;
  }}
  li {{
    margin: 10px 0;
    font-size: 15px;
    color: #333;
  }}
  .pull-quote {{
    border-left: 4px solid #e63946;
    padding: 14px 20px;
    margin: 20px 0 8px 0;
    background: #fff8f8;
    border-radius: 0 8px 8px 0;
    font-size: 15px;
    font-style: italic;
    color: #1a1a2e;
  }}
  a {{
    color: #e63946;
    text-decoration: none;
  }}
  a:hover {{
    text-decoration: underline;
  }}
  hr {{
    border: none;
    border-top: 1px solid #f0f0ec;
    margin: 20px 0;
  }}
</style>
</head>
<body>
<div class="header-bar">
  <h1>Competitive Intelligence Briefing</h1>
  <div class="week">Week of {week_range} &nbsp;|&nbsp; {signal_count} signals</div>
</div>
{content}
</body>
</html>"""
    return html

def markdown_to_html(text):
    lines = text.split('\n')
    html_lines = []
    in_ul = False
    in_section = False
    in_opening = False
    first_line = True
    signal_counter = 0

    for line in lines:
        stripped = line.strip()

        if first_line and stripped:
            html_lines.append(f'<div class="opening">{stripped}</div><div class="content">')
            first_line = False
            in_opening = True
            continue

        if stripped.startswith('## ') or stripped.startswith('# '):
            if in_ul:
                html_lines.append('</ul>')
                in_ul = False
            if in_section:
                html_lines.append('</div>')
            title = stripped.lstrip('#').strip()
            html_lines.append(f'<div class="section"><div class="section-title">{title}</div>')
            in_section = True

        elif stripped.startswith('### '):
            if in_ul:
                html_lines.append('</ul>')
                in_ul = False
            title = stripped[4:].strip()
            html_lines.append(f'<h3>{title}</h3>')

        elif stripped.startswith('**') and stripped.endswith('**') and stripped.count('**') == 2:
            if in_ul:
                html_lines.append('</ul>')
                in_ul = False
            title = stripped[2:-2]
            html_lines.append(f'<div class="category-title">{title}</div>')

        elif stripped.startswith(('1.', '2.', '3.', '4.', '5.', '6.', '7.', '8.', '9.')):
            if in_ul:
                html_lines.append('</ul>')
                in_ul = False
            signal_counter += 1
            content = stripped[2:].strip()
            content = content.replace('**', '<strong>', 1).replace('**', '</strong>', 1)
            html_lines.append(f'''<div class="signal-card">
  <span class="signal-number">{signal_counter}</span>
  <span class="signal-title">{content}</span>
</div>''')

        elif stripped.startswith('- '):
            if not in_ul:
                html_lines.append('<ul>')
                in_ul = True
            content = stripped[2:]
            content = content.replace('**', '<strong>', 1).replace('**', '</strong>', 1)
            html_lines.append(f'<li>{content}</li>')

        elif stripped == '---':
            if in_ul:
                html_lines.append('</ul>')
                in_ul = False
            html_lines.append('<hr>')

        elif stripped.startswith('> '):
            if in_ul:
                html_lines.append('</ul>')
                in_ul = False
            content = stripped[2:]
            html_lines.append(f'<div class="pull-quote">{content}</div>')

        elif stripped == '':
            if in_ul:
                html_lines.append('</ul>')
                in_ul = False

        else:
            if in_ul:
                html_lines.append('</ul>')
                in_ul = False
            if stripped:
                content = stripped.replace('**', '<strong>', 1).replace('**', '</strong>', 1)
                html_lines.append(f'<p>{content}</p>')

    if in_ul:
        html_lines.append('</ul>')
    if in_section:
        html_lines.append('</div>')
    if in_opening:
        html_lines.append('</div>')

    return '\n'.join(html_lines)

def generate_report():
    print("Pulling signals from database...")
    signals = get_weekly_signals()
    if not signals:
        print("No signals found above threshold. Run ingest.py and analyze.py first.")
        return
    print(f"Found {len(signals)} signals to include in report.")
    signals_text = format_signals_for_prompt(signals)
    week_range = get_week_range()
    prompt = REPORT_PROMPT.format(
        signals=signals_text,
        week_range=week_range
    )
    print("Generating report with Claude...")
    response = client.messages.create(
        model="claude-sonnet-4-20250514",
        max_tokens=4000,
        messages=[{"role": "user", "content": prompt}]
    )
    report_markdown = response.content[0].text
    report_content = markdown_to_html(report_markdown)
    signal_count = len(signals)
    report_html = build_html(report_content, week_range, signal_count)
    os.makedirs(OUTPUT_DIR, exist_ok=True)
    filename = os.path.join(OUTPUT_DIR, f"competitive_intel_report_{datetime.now().strftime('%Y_%m_%d')}.html")
    with open(filename, 'w', encoding='utf-8') as f:
        f.write(report_html)
    mark_signals_as_featured(signals)    
    print(f"Report saved as: {filename}")
    print("Open it by double-clicking the file in your competitive-intel folder.")

if __name__ == "__main__":
    generate_report()

