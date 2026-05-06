import sqlite3
import anthropic
import re
from datetime import datetime
import time

ANTHROPIC_API_KEY = "os.getenv("ANTHROPIC_API_KEY")
OUTPUT_DIR = "output"

if not ANTHROPIC_API_KEY:
    raise ValueError("Missing ANTHROPIC_API_KEY. Add it to your .env file.")

client = anthropic.Anthropic(api_key=ANTHROPIC_API_KEY)


OPPORTUNITY_PROMPT = """You are a senior commercial strategist at C5i / Analytic Edge preparing an internal monthly briefing for founders and sales leadership. Identify real, specific, actionable commercial opportunities grounded in this month's news. No generic positioning statements.

OUR SERVICES:
1. Demand Drivers - Marketing Mix Modelling (MMM): Flagship. Cross-channel marketing effectiveness and budget optimization.
2. PriceSense - Price and Promo Analysis: Price elasticity modeling and promotion effectiveness.
3. SynTest - Synthetic Audience Testing: Test marketing hypotheses and media scenarios without in-market risk.
4. Incivus - Creative Testing: AI-powered testing of ad creative and assets before market.
5. Multi-Touch Attribution (MTA): Complements MMM for digital channel granularity.
6. Brand Measurement and Campaign Analytics
7. Revenue Growth Management and Category Management
8. Synthetic Audiences: AI-simulated consumer panels for research.
9. Marketing Data Cloud: Data integration and infrastructure.

NOTE: SynTest tests media/audience scenarios. Incivus tests creative assets. Different products, may both apply.

EXISTING CLIENTS (name only when directly relevant to a specific signal):
Kimberly-Clark, Kenvue, Mattel, Mondelez, Lenovo, The Home Depot, BIC, Suntory, Kellanova, Kellogg's, Microsoft, LinkedIn.

---

STRICT RULES FOR OPPORTUNITY BULLETS:

GOOD bullets:
- Specific to a named brand, named event, or named signal from the articles
- Describe a concrete situation the client is actually in, based on what was reported
- Point to a specific service we offer that addresses it
- Written like a McKinsey consultant: fact, then implication. No fluff.

BAD bullets — never write:
- Generic positioning statements
- Identifying unnamed brands who might be frustrated
- Urgency theater ("leverage timing before competitors...")
- Anything not actionable in a client meeting or email
- Speculation about brands who have not signaled anything
- Framing satisfied competitor customers as hot leads

TONE: McKinsey internal briefing. State facts. State implications. No hype, no drama.

---

Here are this month's competitive intelligence signals. Include Source URL and Source Name in every opportunity:

{signals}

---

Write the briefing in exactly this format. No markdown. No asterisks. No ## headers.

MONTH IN BRIEF
Exactly 3 bullets using dash (-). One sentence each. Fact from signal + commercial implication. No sensational language.
- [fact]. [implication]
- [fact]. [implication]
- [fact]. [implication]

AT A GLANCE
One pipe-delimited row per opportunity. Maximum 8. CE opportunities first, then Sales. No header row.
ROW: [Short action-oriented opportunity phrase, 6-10 words] | [Service(s) semicolon-separated] | [CE or Sales] | [One sentence: who this is for and why now, brief] | <a href="URL">Publication</a>

OPPORTUNITY DETAIL
One card per opportunity. Maximum 8. Same order and numbering as AT A GLANCE. CE first, then Sales.

For each card use exactly these fields on separate lines:
TITLE: [same short phrase as AT A GLANCE column 1]
TEAM: CE or Sales
SERVICE: [service name(s) semicolon separated]
OPPORTUNITY:
- [Bullet 1: specific situation based on reported signal]
- [Bullet 2: our specific capability that addresses it]
- [Bullet 3: concrete next action — what to say, propose, or do]
SOURCE: <a href="EXACT_URL">Article title</a>, Publication name
STARTER: [Opening line of an email or conversation. Specific. References the actual news.]

Maximum 3 bullets per opportunity. No more."""


def get_monthly_signals(start_date, end_date):
    conn = sqlite3.connect('competitive_intel.db')
    c = conn.cursor()
    c.execute("""
        SELECT title, url, source, weighted_score, priority,
               summary, so_what, company, category, published_date
        FROM signals
        WHERE weighted_score >= 10
        AND priority != 'Ignore'
        AND (published_date >= ? OR created_at >= ?)
        ORDER BY weighted_score DESC
    """, (start_date, start_date))
    signals = c.fetchall()
    conn.close()
    return signals


