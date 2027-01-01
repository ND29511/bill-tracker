"""Bill agent: saves a daily snapshot of recently updated bills from Congress.gov."""
import csv, datetime, json, os, time, urllib.error, urllib.parse, urllib.request

FIELDS = ["date_saved", "congress", "bill", "title", "sponsor", "sponsor_party",
          "cosponsors_d", "cosponsors_r", "cosponsors_other", "committees",
          "latest_action_date", "latest_action", "became_law",
          "passed_house", "passed_senate",
          "house_committees", "senate_committees"]

def get(path, **params):
    url = f"https://api.congress.gov/v3/{path}?" + urllib.parse.urlencode({"format": "json", **params})
    req = urllib.request.Request(url, headers={
        "X-Api-Key": os.environ["CONGRESS_API_KEY"].strip(),
        "User-Agent": "bill-tracker/1.0"})
    for attempt in range(4):
        try:
            with urllib.request.urlopen(req, timeout=60) as r:
                return json.load(r)
        except urllib.error.HTTPError as e:
            if e.code < 500 and e.code != 429 or attempt == 3:
                reason = e.read(500).decode("utf-8", "replace")
                raise SystemExit(f"Congress.gov refused the request ({e.code}): {reason}")
        except (TimeoutError, urllib.error.URLError):
            if attempt == 3:
                raise
        time.sleep(10 * (attempt + 1))

def all_cosponsors(path):
    found, offset = [], 0
    while True:
        page = get(path + "/cosponsors", limit=250, offset=offset)
        found += page.get("cosponsors", [])
        offset += 250
        if not page.get("pagination", {}).get("next"):
            return found

def passed(actions, chamber, became_law):
    """True if the official action list shows this chamber passed the bill."""
    other = "Senate" if chamber == "House" else "House"
    marks = [f"Passed/agreed to in {chamber}", f"Passed {chamber}", f"Received in the {other}"]
    if chamber == "House":
        marks.append("On passage Passed")
    return became_law or any(m in a.get("text", "") for a in actions for m in marks)

def bill_row(congress, kind, number):
    path = f"bill/{congress}/{kind.lower()}/{number}"
    bill = get(path)["bill"]
    sponsor = (bill.get("sponsors") or [{}])[0]
    parties = [c.get("party") for c in all_cosponsors(path)]
    committees = get(path + "/committees").get("committees", [])
    actions = get(path + "/actions", limit=250).get("actions", [])
    action = bill.get("latestAction", {})
    law = bool(bill.get("laws"))
    return {
        "date_saved": datetime.date.today().isoformat(), "congress": congress,
        "bill": f"{kind} {number}", "title": bill.get("title", ""),
        "sponsor": sponsor.get("fullName", ""), "sponsor_party": sponsor.get("party", ""),
        "cosponsors_d": parties.count("D"), "cosponsors_r": parties.count("R"),
        "cosponsors_other": len(parties) - parties.count("D") - parties.count("R"),
        "committees": "; ".join(c.get("name", "") for c in committees),
        "house_committees": "; ".join(c.get("name", "") for c in committees if c.get("chamber") == "House"),
        "senate_committees": "; ".join(c.get("name", "") for c in committees if c.get("chamber") == "Senate"),
        "latest_action_date": action.get("actionDate", ""), "latest_action": action.get("text", ""),
        "became_law": "yes" if law else "no",
        "passed_house": "yes" if passed(actions, "House", law) else "no",
        "passed_senate": "yes" if passed(actions, "Senate", law) else "no"}

def current_congress():
    # A new Congress starts on January 3 of each odd year.
    return ((datetime.date.today() - datetime.timedelta(days=2)).year - 1789) // 2 + 1

def load():
    if not os.path.exists("data/history.csv"):
        return []
    with open("data/history.csv", newline="", encoding="utf-8") as f:
        return list(csv.DictReader(f))

def save(rows):
    """Add rows to the history. Only the same bill saved on the same day is replaced."""
    key = lambda r: (r["date_saved"], str(r["congress"]), r["bill"])
    new = {key(r) for r in rows}
    old = [r for r in load() if key(r) not in new]
    os.makedirs("data", exist_ok=True)
    with open("data/history.csv", "w", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, FIELDS)
        w.writeheader()
        w.writerows(old + rows)
    print(f"Saved {len(rows)} bills.")

def main(limit=50):
    congress = current_congress()
    items = get(f"bill/{congress}", limit=limit, sort="updateDate desc")["bills"]
    save([bill_row(congress, i["type"], i["number"]) for i in items])

if __name__ == "__main__":
    main()
