"""Shared helpers for the agents. Every value saved comes from an official source; nothing is guessed."""
import csv, datetime, json, os, re, time, urllib.error, urllib.parse, urllib.request

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
TODAY = datetime.date.today().isoformat()

def key(name):
    k = os.environ.get(name, "").strip()
    if name == "CENSUS_API_KEY":  # always 40 characters; drop stray punctuation picked up when pasting
        k = k.strip(" .,;:'\"<>()[]")
    return k

def fetch(url, params=None, headers=None, body=None, tries=5):
    """Get JSON, waiting and retrying when a site is busy. Errors never show the address, because it can hold a key."""
    if params:
        url += "?" + urllib.parse.urlencode(params, doseq=True)
    h = {"User-Agent": "bill-tracker/1.0", "Accept": "application/json", **(headers or {})}
    data = None
    if body is not None:
        data, h["Content-Type"] = json.dumps(body).encode(), "application/json"
    site = urllib.parse.urlparse(url).netloc
    for attempt in range(tries):
        try:
            with urllib.request.urlopen(urllib.request.Request(url, data=data, headers=h), timeout=90) as r:
                return json.load(r)
        except urllib.error.HTTPError as e:
            if (e.code < 500 and e.code != 429) or attempt == tries - 1:
                raise SystemExit(f"{site} refused the request ({e.code})") from None
            wait = e.headers.get("Retry-After", "")
            time.sleep(min(int(wait), 120) if wait.isdigit() else 15 * (attempt + 1))
        except ValueError:
            raise SystemExit(f"{site} did not send data back. The key may be wrong or not active yet.") from None
        except OSError:
            if attempt == tries - 1:
                raise SystemExit(f"Could not reach {site}") from None
            time.sleep(15 * (attempt + 1))

def read(name):
    path = os.path.join(ROOT, "data", name)
    if not os.path.exists(path):
        return []
    with open(path, newline="", encoding="utf-8") as f:
        return list(csv.DictReader(f))

def write(name, fields, rows):
    with open(os.path.join(ROOT, "data", name), "w", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, fields)
        w.writeheader()
        w.writerows(rows)

def bills():
    """The newest saved row for each tracked bill."""
    latest = {}
    for r in read("history.csv"):
        latest[(r["congress"], r["bill"])] = r
    return list(latest.values())

WRITTEN = {"HR": r"H\.?\s*R\.?", "S": r"S\.?", "HRES": r"H\.?\s*Res\.?", "SRES": r"S\.?\s*Res\.?",
           "HJRES": r"H\.?\s*J\.?\s*Res\.?", "SJRES": r"S\.?\s*J\.?\s*Res\.?",
           "HCONRES": r"H\.?\s*Con\.?\s*Res\.?", "SCONRES": r"S\.?\s*Con\.?\s*Res\.?"}
SPOKEN = {"HR": "H.R.", "S": "S.", "HRES": "H. Res.", "SRES": "S. Res.", "HJRES": "H.J. Res.", "SJRES": "S.J. Res.",
          "HCONRES": "H. Con. Res.", "SCONRES": "S. Con. Res."}

def mentions(bill, text):
    """True only when the text names this exact bill number, such as H.R. 2159 and not H.R. 21590."""
    kind, number = bill.split()
    return re.search(rf"(?<![A-Za-z.]){WRITTEN[kind]}\s*{number}(?!\d)", text or "", re.I) is not None

def first_year(congress):
    return 1787 + 2 * int(congress)
