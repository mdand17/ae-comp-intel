import argparse
import subprocess
import sys
import os
from datetime import datetime


PROJECT_DIR = os.path.dirname(os.path.abspath(__file__))


def run_script(script_name):
    print(f"\n{'=' * 50}")
    print(f"Running {script_name}...")
    print(f"{'=' * 50}")

    result = subprocess.run(
        [sys.executable, script_name],
        cwd=PROJECT_DIR
    )

    if result.returncode != 0:
        print(f"ERROR: {script_name} failed. Stopping.")
        sys.exit(1)


def run_full_agent():
    print("\nCompetitive Intelligence Agent")
    print(f"Starting run: {datetime.now().strftime('%A %B %d, %Y at %I:%M %p')}")

    run_script("setup_database.py")
    run_script("ingest.py")
    run_script("analyze.py")
    run_script("generate_report.py")

    print(f"\n{'=' * 50}")
    print("Agent complete!")
    print("Check the output folder for this week's report.")
    print(f"{'=' * 50}\n")


def main():
    parser = argparse.ArgumentParser(
        description="Run the competitive intelligence newsletter workflow."
    )

    parser.add_argument(
        "--weekly",
        action="store_true",
        help="Run the full weekly competitive intelligence workflow."
    )

    parser.add_argument(
        "--setup",
        action="store_true",
        help="Create or update the local SQLite database."
    )

    parser.add_argument(
        "--ingest",
        action="store_true",
        help="Collect new articles from RSS feeds and NewsAPI."
    )

    parser.add_argument(
        "--analyze",
        action="store_true",
        help="Analyze unprocessed articles with Claude."
    )

    parser.add_argument(
        "--report",
        action="store_true",
        help="Generate the HTML intelligence briefing."
    )

    args = parser.parse_args()

    if args.weekly:
        run_full_agent()
    elif args.setup:
        run_script("setup_database.py")
    elif args.ingest:
        run_script("ingest.py")
    elif args.analyze:
        run_script("analyze.py")
    elif args.report:
        run_script("generate_report.py")
    else:
        parser.print_help()


if __name__ == "__main__":
    main()