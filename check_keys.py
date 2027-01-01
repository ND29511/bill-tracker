"""Checks that each saved key works. Makes one small request per source and saves nothing."""
import json, os, re, urllib.error, urllib.parse, urllib.request

def key(name):
    return os.environ.get(name, "").strip(" .,;:'\"<>()[]\n\t")

# source, secret name, address, how the key is sent
CHECKS = [
    ("Congress.gov", "CONGRESS_API_KEY", "https://api.congress.gov/v3/bill/119?format=json&limit=1", "header"),
    ("FEC (PAC money)", "CONGRESS_API_KEY", "https://api.open.fec.gov/v1/candidates/?per_page=1", "header"),
    ("GovInfo (floor statements)", "CONGRESS_API_KEY", "https://api.govinfo.gov/collections", "header"),
    ("Regulations.gov", "CONGRESS_API_KEY", "https://api.regulations.gov/v4/documents?page%5Bsize%5D=5", "header"),
    ("LDA.gov (lobbying)", "LDA_API_KEY", "https://lda.gov/api/v1/filings/?filing_year=2026&page_size=1", "token"),
    ("Census (districts)", "CENSUS_API_KEY", "https://api.census.gov/data/2023/acs/acs5?get=NAME&for=us:1", "query"),
]

def check(secret, url, how):
    k = key(secret)
    if not k:
        return f"NO KEY: {secret} is missing or blank"
    headers = {"User-Agent": "bill-tracker/1.0", "Accept": "application/json"}
    if how == "header":
        headers["X-Api-Key"] = k
    elif how == "token":
        headers["Authorization"] = "Token " + k
    else:
        url += "&key=" + urllib.parse.quote(k, safe="")
    try:
        with urllib.request.urlopen(urllib.request.Request(url, headers=headers), timeout=60) as r:
            text = r.read().decode("utf-8", "replace")
        json.loads(text)
        return "WORKS"
    except urllib.error.HTTPError as e:
        why = {401: "key refused", 403: "key refused", 429: "too many requests, try later"}.get(e.code, "site error")
        return f"FAILED: {why} ({e.code})"
    except ValueError:  # Census answers a bad key with a web page, not data
        said = " ".join(re.sub(r"<(style|script).*?</\1>|<[^>]+>", " ", text, flags=re.S | re.I).split()).replace(k, "[key]")[:160]
        shape = "looks right" if re.fullmatch(r"[0-9a-f]{40}", k) else f"looks wrong: expected 40 letters and numbers, found {len(k)} characters"
        return f"FAILED: key format {shape}. Site said: {said}"
    except Exception as e:  # never print the address, because it can hold a key
        return f"FAILED: could not connect ({type(e).__name__})"

def main():
    results = [(name, check(secret, url, how)) for name, secret, url, how in CHECKS]
    for name, result in results:
        print(f"{name}: {result}")
    if any(r != "WORKS" for _, r in results):
        raise SystemExit(1)

if __name__ == "__main__":
    main()