def get_all_signals():
    conn = sqlite3.connect('competitive_intel.db')
    c = conn.cursor()
    c.execute("""
        SELECT title, url, source, weighted_score, priority,
               summary, so_what, company, category, published_date
        FROM signals
        WHERE weighted_score >= 10
        AND priority != 'Ignore'
        ORDER BY weighted_score DESC
        LIMIT 40
    """)
    signals = c.fetchall()
    conn.close()
    return signals


def format_signals(signals):
    if not signals:
        return "No signals found."
    formatted = []
    for i, s in enumerate(signals, 1):
        title, url, source, score, priority, summary, so_what, company, category, pub_date = s
        formatted.append(
            "SIGNAL " + str(i) + ":\n" +
            "Title: " + str(title) + "\n" +
            "Company: " + str(company) + "\n" +
            "Category: " + str(category) + "\n" +
            "Score: " + str(score) + "/20\n" +
            "Published: " + str(pub_date) + "\n" +
            "Source URL: " + str(url) + "\n" +
            "Source Name: " + str(source) + "\n" +
            "Summary: " + str(summary) + "\n" +
            "Analysis: " + str(so_what)
        )
    return "\n\n---\n\n".join(formatted)


def call_claude(prompt):
    for attempt in range(5):
        try:
            response = client.messages.create(
                model="claude-sonnet-4-20250514",
                max_tokens=4000,
                messages=[{"role": "user", "content": prompt}]
            )
            return response.content[0].text
        except Exception as e:
            if "529" in str(e) or "overloaded" in str(e).lower():
                wait = (attempt + 1) * 30
                print("API overloaded, waiting " + str(wait) + "s before retry " + str(attempt + 1) + "/5...")
                time.sleep(wait)
            else:
                print("Error: " + str(e))
                return None
    return None


def parse_content(raw):
    sections = {"brief": [], "rows": [], "opps": []}

    # ── Month in Brief ──────────────────────────────────────────
    brief_match = re.search(
        r"MONTH IN BRIEF\s*\n(.*?)(?=\nAT A GLANCE|\nOPPORTUNITY DETAIL|$)",
        raw, re.DOTALL | re.IGNORECASE
    )
    if brief_match:
        for line in brief_match.group(1).split("\n"):
            s = line.strip().lstrip("-").lstrip("*").lstrip("\u2022").strip()
            if s and len(s) > 10:
                sections["brief"].append(s)
                if len(sections["brief"]) == 3:
                    break

    # ── At a Glance rows ────────────────────────────────────────
    glance_match = re.search(
        r"AT A GLANCE\s*\n(.*?)(?=\nOPPORTUNITY DETAIL|$)",
        raw, re.DOTALL | re.IGNORECASE
    )
    if glance_match:
        for line in glance_match.group(1).split("\n"):
            s = line.strip()
            if s.upper().startswith("ROW:"):
                s = s[4:].strip()
            if "|" in s:
                parts = [p.strip() for p in s.split("|")]
                # Expect 5 fields: opportunity | service | team | why now | source
                if len(parts) >= 4 and len(parts[0]) > 1:
                    sections["rows"].append(parts)

    # ── Opportunity Detail ───────────────────────────────────────
    detail_match = re.search(
        r"OPPORTUNITY DETAIL\s*\n(.*?)$",
        raw, re.DOTALL | re.IGNORECASE
    )
    if detail_match:
        detail_text = detail_match.group(1)
        # Split on numbered entries OR on TITLE: as fallback for unnumbered output
        if re.search(r"\n\d+[.)]\s", "\n" + detail_text):
            blocks = re.split(r"\n(?=\d+[.)]\s)", "\n" + detail_text)
        else:
            blocks = re.split(r"\n(?=TITLE:)", "\n" + detail_text, flags=re.IGNORECASE)
        for block in blocks:
            block = block.strip()
            if not block:
                continue
            opp = {"opp_bullets": []}
            opp_field = None
            for line in block.split("\n"):
                s = line.strip()
                if not s:
                    continue
                su = s.upper()

                num_strip = re.match(r"^\d+[.)]\s+(.*)", s)
                if num_strip and opp_field is None and not any(
                    su.startswith(k) for k in
                    ["TITLE:", "TEAM:", "SERVICE:", "OPPORTUNITY:", "SOURCE:", "STARTER:"]
                ):
                    s = num_strip.group(1).strip()
                    su = s.upper()

                if su.startswith("TITLE:"):
                    opp["title"] = s[6:].strip()
                    opp_field = None
                elif su.startswith("TEAM:"):
                    opp["team"] = s[5:].strip()
                    opp_field = None
                elif su.startswith("SERVICE:"):
                    opp["service"] = s[8:].strip()
                    opp_field = None
                elif su.startswith("OPPORTUNITY:"):
                    opp_field = "opp"
                    text = s[12:].strip().lstrip("-").strip()
                    if text and len(text) > 5:
                        opp["opp_bullets"].append(text)
                elif su.startswith("SOURCE:"):
                    opp["source"] = s[7:].strip()
                    opp_field = "source"
                elif su.startswith("STARTER:"):
                    opp["starter"] = s[8:].strip().strip('"').strip("'")
                    opp_field = "starter"
                elif opp_field == "opp" and (s.startswith("- ") or s.startswith("* ")):
                    bullet = s[2:].strip()
                    if bullet and len(opp["opp_bullets"]) < 3:
                        opp["opp_bullets"].append(bullet)
                elif opp_field == "opp" and s and not any(
                    su.startswith(k) for k in
                    ["TITLE:", "TEAM:", "SERVICE:", "SOURCE:", "STARTER:"]
                ):
                    if len(s) > 8 and not re.match(r"^\d+[.)]", s):
                        opp["opp_bullets"] = opp.get("opp_bullets", [])
                        if len(opp["opp_bullets"]) < 3:
                            opp["opp_bullets"].append(s.lstrip("-").lstrip("*").strip())
                elif opp_field == "source" and s:
                    opp["source"] = opp.get("source", "") + " " + s
                elif opp_field == "starter" and s and not su.startswith("SOURCE:"):
                    opp["starter"] = opp.get("starter", "") + " " + s.strip('"').strip("'")

            if opp.get("title") or opp.get("opp_bullets"):
                sections["opps"].append(opp)

    return sections


