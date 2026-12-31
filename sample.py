"""Repair tool: completes older rows with missing fields."""
import collect

def main():
    """Fill in bills saved before the passed_house and passed_senate fields existed."""
    missing = [r for r in collect.load() if not r.get("passed_house")]
    collect.save([collect.bill_row(r["congress"], *r["bill"].split()) for r in missing])

if __name__ == "__main__":
    main()
