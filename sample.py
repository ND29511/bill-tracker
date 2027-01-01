"""Repair tool: completes older rows that are missing fields."""
import collect

def main():
    """Fill in bills saved before committees were split by chamber."""
    missing = [r for r in collect.load() if r.get("committees") and not (r.get("house_committees") or r.get("senate_committees"))]
    collect.save([collect.bill_row(r["congress"], *r["bill"].split()) for r in missing])

if __name__ == "__main__":
    main()
