# reddit_scraper.py
import requests
from bs4 import BeautifulSoup
import pandas as pd
import time
import re
from datetime import datetime
import json
import threading
try:
    import tkinter as tk
    from tkinter import ttk, messagebox
    from tkinter.scrolledtext import ScrolledText
except Exception:
    tk = None

class RedditWebScraper:
    def __init__(self):
        self.headers = {
            'User-Agent': 'Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/91.0.4472.124 Safari/537.36'
        }
        self.session = requests.Session()
        self.session.headers.update(self.headers)
    
    def search_reddit(self, keyword, subreddit=None, pages=3, delay=2, time_filter='all', logger=print, use_json=True, min_score=0):
        """
        Search Reddit for posts containing the keyword
        
        Args:
            keyword (str): Search term
            subreddit (str): Optional subreddit to search within
            pages (int): Number of pages to scrape
            delay (int): Delay between requests in seconds
            time_filter (str): One of ['hour','day','week','month','year','all']
            use_json (bool): Use Reddit's JSON endpoint for reliable scraping
        
        Returns:
            list: List of post dictionaries
        """
        all_posts = []

        logger(f"Searching for '{keyword}' in r/{subreddit if subreddit else 'all'} (t={time_filter}) min_score={min_score} ...")
        
        if use_json:
            try:
                json_posts = self._search_reddit_json(keyword, subreddit, pages, delay, time_filter, logger, min_score=min_score)
                all_posts.extend(json_posts)
                logger(f"Total posts found (JSON): {len(all_posts)}")
                return all_posts
            except Exception as e:
                logger(f"JSON search failed ({e}). Falling back to HTML parsing...")

        for page in range(pages):
            try:
                logger(f"Scraping page {page + 1}...")
                
                if subreddit:
                    url = f"https://reddit.com/r/{subreddit}/search"
                else:
                    url = "https://reddit.com/search"
                
                params = {
                    'q': keyword,
                    'sort': 'relevance',
                    't': time_filter or 'all',
                }
                
                if page > 0:
                    params['count'] = page * 25
                
                response = self.session.get(url, params=params, timeout=10)
                response.raise_for_status()
                
                soup = BeautifulSoup(response.text, 'html.parser')
                
                posts = self.extract_posts(soup, logger=logger, min_score=min_score)
                all_posts.extend(posts)
                
                logger(f"Found {len(posts)} posts on page {page + 1}")
                
                if page < pages - 1:
                    time.sleep(delay)
                    
            except requests.RequestException as e:
                logger(f"❌ Error fetching page {page + 1}: {e}")
                break
            except Exception as e:
                logger(f"❌ Error parsing page {page + 1}: {e}")
                break
        
        logger(f"Total posts found: {len(all_posts)}")
        return all_posts

    def _search_reddit_json(self, keyword, subreddit, pages, delay, time_filter, logger, min_score=0):
        """Use Reddit's JSON search endpoint with 'after' pagination.

        min_score (int): minimum post score to include
        """
        posts = []
        after = None
        base = "https://www.reddit.com"
        if subreddit:
            endpoint = f"{base}/r/{subreddit}/search.json"
        else:
            endpoint = f"{base}/search.json"

        headers = dict(self.session.headers)
        headers['Accept'] = 'application/json'

        for page in range(pages):
            params = {
                'q': keyword,
                'sort': 'relevance',
                't': (time_filter or 'all'),
                'limit': 25,
                'raw_json': 1,
            }
            if subreddit:
                params['restrict_sr'] = 1
            if after:
                params['after'] = after
                params['count'] = page * 25

            logger(f" Fetching JSON page {page + 1} ...")
            resp = self.session.get(endpoint, params=params, headers=headers, timeout=15)
            if resp.status_code == 429:
                raise RuntimeError("Received 429 Too Many Requests. Increase delay, reduce pages, or try later.")
            resp.raise_for_status()
            data = resp.json()
            listing = data.get('data', {})
            children = listing.get('children', [])
            if not children:
                logger("No more results.")
                break

            start_len = len(posts)
            for child in children:
                d = child.get('data', {})
                if not d:
                    continue
                title = d.get('title') or ''
                permalink = d.get('permalink') or ''
                url = (base + permalink) if permalink else (d.get('url_overridden_by_dest') or d.get('url') or '')
                sr = d.get('subreddit') or 'unknown'
                author = d.get('author') or 'unknown'
                score = d.get('score') or 0
                if isinstance(min_score, int) and score < min_score:
                    continue
                comments = d.get('num_comments') or 0
                created = d.get('created_utc')
                timestamp = ''
                if isinstance(created, (int, float)):
                    try:
                        timestamp = datetime.utcfromtimestamp(created).isoformat()
                    except Exception:
                        timestamp = ''
                posts.append({
                    'title': title or 'No title',
                    'url': url,
                    'subreddit': sr,
                    'author': author,
                    'score': int(score) if isinstance(score, (int, float)) else 0,
                    'comments': int(comments) if isinstance(comments, (int, float)) else 0,
                    'timestamp': timestamp,
                    'scraped_at': datetime.now().isoformat()
                })

            page_added = len(posts) - start_len
            logger(f" Found {page_added} posts on page {page + 1} (fetched {len(children)} children)")
            after = listing.get('after')
            if not after:
                logger("🚧 Reached end of results (no 'after' token).")
                break
            if page < pages - 1:
                time.sleep(delay)

        return posts
    
    def extract_posts(self, soup, logger=print, min_score=0):
        """
        Extract post information from BeautifulSoup object
        """
        posts = []
        
        post_selectors = [
            'div[data-subreddit]',
            'div.search-result',
            'div.thing',
            'div[data-context="search"]'
        ]
        
        for selector in post_selectors:
            post_containers = soup.select(selector)
            if post_containers:
                logger(f"🔧 Using selector: {selector} - Found {len(post_containers)} containers")
                break
        else:
            logger("No posts found with common selectors")
            post_containers = soup.find_all('div', class_=re.compile(r'search|post|thing'))
        
        for container in post_containers:
            try:
                post_data = self.extract_post_data(container)
                if not post_data or not post_data.get('title'):
                    continue
                try:
                    s = int(post_data.get('score', 0))
                except Exception:
                    s = 0
                if isinstance(min_score, int) and s < min_score:
                    continue
                posts.append(post_data)
            except Exception as e:
                logger(f"Error extracting post: {e}")
                continue
                
        return posts
    
    def extract_post_data(self, container):
        """
        Extract data from a single post container
        """
        title_elem = container.find('a', class_=re.compile(r'title|search-title'))
        if not title_elem:
            title_elem = container.find('a', href=re.compile(r'/r/.*/comments/'))
        
        title = title_elem.text.strip() if title_elem else 'No title'
        url = title_elem.get('href', '') if title_elem else ''
        
        if url and url.startswith('/'):
            url = f"https://reddit.com{url}"
        
        subreddit_elem = container.find('a', class_=re.compile(r'subreddit'))
        subreddit = subreddit_elem.text if subreddit_elem else container.get('data-subreddit', 'unknown')
        
        author_elem = container.find('a', class_=re.compile(r'author'))
        author = author_elem.text if author_elem else container.get('data-author', 'unknown')
        
        score_elem = container.find('div', class_=re.compile(r'score|likes'))
        score = self.clean_number(score_elem.text) if score_elem else 0
        
        comments_elem = container.find('a', class_=re.compile(r'comments|comment'))
        comments = self.extract_comment_count(comments_elem.text if comments_elem else '0')
        
        time_elem = container.find('time')
        timestamp = time_elem.get('datetime', '') if time_elem else ''
        
        return {
            'title': title,
            'url': url,
            'subreddit': subreddit.replace('r/', '') if subreddit else 'unknown',
            'author': author,
            'score': score,
            'comments': comments,
            'timestamp': timestamp,
            'scraped_at': datetime.now().isoformat()
        }
    
    def extract_comment_count(self, text):
        """
        Extract number of comments from text like '25 comments'
        """
        if not text:
            return 0
        
        numbers = re.findall(r'\d+', text)
        return int(numbers[0]) if numbers else 0
    
    def clean_number(self, text):
        """
        Clean numbers that might have 'k', 'm' suffixes
        """
        if not text:
            return 0
        
        text = text.strip().lower()
        
        if 'k' in text:
            number = re.findall(r'[\d.]+', text)
            if number:
                return int(float(number[0]) * 1000)
        
        if 'm' in text:
            number = re.findall(r'[\d.]+', text)
            if number:
                return int(float(number[0]) * 1000000)
        
        numbers = re.findall(r'\d+', text)
        return int(numbers[0]) if numbers else 0
    
    def save_to_csv(self, posts, filename=None, logger=print):
        """
        Save posts to CSV file
        """
        if not filename:
            timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
            filename = f'reddit_posts_{timestamp}.csv'
        
        df = pd.DataFrame(posts)
        df.to_csv(filename, index=False, encoding='utf-8')
        logger(f" Saved {len(posts)} posts to {filename}")
        return filename
    
    def save_to_json(self, posts, filename=None, logger=print):
        """
        Save posts to JSON file
        """
        if not filename:
            timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
            filename = f'reddit_posts_{timestamp}.json'

        with open(filename, 'w', encoding='utf-8') as f:
            json.dump(posts, f, indent=2, ensure_ascii=False)

        logger(f" Saved {len(posts)} posts to {filename}")
        return filename

