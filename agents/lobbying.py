"""Lobbying agent: finds quarterly lobbying reports that name each tracked bill (LDA.gov)."""
import time
from common import SPOKEN, TODAY, bills, fetch, first_year, key, mentions, write

FIELDS = ["date_saved", "congress", "bill", "year", "quarter", "client", "lobbying_firm", "report_total",
          "issue_area", "what_they_wrote", "posted", "link"]

def main():
    k = key("LDA_API_KEY")
    headers = {"Authorization": "Token " + k} if k else {}
    pause = 0.6 if k else 4.5  # the site allows 120 requests a minute with a key, 15 without
    print("Using your LDA key." if k else "No LDA key found, so running at the slower public speed.")
    rows, tracked = [], bills()
    for b in tracked:
        kind, number = b["bill"].split()
        spoken = SPOKEN[kind]
        found = {}
        for year in (first_year(b["congress"]), first_year(b["congress"]) + 1):
            page = 1
            while True:
                d = fetch("https://lda.gov/api/v1/filings/", {"filing_year": year, "page": page, "page_size": 25,
                          "filing_specific_lobbying_issues": f'"{spoken} {number}" OR "{spoken}{number}" OR "{kind} {number}"'}, headers)
                time.sleep(pause)
                for f in d.get("results", []):
                    if not str(f.get("filing_type", "")).startswith("Q"):
                        continue  # quarterly activity reports only
                    hits = [a for a in f.get("lobbying_activities") or [] if mentions(b["bill"], a.get("description"))]
                    if not hits:
                        continue
                    who = (f["client"]["name"], f["registrant"]["name"], year, f.get("filing_period"))
                    # an amended report replaces the earlier one
                    if who in found and found[who]["posted"] >= (f.get("dt_posted") or ""):
                        continue
                    found[who] = {"date_saved": TODAY, "congress": b["congress"], "bill": b["bill"], "year": year,
                        "quarter": f.get("filing_period_display", ""), "client": who[0], "lobbying_firm": who[1],
                        "report_total": f.get("income") or f.get("expenses") or "",
                        "issue_area": "; ".join(sorted({a.get("general_issue_code_display", "") for a in hits})),
                        "what_they_wrote": " | ".join(" ".join(a["description"].split()) for a in hits)[:600],
                        "posted": f.get("dt_posted") or "", "link": f.get("filing_document_url") or ""}
                if not d.get("next"):
                    break
                page += 1
        rows += found.values()
        print(f"{b['bill']}: {len(found)} reports", flush=True)
    write("lobbying.csv", FIELDS, rows)
    print(f"Saved {len(rows)} reports. {len({r['bill'] for r in rows})} of {len(tracked)} bills were named in at least one.")

if __name__ == "__main__":
    main()