def render_svc_badges(service_str, cls="svc-badge"):
    if not service_str:
        return ""
    services = [s.strip() for s in service_str.split(";") if s.strip()]
    return "".join(
        '          <span class="' + cls + '">' + s + "</span>\n"
        for s in services
    )


def render_svc_cells(service_str):
    if not service_str:
        return ""
    services = [s.strip() for s in service_str.split(";") if s.strip()]
    return "".join(
        '<span class="svc-cell">' + s + "</span>"
        for s in services
    )


def build_glance_table(rows):
    if not rows:
        return '      <p class="empty">No opportunities this month.</p>\n'

    lines = []
    lines.append('      <table class="glance-table">')
    lines.append('        <thead>')
    lines.append('          <tr>')
    lines.append('            <th class="col-num">#</th>')
    lines.append('            <th class="col-opp">Opportunity</th>')
    lines.append('            <th class="col-svc">Service(s)</th>')
    lines.append('            <th class="col-team">Team</th>')
    lines.append('            <th class="col-why">Why Now</th>')
    lines.append('            <th class="col-src">Source</th>')
    lines.append('          </tr>')
    lines.append('        </thead>')
    lines.append('        <tbody>')

    for i, r in enumerate(rows, 1):
        opp  = r[0] if len(r) > 0 else ""
        svc  = r[1] if len(r) > 1 else ""
        team = r[2].strip() if len(r) > 2 else ""
        why  = r[3] if len(r) > 3 else ""
        src  = r[4] if len(r) > 4 else ""

        is_ce = "CE" in team or "Engagement" in team
        badge_cls = "ce" if is_ce else "sales"
        badge_lbl = "Client Engagement" if is_ce else "Sales"

        lines.append('          <tr>')
        lines.append('            <td class="col-num">' + str(i) + '</td>')
        lines.append('            <td class="col-opp opp-text">' + opp + '</td>')
        lines.append('            <td class="col-svc">' + render_svc_cells(svc) + '</td>')
        lines.append('            <td class="col-team"><span class="badge ' + badge_cls + '">' + badge_lbl + '</span></td>')
        lines.append('            <td class="col-why">' + why + '</td>')
        lines.append('            <td class="col-src">' + src + '</td>')
        lines.append('          </tr>')

    lines.append('        </tbody>')
    lines.append('      </table>')
    return "\n".join(lines) + "\n"