def _cli_main():
    """Fallback CLI main if Tkinter is unavailable."""
    scraper = RedditWebScraper()
    keyword = input("Enter keyword to search: ").strip()
    subreddit = input("Enter subreddit (leave blank for all): ").strip() or None
    time_filter = (input("Time filter [hour/day/week/month/year/all] (default all): ").strip() or 'all').lower()
    if time_filter not in ['hour','day','week','month','year','all']:
        print("Invalid time filter, defaulting to 'all'.")
        time_filter = 'all'
    try:
        pages = int(input("Pages to scrape (default 3): ") or 3)
    except ValueError:
        pages = 3
    try:
        delay = int(input("Delay between requests in seconds (default 3): ") or 3)
    except ValueError:
        delay = 3
    try:
        min_score = int(input("Minimum post score to include (default 0): ") or 0)
    except ValueError:
        min_score = 0

    posts = scraper.search_reddit(keyword=keyword, subreddit=subreddit, pages=pages, delay=delay, time_filter=time_filter, min_score=min_score)

    if posts:
        csv_file = scraper.save_to_csv(posts)
        json_file = scraper.save_to_json(posts)
        print("\n SEARCH SUMMARY:")
        print(f"   Keyword: '{keyword}'")
        print(f"   Subreddit: r/{subreddit if subreddit else 'all'}")
        print(f"   Time filter: {time_filter}")
        print(f"   Minimum score: {min_score}")
        print(f"   Total posts found: {len(posts)}")
        print(f"   CSV file: {csv_file}")
        print(f"   JSON file: {json_file}")
    else:
        print("❌ No posts found. Try adjusting your search terms or check if Reddit is accessible.")


