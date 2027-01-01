"""Statements agent: finds where each tracked bill comes up in the Congressional Record, and who spoke (GovInfo)."""
import html, re, time, urllib.request
from common import SPOKEN, TODAY, bills, fetch, first_year, key, mentions, write

FIELDS = ["date_saved", "congress", "bill", "date", "title", "kind", "speakers", "link"]
ROUTINE = re.compile(r"daily digest|public bills and resolutions|additional (co)?sponsors|introduction of bills|constitutional authority"
                     r"|reports of committees|measures (referred|placed|read|discharged)|message[s]? from|enrolled bill|bills? presented"
                     r"|text of amendments|presented to the president|committee meetings|congressional program|announcement by the|amendments submitted|executive communications|senate bills? referred|statements on introduced", re.I)

def page_text(pid, gid):
    """The printed page itself, used to confirm it names the bill. Blank if it cannot be read."""
    for attempt in range(3):
        try:
            req = urllib.request.Request(f"https://www.govinfo.gov/content/pkg/{pid}/html/{gid}.htm", headers={"User-Agent": "bill-tracker/1.0"})
            with urllib.request.urlopen(req, timeout=60) as r:
                return " ".join(html.unescape(re.sub(r"<[^>]+>", " ", r.read().decode("utf-8", "replace"))).split())
        except OSError:
            time.sleep(5 * (attempt + 1))
    return ""

plain = lambda t: re.sub(r"[^a-z0-9]+", " ", t.lower()).strip()

def main():
    headers = {"X-Api-Key": key("CONGRESS_API_KEY")}
    rows, tracked, seen, pages, dropped, unread = [], bills(), {}, {}, 0, 0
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
                people, about = "", False
                if not routine:
                    if gid not in pages:
                        pages[gid] = page_text(pid, gid)
                        time.sleep(0.2)
                    about = mentions(b["bill"], title) or (len(plain(b["title"])) > 12 and plain(b["title"]) in plain(title))
                    if not pages[gid]:
                        unread += 1
                    elif not about and not mentions(b["bill"], pages[gid]):
                        dropped += 1  # the search matched loosely; the page never names this bill
                        continue
                    if gid not in seen:
                        s = fetch(f"https://api.govinfo.gov/packages/{pid}/granules/{gid}/summary", headers=headers)
                        seen[gid] = "; ".join(f"{m.get('memberName')} ({m.get('party')}-{m.get('state')})"
                                              for m in s.get("members") or [] if m.get("role") == "SPEAKING")
                        time.sleep(0.3)
                    people = seen[gid]
                rows.append({"date_saved": TODAY, "congress": b["congress"], "bill": b["bill"], "date": r.get("dateIssued", ""),
                    "title": title, "kind": "routine listing" if routine else "about this bill" if about else "mentions it", "speakers": people,
                    "link": f"https://www.govinfo.gov/app/details/{pid}" + (f"/{gid}" if gid else "")})
            new = d.get("offsetMark")
            mark = new if results and len(results) == 100 and new != mark else None
            time.sleep(0.3)
    write("statements.csv", FIELDS, rows)
    main_ones = [r for r in rows if r["kind"] == "about this bill"]
    print(f"Saved {len(rows)} entries: {len(main_ones)} about a bill, covering {len({r['bill'] for r in main_ones})} of {len(tracked)} bills.")
    print(f"Dropped {dropped} loose matches. {unread} pages could not be read.")

if __name__ == "__main__":
    main()
