"""Bill agent: saves a daily snapshot of recently updated bills from Congress.gov."""
import csv, datetime, json, os, urllib.error, urllib.parse, urllib.request

FIELDS = ["date_saved", "congress", "bill", "title", "sponsor", "sponsor_party",
          "cosponsors_d", "cosponsors_r", "cosponsors_other", "committees",
          "latest_action_date", "latest_action", "became_law"]

def get(path, **params):
    url = f"https://api.congress.gov/v3/{path}?" + urllib.parse.urlencode({"format": "json", **params})
    req = urllib.request.Request(url, headers={
        "X-Api-Key": os.environ["CONGRESS_API_KEY"].strip(),
        "User-Agent": "bill-tracker/1.0"})
    try:
        with urllib.request.urlopen(req, timeout=60) as r:
            return json.load(r)
    except urllib.error.HTTPError as e:
        reason = e.read(500).decode("utf-8", "replace")
        raise SystemExit(f"Congress.gov refused the request ({e.code}): {reason}")

def all_cosponsors(path):
    found, offset = [], 0
    while True:
        page = get(path + "/cosponsors", limit=250, offset=offset)
        found += page.get("cosponsors", [])
        offset += 250
        if not page.get("pagination", {}).get("next"):
            return found

def main(limit=50):
    today = datetime.date.today()
    # A new Congress starts on January 3 of each odd year.
    congress = ((today - datetime.timedelta(days=2)).year - 1789) // 2 + 1
    rows = []
    for item in get(f"bill/{congress}", limit=limit, sort="updateDate desc")["bills"]:
        path = f"bill/{congress}/{item['type'].lower()}/{item['number']}"
        bill = get(path)["bill"]
        sponsor = (bill.get("sponsors") or [{}])[0]
        parties = [c.get("party") for c in all_cosponsors(path)]
        committees = get(path + "/committees").get("committees", [])
        action = bill.get("latestAction", {})
        rows.append({
            "date_saved": today.isoformat(), "congress": congress,
            "bill": f"{item['type']} {item['number']}", "title": bill.get("title", ""),
            "sponsor": sponsor.get("fullName", ""), "sponsor_party": sponsor.get("party", ""),
            "cosponsors_d": parties.count("D"), "cosponsors_r": parties.count("R"),
            "cosponsors_other": len(parties) - parties.count("D") - parties.count("R"),
            "committees": "; ".join(c.get("name", "") for c in committees),
            "latest_action_date": action.get("actionDate", ""), "latest_action": action.get("text", ""),
            "became_law": "yes" if bill.get("laws") else "no"})

    # Keep every day's snapshot: this history is the training data later.
    old = []
    if os.path.exists("data/history.csv"):
        with open("data/history.csv", newline="", encoding="utf-8") as f:
            old = [r for r in csv.DictReader(f) if r["date_saved"] != today.isoformat()]
    os.makedirs("data", exist_ok=True)
    with open("data/history.csv", "w", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, FIELDS)
        w.writeheader()
        w.writerows(old + rows)
    print(f"Saved {len(rows)} bills.")

if __name__ == "__main__":
    main()