class ScraperApp:
    """Simple Tkinter UI to collect inputs and run the scraper."""
    def __init__(self, root):
        self.root = root
        root.title("Reddit Web Scraper")
        root.geometry("720x520")

        self.scraper = RedditWebScraper()
        self.running = False
        self.thread = None

        frm = ttk.Frame(root, padding=10)
        frm.pack(fill=tk.X)

        ttk.Label(frm, text="Keyword:").grid(row=0, column=0, sticky=tk.W, padx=(0, 6), pady=4)
        self.keyword_var = tk.StringVar()
        ttk.Entry(frm, textvariable=self.keyword_var, width=40).grid(row=0, column=1, sticky=tk.W, pady=4)

        ttk.Label(frm, text="Subreddit (optional):").grid(row=1, column=0, sticky=tk.W, padx=(0, 6), pady=4)
        self.subreddit_var = tk.StringVar()
        ttk.Entry(frm, textvariable=self.subreddit_var, width=40).grid(row=1, column=1, sticky=tk.W, pady=4)

        ttk.Label(frm, text="Time filter:").grid(row=2, column=0, sticky=tk.W, padx=(0, 6), pady=4)
        self.time_var = tk.StringVar(value='all')
        self.time_combo = ttk.Combobox(frm, textvariable=self.time_var, values=['hour','day','week','month','year','all'], width=12, state='readonly')
        self.time_combo.grid(row=2, column=1, sticky=tk.W, pady=4)

        ttk.Label(frm, text="Min score:").grid(row=2, column=2, sticky=tk.W, padx=(16, 6), pady=4)
        self.min_score_var = tk.StringVar(value="0")
        ttk.Spinbox(frm, from_=-10000, to=1000000, textvariable=self.min_score_var, width=8).grid(row=2, column=3, sticky=tk.W, pady=4)

        ttk.Label(frm, text="Pages:").grid(row=0, column=2, sticky=tk.W, padx=(16, 6), pady=4)
        self.pages_var = tk.StringVar(value="3")
        ttk.Spinbox(frm, from_=1, to=20, textvariable=self.pages_var, width=6).grid(row=0, column=3, sticky=tk.W, pady=4)

        ttk.Label(frm, text="Delay (sec):").grid(row=1, column=2, sticky=tk.W, padx=(16, 6), pady=4)
        self.delay_var = tk.StringVar(value="3")
        ttk.Spinbox(frm, from_=0, to=30, textvariable=self.delay_var, width=6).grid(row=1, column=3, sticky=tk.W, pady=4)

        btns = ttk.Frame(root, padding=(10, 4, 10, 8))
        btns.pack(fill=tk.X)
        self.run_btn = ttk.Button(btns, text="Run Scraper", command=self.on_run)
        self.run_btn.pack(side=tk.LEFT)
        self.stop_btn = ttk.Button(btns, text="Stop", command=self.on_stop, state=tk.DISABLED)
        self.stop_btn.pack(side=tk.LEFT, padx=(8, 0))

        self.log = ScrolledText(root, height=20, wrap=tk.WORD)
        self.log.pack(fill=tk.BOTH, expand=True, padx=10, pady=(0, 10))
        self._log("Ready. Enter a keyword and click 'Run Scraper'.")

    def _log(self, msg: str):
        timestamp = datetime.now().strftime('%H:%M:%S')
        self.log.configure(state=tk.NORMAL)
        self.log.insert(tk.END, f"[{timestamp}] {msg}\n")
        self.log.see(tk.END)
        self.log.configure(state=tk.DISABLED)

    def _logger(self, msg: str):
        self.root.after(0, self._log, msg)

    def on_run(self):
        if self.running:
            return
        keyword = self.keyword_var.get().strip()
        if not keyword:
            messagebox.showwarning("Missing keyword", "Please enter a keyword to search.")
            return
        subreddit = self.subreddit_var.get().strip() or None
        time_filter = (self.time_var.get() or 'all').lower()
        try:
            pages = int(self.pages_var.get() or 3)
            delay = int(self.delay_var.get() or 3)
            min_score = int(self.min_score_var.get() or 0)
        except ValueError:
            messagebox.showerror("Invalid input", "Pages and Delay must be integers.")
            return

        self.running = True
        self.run_btn.configure(state=tk.DISABLED)
        self.stop_btn.configure(state=tk.NORMAL)
        self._log("Starting scraper...")

        def task():
            try:
                posts = self.scraper.search_reddit(keyword=keyword, subreddit=subreddit, pages=pages, delay=delay, time_filter=time_filter, logger=self._logger, min_score=min_score)
                if posts:
                    csv_file = self.scraper.save_to_csv(posts, logger=self._logger)
                    json_file = self.scraper.save_to_json(posts, logger=self._logger)
                    self._logger("\n SEARCH SUMMARY:")
                    self._logger(f"   Keyword: '{keyword}'")
                    self._logger(f"   Subreddit: r/{subreddit if subreddit else 'all'}")
                    self._logger(f"   Time filter: {time_filter}")
                    self._logger(f"   Total posts found: {len(posts)}")
                    self._logger(f"   CSV file: {csv_file}")
                    self._logger(f"   JSON file: {json_file}")
                    self._logger("\n FIRST 5 POSTS:")
                    for i, post in enumerate(posts[:5], 1):
                        self._logger(f"   {i}. {post['title'][:80]}...")
                        self._logger(f"       Score: {post['score']} |  Comments: {post['comments']}")
                        self._logger(f"       Author: {post['author']} |  Date: {post['timestamp'][:10]}")
                        self._logger(f"       URL: {post['url'][:80]}...")
                        self._logger("")
                else:
                    self._logger("No posts found. Try adjusting your search terms or check if Reddit is accessible.")
            except Exception as e:
                self._logger(f"Unexpected error: {e}")
            finally:
                self.root.after(0, self._on_task_done)

        self.thread = threading.Thread(target=task, daemon=True)
        self.thread.start()

    def _on_task_done(self):
        self.running = False
        self.run_btn.configure(state=tk.NORMAL)
        self.stop_btn.configure(state=tk.DISABLED)
        self._log("Done.")

    def on_stop(self):

        if self.running:
            self._log("Stop requested. Please wait for the current request to finish.")

if __name__ == "__main__":
    if tk is None:
        _cli_main()
    else:
        root = tk.Tk()
        try:
            style = ttk.Style()
            if 'vista' in style.theme_names():
                style.theme_use('vista')
            elif 'clam' in style.theme_names():
                style.theme_use('clam')
        except Exception:
            pass
        app = ScraperApp(root)
        root.mainloop()