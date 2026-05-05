import sqlite3
import anthropic
from datetime import datetime
import os
from dotenv import load_dotenv

load_dotenv()

ANTHROPIC_API_KEY = os.getenv("ANTHROPIC_API_KEY")

client = anthropic.Anthropic(api_key=ANTHROPIC_API_KEY)

SYSTEM_PROMPT = """You are a senior competitive intelligence analyst at a marketing analytics firm serving CPG brands globally.

Your company provides:
- Marketing Mix Modeling (MMM)
- Price elasticity and pricing analytics
- Synthetic audience testing
- Marketing and predictive analytics solutions

Your audience is senior leadership and client engagement teams.

Focus ONLY on:
- Competitors: Analytic Partners, Fractal, NielsenIQ, Circana, Kantar, Ipsos
- Adjacent consultancies
- Retail media analytics companies
- MMM providers

Always answer: Why does this matter for our business?"""

CLASSIFICATION_PROMPT = """Classify the following article for competitive intelligence relevance.

ARTICLE:
{article_text}

Respond in this exact format:
RELEVANT: Yes or No
CATEGORY: Competitor Move / Market Trend / Thought Leadership / Partnership / Talent Signal / Not Relevant
COMPANY: (company name or Unknown)
COMPANY_TYPE: Competitor / Adjacent Consultancy / Retail Media / Other / Not Relevant
KEY_SIGNAL: (one sentence, no fluff)
IMPORTANCE: High / Medium / Low / Not Relevant"""

SCORING_PROMPT = """You are a senior competitive intelligence strategist at a marketing analytics firm.

Evaluate the following signal:

{signal}

Score each dimension from 0-5:
1. Competitive Threat (How directly does this threaten our MMM, pricing, or analytics business?)
2. Client Impact (Will this influence client budgets, priorities, or buying decisions?)
3. Market Signal Strength (Does this indicate a broader industry shift or trend?)
4. Differentiation Risk (Does this erode or replicate our core positioning?)

Apply weighted scoring:
- Competitive Threat = 30%
- Client Impact = 30%
- Market Signal Strength = 20%
- Differentiation Risk = 20%

Weighted Score = (Competitive Threat x 0.30) + (Client Impact x 0.30) + (Market Signal Strength x 0.20) + (Differentiation Risk x 0.20)
Then multiply by 4 to get score out of 20.

Respond in this exact format:
COMPETITIVE_THREAT: (0-5)
CLIENT_IMPACT: (0-5)
MARKET_SIGNAL: (0-5)
DIFFERENTIATION_RISK: (0-5)
WEIGHTED_SCORE: (0-20)
PRIORITY: Must Feature / Include / Low / Ignore
INTERPRETATION: (1-2 sentences, decisive and commercially focused)"""

SUMMARY_PROMPT = """Summarize the following competitive signal for an executive audience.

ARTICLE:
{article_text}

CLASSIFICATION:
{classification}

Respond in this exact format:
HEADLINE: (max 12 words)
WHAT_HAPPENED: (2 sentences max)
WHY_IT_MATTERS: (2 sentences max, business focused)"""

SO_WHAT_PROMPT = """You are advising a commercial leadership team.

Given this signal and its score:

SIGNAL: {signal}
SCORE: {score}/20
PRIORITY: {priority}

Provide:
STRATEGIC_READ: (what is actually happening beneath the surface, 2 sentences)
RISK: (be explicit and direct, or write None if not applicable)
OPPORTUNITY: (where we can win, or write None if not applicable)
SALES_ANGLE: (one sharp, usable line for a client conversation)"""

def call_claude(prompt, system=None):
    try:
        messages = [{"role": "user", "content": prompt}]
        kwargs = {
            "model": "claude-sonnet-4-20250514",
            "max_tokens": 1000,
            "messages": messages
        }
        if system:
            kwargs["system"] = system
        response = client.messages.create(**kwargs)
        return response.content[0].text
    except Exception as e:
        print(f"Claude API error: {e}")
        return None

def parse_field(text, field):
    for line in text.split('\n'):
        if line.startswith(f"{field}:"):
            return line.replace(f"{field}:", "").strip()
    return ""

def analyze_articles():
    conn = sqlite3.connect('competitive_intel.db')
    c = conn.cursor()
    c.execute("""
        SELECT id, title, url, source, raw_text 
        FROM signals 
        WHERE classification IS NULL
    """)
    articles = c.fetchall()
    print(f"Found {len(articles)} unanalyzed articles.")

    for article in articles:
        article_id, title, url, source, raw_text = article
        print(f"\nAnalyzing: {title[:60]}...")

        classification_response = call_claude(
            CLASSIFICATION_PROMPT.format(article_text=raw_text),
            system=SYSTEM_PROMPT
        )
        if not classification_response:
            continue

        relevant = parse_field(classification_response, "RELEVANT")
        if relevant.lower() != "yes":
            c.execute("UPDATE signals SET classification = 'Not Relevant' WHERE id = ?", (article_id,))
            conn.commit()
            print("  Not relevant, skipping.")
            continue

        category = parse_field(classification_response, "CATEGORY")
        company = parse_field(classification_response, "COMPANY")
        importance = parse_field(classification_response, "IMPORTANCE")
        key_signal = parse_field(classification_response, "KEY_SIGNAL")

        scoring_response = call_claude(
            SCORING_PROMPT.format(signal=f"{title}\n{key_signal}\n{raw_text}"),
            system=SYSTEM_PROMPT
        )
        if not scoring_response:
            continue

        competitive_threat = parse_field(scoring_response, "COMPETITIVE_THREAT")
        client_impact = parse_field(scoring_response, "CLIENT_IMPACT")
        market_signal = parse_field(scoring_response, "MARKET_SIGNAL")
        diff_risk = parse_field(scoring_response, "DIFFERENTIATION_RISK")
        weighted_score = parse_field(scoring_response, "WEIGHTED_SCORE")
        priority = parse_field(scoring_response, "PRIORITY")

        try:
            score_float = float(weighted_score)
        except:
            score_float = 0.0

        if score_float < 8:
            c.execute("UPDATE signals SET classification = 'Low Score', priority = 'Ignore' WHERE id = ?", (article_id,))
            conn.commit()
            print(f"  Score {score_float}/20 - below threshold, discarding.")
            continue

        summary_response = call_claude(
            SUMMARY_PROMPT.format(article_text=raw_text, classification=classification_response),
            system=SYSTEM_PROMPT
        )

        so_what_response = call_claude(
            SO_WHAT_PROMPT.format(
                signal=f"{title}\n{key_signal}",
                score=weighted_score,
                priority=priority
            ),
            system=SYSTEM_PROMPT
        )

        c.execute("""
            UPDATE signals SET
                classification = ?,
                category = ?,
                company = ?,
                importance = ?,
                summary = ?,
                so_what = ?,
                competitive_threat = ?,
                client_impact = ?,
                market_signal = ?,
                differentiation_risk = ?,
                weighted_score = ?,
                priority = ?
            WHERE id = ?
        """, (
            category,
            category,
            company,
            importance,
            summary_response,
            so_what_response,
            competitive_threat,
            client_impact,
            market_signal,
            diff_risk,
            score_float,
            priority,
            article_id
        ))
        conn.commit()
        print(f"  Score: {weighted_score}/20 | Priority: {priority} | Company: {company}")

    conn.close()
    print("\nAnalysis complete.")

if __name__ == "__main__":
    analyze_articles()