def build_opp_cards(opps):
    if not opps:
        return '      <p class="empty">No opportunity detail generated.</p>\n'

    lines = []
    for i, opp in enumerate(opps, 1):
        title   = opp.get("title", "Opportunity " + str(i))
        team    = opp.get("team", "")
        service = opp.get("service", "")
        bullets = opp.get("opp_bullets", [])[:3]
        source  = opp.get("source", "")
        starter = opp.get("starter", "").strip().strip('"').strip("'")

        is_ce = "CE" in team or "Engagement" in team
        badge_cls = "ce" if is_ce else "sales"
        badge_lbl = "Client Engagement" if is_ce else "Sales"

        lines.append('      <div class="opp-card">')

        # Card header: number + title + team badge
        lines.append('        <div class="opp-header">')
        lines.append('          <div class="opp-number-title">')
        lines.append('            <span class="opp-number">' + str(i) + '</span>')
        lines.append('            <span class="opp-title">' + title + '</span>')
        lines.append('          </div>')
        lines.append('          <span class="badge ' + badge_cls + '">' + badge_lbl + '</span>')
        lines.append('        </div>')

        # Service badges
        if service:
            lines.append('        <div class="opp-svc-row">')
            for s in [x.strip() for x in service.split(";") if x.strip()]:
                lines.append('          <span class="svc-badge">' + s + '</span>')
            lines.append('        </div>')

        # Opportunity bullets
        if bullets:
            lines.append('        <ul class="opp-bullets">')
            for b in bullets:
                lines.append('          <li>' + b + '</li>')
            lines.append('        </ul>')

        # Source
        if source:
            lines.append('        <div class="source-line">')
            lines.append('          <span class="source-label">Source</span> ' + source)
            lines.append('        </div>')

        # Conversation starter
        if starter:
            lines.append('        <div class="starter">')
            lines.append('          <span class="starter-label">Conversation starter</span>')
            lines.append('          &ldquo;' + starter + '&rdquo;')
            lines.append('        </div>')

        lines.append('      </div>')

    return "\n".join(lines) + "\n"


