"""Money agent: how much each current member of Congress has raised, and how much came from PACs (FEC)."""
import time
from common import TODAY, bills, fetch, first_year, key, read, write

FIELDS = ["date_saved", "cycle", "bioguide", "name", "party", "state", "district", "chamber", "fec_id",
          "total_raised", "from_pacs", "reported_through"]
MEMBERS = "https://unitedstates.github.io/congress-legislators/legislators-current.json"

def main():
    cycle = max(first_year(b["congress"]) for b in bills()) + 1
    people = {}
    for p in fetch(MEMBERS):
        t = p["terms"][-1]
        letter = "S" if t["type"] == "sen" else "H"
        for fid in p["id"].get("fec", []):
            if fid.startswith(letter):
                people[fid] = (p, t)
    ids, best = list(people), {}
    for i in range(0, len(ids), 50):
        page = 1
        while True:
            d = fetch("https://api.open.fec.gov/v1/candidates/totals/", {"candidate_id": ids[i:i + 50], "cycle": cycle,
                      "election_full": "false", "per_page": 100, "page": page}, {"X-Api-Key": key("CONGRESS_API_KEY")})
            for r in d["results"]:
                if i == 0 and page == 1 and not best and "other_political_committee_contributions" not in r:
                    raise SystemExit("FEC has renamed the PAC field. Fields now: " + ", ".join(sorted(r)))
                p, t = people[r["candidate_id"]]
                row = {"date_saved": TODAY, "cycle": cycle, "bioguide": p["id"]["bioguide"],
                    "name": p["name"].get("official_full") or p["name"]["first"] + " " + p["name"]["last"],
                    "party": t["party"][0], "state": t["state"], "district": t.get("district", ""),
                    "chamber": "Senate" if t["type"] == "sen" else "House", "fec_id": r["candidate_id"],
                    "total_raised": r.get("receipts"), "from_pacs": r.get("other_political_committee_contributions"),
                    "reported_through": (r.get("coverage_end_date") or "")[:10]}
                old = best.get(row["bioguide"])
                if not old or (row["total_raised"] or 0) > (old["total_raised"] or 0):
                    best[row["bioguide"]] = row
            if page >= d["pagination"]["pages"]:
                break
            page += 1
        time.sleep(1)
    keep = [r for r in read("money.csv") if r["date_saved"] != TODAY]
    write("money.csv", FIELDS, keep + list(best.values()))
    print(f"Saved {len(best)} of {len({p['id']['bioguide'] for p, _ in people.values()})} members for the {cycle} cycle.")

if __name__ == "__main__":
    main()
