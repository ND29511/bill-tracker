"""One-time collection: 50 more bills spread across different stages."""
import collect

WANT = {"law": 12, "both": 8, "one": 15, "committee": 15}

def guess(text):
    """First guess from the latest action, used only to pick which bills to look up."""
    if "Became Public Law" in text: return "law"
    if "Presented to President" in text or "Cleared for White House" in text: return "both"
    if "Received in the Senate" in text or "Received in the House" in text or "Held at the desk" in text: return "one"
    if "Referred to" in text: return "committee"

def main():
    congress = 119
    have = {r["bill"] for r in collect.load()}
    picked = {k: [] for k in WANT}
    offset = 0
    while any(len(picked[k]) < n for k, n in WANT.items()):
        page = collect.get(f"bill/{congress}", limit=250, offset=offset, sort="updateDate desc")
        for item in page["bills"]:
            stage = guess((item.get("latestAction") or {}).get("text", ""))
            if (stage and item["type"] in ("HR", "S") and len(picked[stage]) < WANT[stage]
                    and f"{item['type']} {item['number']}" not in have):
                picked[stage].append(item)
        offset += 250
        if not page.get("pagination", {}).get("next"):
            break
    print({k: len(v) for k, v in picked.items()})
    collect.save([collect.bill_row(congress, i["type"], i["number"]) for v in picked.values() for i in v])

if __name__ == "__main__":
    main()
