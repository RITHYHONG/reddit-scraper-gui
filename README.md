# reddit-scraper-gui

A lightweight Reddit web scraper with a simple GUI and CLI fallback. Search Reddit (site search or subreddit) for posts by keyword, filter by time range and minimum score, and save results to CSV or JSON.

## Features

- GUI (Tkinter) and CLI fallback
- Search site-wide or within a subreddit
- Time range filters: hour, day, week, month, year, all
- Minimum post score filter (skip posts below a threshold)
- Uses Reddit JSON search endpoint (when available) for reliable results, falls back to HTML parsing
- Saves results to timestamped CSV and JSON files

## Requirements

- Python 3.10+ (project was developed with 3.12)
- See `requirements.txt` for pinned libraries:
  - requests
  - beautifulsoup4
  - pandas
  - lxml

## Quick start (PowerShell)

Open a PowerShell terminal in the project folder and run:

```powershell
python -m venv venv
; .\venv\Scripts\Activate.ps1
; pip install -r requirements.txt
```

Run the app (GUI will open if Tkinter is available):

```powershell
python reddit_scraper.py
```

If Tkinter isn't available, the script falls back to a CLI interactive prompt.

## Usage

- Keyword: search term (required)
- Subreddit: optional (leave blank to search all)
- Time filter: one of `hour`, `day`, `week`, `month`, `year`, `all` (default: all)
- Pages: number of pages to fetch (each page ~= 25 items)
- Delay: seconds to wait between requests (be polite)
- Min score: integer threshold (default 0) — only posts with score >= this value are kept

Outputs:
- CSV: `reddit_posts_YYYYMMDD_HHMMSS.csv`
- JSON: `reddit_posts_YYYYMMDD_HHMMSS.json`

## What "score" means

The `score` field is Reddit's net votes for the post (upvotes minus downvotes) at the time of scraping. It's a snapshot and can change later.

## Notes and limitations

- This scraper uses the public Reddit search (JSON and HTML). For heavy or authenticated usage, consider the official Reddit API (requires OAuth and rate limits).
- Reddit may return different HTML per region or logged-in state; JSON endpoint is more stable.
- Be careful with request rates to avoid being temporarily blocked (429 responses).
- The HTML parsing fallback uses heuristics and may miss or mis-parse some posts.

## Troubleshooting

- Module not found for `bs4` or `pandas`: ensure the venv is activated and `pip install -r requirements.txt` was run.
- `tkinter` unavailable: the GUI won't start and the script will use CLI.
- 429 Too Many Requests: increase `Delay` and reduce `Pages`.

## Example GitHub push (replace `<URL>` with your repo URL)

```powershell
git init
; git add .
; git commit -m "Initial commit: add reddit scraper"
; git branch -M main
; git remote add origin <URL>
; git push -u origin main
```

## Suggested next steps

- Add unit tests for JSON parsing and HTML fallbacks
- Add an option to use Reddit API credentials (for authenticated endpoints)
- Improve cancellation support in the GUI (abort in-flight requests)
- Add rate-limit/backoff logic

## License

Pick a license for your repo (e.g., MIT) and add a `LICENSE` file before publishing.

---

If you want, I can also create a minimal `.gitignore` and `LICENSE` file, or open a PR-ready branch and prepare the repo for publishing.

## UI preview

Below is a screenshot of the Tkinter GUI that ships with this project. To include your own screenshot in the README, save the image in the repository (for example `UI.png`) and add the file to git.

![GUI preview](UI.png)

UI field descriptions:
- Keyword: required search term.
- Subreddit (optional): limit search to a subreddit (leave blank for all).
- Time filter: select a time range for results (hour/day/week/month/year/all).
- Pages: number of result pages to fetch (each page is roughly 25 items).
- Delay (sec): delay between HTTP requests to avoid rate-limiting.
- Min score: minimum post score to include in results.
- Run Scraper / Stop: start or attempt to stop the running scraping task.
- Log area: shows progress and results; CSV/JSON file paths are displayed after scraping completes.

Tip: include the `UI.png` file and commit it so GitHub will render the image in the README.
