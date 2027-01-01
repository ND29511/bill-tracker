"""District agent: basic facts about every congressional district (Census, American Community Survey 5-year)."""
from common import TODAY, fetch, key, write

YEAR = 2024
# our column, Census code, words its official label must contain. A mismatch stops the run.
WANT = [("people", "DP05_0001E", ["Total population"]),
        ("median_age", "DP05_0018E", ["Median age"]),
        ("median_household_income", "DP03_0062E", ["Median household income"]),
        ("unemployment_percent", "DP03_0009PE", ["Unemployment Rate"]),
        ("no_health_insurance_percent", "DP03_0099PE", ["No health insurance coverage"]),
        ("poverty_percent", "DP03_0128PE", ["PERCENTAGE OF FAMILIES AND PEOPLE", "All people"]),
        ("bachelors_or_higher_percent", "DP02_0068PE", ["Bachelor's degree or higher"])]

def main():
    k = key("CENSUS_API_KEY")
    if not k:
        raise SystemExit("CENSUS_API_KEY is missing or blank in GitHub Secrets.")
    base = f"https://api.census.gov/data/{YEAR}/acs/acs5/profile"
    for name, code, words in WANT:
        label = fetch(f"{base}/variables/{code}.json", {"key": k})["label"]
        if not all(w.lower() in label.lower() for w in words):
            raise SystemExit(f"{code} is not {name} in {YEAR}. Census calls it: {label}")
    table = fetch(base, {"get": "NAME," + ",".join(c for _, c, _ in WANT), "for": "congressional district:*", "key": k})
    head, rows = table[0], []
    for line in table[1:]:
        r = dict(zip(head, line))
        row = {"date_saved": TODAY, "survey_year": YEAR, "district": r["NAME"], "state_code": r["state"],
               "district_number": r["congressional district"]}
        for name, code, _ in WANT:
            v = r[code]
            row[name] = "" if v is None or float(v) < 0 else v  # Census uses negative numbers for "no estimate"
        rows.append(row)
    write("districts.csv", ["date_saved", "survey_year", "district", "state_code", "district_number"] + [w[0] for w in WANT], rows)
    print(f"Saved {len(rows)} districts.")

if __name__ == "__main__":
    main()