def build_html(content_str, period):
    sections = parse_content(content_str)

    # Brief
    brief_lines = []
    if sections["brief"]:
        brief_lines.append('      <ul class="brief-list">')
        for b in sections["brief"]:
            brief_lines.append('        <li>' + b + '</li>')
        brief_lines.append('      </ul>')
    else:
        brief_lines.append('      <p class="empty">No summary generated.</p>')
    brief_html = "\n".join(brief_lines)

    # Sort: CE first, then Sales, preserve relative order within each group
    def ce_first(item):
        team = item[2] if isinstance(item, list) else item.get("team", "")
        return 0 if ("CE" in team or "Engagement" in team) else 1

    sorted_rows = sorted(sections["rows"], key=ce_first)
    sorted_opps = sorted(sections["opps"], key=ce_first)

    glance_html  = build_glance_table(sorted_rows)
    opps_html    = build_opp_cards(sorted_opps)

    opp_count = len(sorted_rows) if sorted_rows else len(sorted_opps)
    opp_label = str(opp_count) + (" Opportunity" if opp_count == 1 else " Opportunities")
    generated  = datetime.now().strftime("%B %d, %Y")

    return """<!DOCTYPE html>
<html lang="en">
<head>
  <meta charset="UTF-8">
  <meta name="viewport" content="width=device-width, initial-scale=1.0">
  <title>Monthly Commercial Opportunities</title>
  <style>

    /* ─────────────────────────────────────
       Base
    ───────────────────────────────────── */
    body {
      font-family: Aptos, Arial, sans-serif;
      max-width: 960px;
      margin: 0 auto;
      padding: 0 0 60px 0;
      color: #222;
      line-height: 1.6;
      background: #f5f5f5;
    }

    /* ─────────────────────────────────────
       Header
    ───────────────────────────────────── */
    .header-bar {
      background: #0a2342;
      color: white;
      padding: 28px 48px;
      margin-bottom: 28px;
    }
    .header-bar h1 {
      color: white;
      margin: 0 0 4px 0;
      font-size: 24px;
      font-weight: 700;
    }
    .header-bar .period {
      color: #f26522;
      font-size: 13px;
      font-weight: 600;
      margin-bottom: 4px;
    }
    .header-bar .sub {
      color: #8aa3be;
      font-size: 13px;
    }

    /* ─────────────────────────────────────
       Layout
    ───────────────────────────────────── */
    .content {
      padding: 0 48px;
    }
    .section {
      background: white;
      border-radius: 8px;
      padding: 24px 28px;
      margin-bottom: 20px;
      border: 1px solid #e0e0e0;
      box-shadow: 0 1px 3px rgba(0, 0, 0, 0.04);
    }
    .section-title {
      font-size: 11px;
      font-weight: 700;
      text-transform: uppercase;
      letter-spacing: 0.12em;
      color: #f26522;
      margin: 0 0 16px 0;
      padding-bottom: 10px;
      border-bottom: 2px solid #f5f5f5;
    }

    /* ─────────────────────────────────────
       Month in Brief
    ───────────────────────────────────── */
    .brief-list {
      margin: 0;
      padding-left: 18px;
    }
    .brief-list li {
      font-size: 15px;
      color: #333;
      margin: 8px 0;
      line-height: 1.5;
    }

    /* ─────────────────────────────────────
       At a Glance table
    ───────────────────────────────────── */
    .glance-table {
      width: 100%;
      border-collapse: collapse;
      font-size: 13px;
      table-layout: fixed;
    }
    .glance-table th {
      text-align: left;
      padding: 7px 8px;
      font-size: 10px;
      font-weight: 700;
      text-transform: uppercase;
      letter-spacing: 0.08em;
      color: #999;
      border-bottom: 1px solid #e0e0e0;
    }
    .glance-table td {
      padding: 10px 8px;
      border-bottom: 1px solid #f0f0f0;
      vertical-align: top;
    }
    .glance-table tr:last-child td {
      border-bottom: none;
    }
    .glance-table tr:hover td {
      background: #fafafa;
    }

    /* Column widths */
    .col-num  { width: 28px;  color: #bbb; font-weight: 700; font-size: 12px; }
    .col-opp  { width: 22%; }
    .col-svc  { width: 18%; }
    .col-team { width: 120px; }
    .col-why  { width: 28%; }
    .col-src  { width: 14%; }

    .opp-text {
      font-weight: 600;
      color: #0a2342;
    }
    .svc-cell {
      display: inline-block;
      color: #0a2342;
      font-size: 11px;
      font-weight: 600;
      background: #eef1f8;
      padding: 2px 7px;
      border-radius: 6px;
      margin: 2px 2px 2px 0;
    }
    .col-src a {
      font-size: 12px;
    }

    /* ─────────────────────────────────────
       Badges
    ───────────────────────────────────── */
    .badge {
      display: inline-block;
      font-size: 10px;
      font-weight: 700;
      padding: 3px 9px;
      border-radius: 10px;
      text-transform: uppercase;
      letter-spacing: 0.04em;
      white-space: nowrap;
    }
    .ce    { background: #e6f4ef; color: #1a6645; }
    .sales { background: #fff3eb; color: #b84d00; }

    /* ─────────────────────────────────────
       Opportunity cards
    ───────────────────────────────────── */
    .opp-card {
      border: 1px solid #e8e8e8;
      border-radius: 8px;
      padding: 18px 20px;
      margin: 14px 0;
      background: #fafafa;
    }
    .opp-header {
      display: flex;
      align-items: flex-start;
      justify-content: space-between;
      gap: 12px;
      margin-bottom: 8px;
    }
    .opp-number-title {
      display: flex;
      align-items: baseline;
      gap: 10px;
    }
    .opp-number {
      display: inline-flex;
      align-items: center;
      justify-content: center;
      width: 22px;
      height: 22px;
      background: #0a2342;
      color: white;
      font-size: 11px;
      font-weight: 700;
      border-radius: 50%;
      flex-shrink: 0;
    }
    .opp-title {
      font-weight: 700;
      font-size: 15px;
      color: #0a2342;
      line-height: 1.4;
    }
    .opp-svc-row {
      margin-bottom: 10px;
      padding-left: 32px;
    }
    .svc-badge {
      display: inline-block;
      font-size: 11px;
      font-weight: 600;
      color: #0a2342;
      background: #eef1f8;
      padding: 3px 10px;
      border-radius: 8px;
      margin: 2px 4px 2px 0;
    }
    .opp-bullets {
      margin: 8px 0 12px 32px;
      padding-left: 18px;
    }
    .opp-bullets li {
      font-size: 14px;
      color: #333;
      margin: 6px 0;
      line-height: 1.5;
    }

    /* ─────────────────────────────────────
       Source line
    ───────────────────────────────────── */
    .source-line {
      font-size: 12px;
      color: #888;
      margin-bottom: 10px;
      padding-left: 32px;
    }
    .source-label {
      font-weight: 700;
      text-transform: uppercase;
      letter-spacing: 0.06em;
      font-size: 10px;
      color: #bbb;
      margin-right: 4px;
    }

    /* ─────────────────────────────────────
       Conversation starter
    ───────────────────────────────────── */
    .starter {
      background: #fffaf7;
      border-left: 3px solid #f26522;
      border-radius: 0 6px 6px 0;
      padding: 10px 14px 10px 14px;
      margin-top: 8px;
      margin-left: 32px;
      font-size: 14px;
      font-style: italic;
      color: #444;
      line-height: 1.5;
    }
    .starter-label {
      font-size: 10px;
      font-weight: 700;
      text-transform: uppercase;
      letter-spacing: 0.08em;
      color: #f26522;
      margin-bottom: 4px;
      font-style: normal;
      display: block;
    }

    /* ─────────────────────────────────────
       Footer & utilities
    ───────────────────────────────────── */
    .footer {
      text-align: center;
      font-size: 12px;
      color: #aaa;
      padding: 28px 0 0 0;
      margin: 20px 0 0 0;
      border-top: 1px solid #e0e0e0;
    }
    .empty {
      color: #888;
      font-size: 14px;
    }
    a {
      color: #f26522;
      text-decoration: none;
    }
    a:hover {
      text-decoration: underline;
    }
    strong {
      color: #0a2342;
    }

  </style>
</head>
<body>

  <div class="header-bar">
    <div class="period">""" + period + """</div>
    <h1>Monthly Commercial Opportunities</h1>
    <div class="sub">C5i / Analytic Edge &nbsp;&middot;&nbsp; Confidential &mdash; Internal Use Only</div>
  </div>

  <div class="content">

    <!-- Month in Brief -->
    <div class="section">
      <div class="section-title">Month in Brief</div>
""" + brief_html + """
    </div>

    <!-- At a Glance -->
    <div class="section">
      <div class="section-title">At a Glance &mdash; """ + opp_label + """ This Month</div>
""" + glance_html + """    </div>

    <!-- Opportunity Detail -->
    <div class="section">
      <div class="section-title">Opportunity Detail</div>
""" + opps_html + """    </div>

    <div class="footer">
      C5i / Analytic Edge &nbsp;&middot;&nbsp; """ + period + """ &nbsp;&middot;&nbsp; Generated """ + generated + """
    </div>

  </div>
</body>
</html>"""


def generate_opportunities(start_date="2026-04-01", end_date="2026-05-04"):
    period = "April 1 - May 4, 2026"
    print("Pulling signals for " + period + "...")

    signals = get_monthly_signals(start_date, end_date)
    if not signals:
        print("No date-matched signals found. Using all scored signals...")
        signals = get_all_signals()

    if not signals:
        print("No scored signals in database. Run ingest.py and analyze.py first.")
        return

    print("Found " + str(len(signals)) + " signals to analyze.")
    signals_text = format_signals(signals)
    prompt = OPPORTUNITY_PROMPT.format(signals=signals_text)

    print("Generating opportunity analysis with Claude...")
    content = call_claude(prompt)

    if not content:
        print("Could not reach API. Try again later.")
        return

    report_html = build_html(content, period)
    filename = "monthly_opportunities_" + datetime.now().strftime("%Y_%m") + ".html"
    with open(filename, "w", encoding="utf-8") as f:
        f.write(report_html)

    print("Saved as: " + filename)
    print("Open it by double-clicking the file in your competitive-intel folder.")


if __name__ == "__main__":
    generate_opportunities(
        start_date="2026-04-01",
        end_date="2026-05-04"
    )
