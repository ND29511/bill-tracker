"""Statements agent: finds where each tracked bill comes up in the Congressional Record, and who spoke (GovInfo)."""
import re, time
from common import SPOKEN, TODAY, bills, fetch, first_year, key, write

FIELDS = ["date_saved", "congress", "bill", "date", "title", "kind", "speakers", "link"]
ROUTINE = re.compile(r"daily digest|public bills and resolutions|additional (co)?sponsors|introduction of bills|constitutional authority"
                     r"|reports of committees|measures (referred|placed|read|discharged)|message[s]? from|enrolled bill|bills? presented"
                     r"|text of amendments|amendments submitted|executive communications|senate bills? referred|statements on introduced", re.I)

def main():
    headers = {"X-Api-Key": key("CONGRESS_API_KEY")}
    rows, tracked, seen = [], bills(), {}
    for b in tracked:
        kind, number = b["bill"].split()
        y = first_year(b["congress"])
        mark = "*"
        while mark:
            d = fetch("https://api.govinfo.gov/search", headers=headers, body={"pageSize": "100", "offsetMark": mark,
                "query": f'collection:CREC AND "{SPOKEN[kind]} {number}" AND publishdate:range({y}-01-03,{y + 2}-01-03)',
                "sorts": [{"field": "publishdate", "sortOrder": "DESC"}]})
            results = d.get("results") or []
            for r in results:
                title, gid, pid = r.get("title") or "", r.get("granuleId"), r.get("packageId")
                routine = bool(ROUTINE.search(title)) or not gid
                people = ""
                if not routine:
                    if gid not in seen:
                        s = fetch(f"https://api.govinfo.gov/packages/{pid}/granules/{gid}/summary", headers=headers)
                        seen[gid] = "; ".join(f"{m.get('memberName')} ({m.get('party')}-{m.get('state')})"
                                              for m in s.get("members") or [] if m.get("role") == "SPEAKING")
                        time.sleep(0.3)
                    people = seen[gid]
                rows.append({"date_saved": TODAY, "congress": b["congress"], "bill": b["bill"], "date": r.get("dateIssued", ""),
                    "title": title, "kind": "routine listing" if routine else "floor text", "speakers": people,
                    "link": f"https://www.govinfo.gov/app/details/{pid}" + (f"/{gid}" if gid else "")})
            new = d.get("offsetMark")
            mark = new if results and len(results) == 100 and new != mark else None
            time.sleep(0.3)
    write("statements.csv", FIELDS, rows)
    floor = [r for r in rows if r["kind"] == "floor text"]
    print(f"Saved {len(rows)} mentions: {len(floor)} floor texts covering {len({r['bill'] for r in floor})} of {len(tracked)} bills.")

if __name__ == "__main__":
    main()
