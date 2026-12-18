import re, ssl, json, urllib.request
from concurrent.futures import ThreadPoolExecutor

ctx = ssl._create_unverified_context()
HEADERS = {"User-Agent": "Mozilla/5.0 (UTO-Jobs-Harvester/1.0)"}

def fetch_text(url):
    req = urllib.request.Request(url, headers=HEADERS)
    with urllib.request.urlopen(req, timeout=15, context=ctx) as r:
        return r.read().decode("utf-8", errors="ignore")

def clean_name(raw):
    # Strip suffixes like "India", "Private Limited", "Technologies" so ATS slugs match!
    s = re.sub(r'\b(private limited|pvt\.?\s*ltd\.?|limited|ltd\.?|inc\.?|corp\.?|india|technologies|technology|solutions|services|labs|global)\b', '', raw, flags=re.I)
    s = re.sub(r'[^a-zA-Z0-9\s\-\.]', '', s).strip()
    return re.sub(r'\s+', ' ', s)

companies = set()

# 1. Load existing india_companies.txt and clean suffixes for better ATS hit rates
try:
    with open("india_companies.txt", "r", encoding="utf-8") as f:
        for line in f:
            line = line.strip()
            if line and not line.startswith("#"):
                companies.add(line)
                cleaned = clean_name(line)
                if len(cleaned) >= 3:
                    companies.add(cleaned)
except FileNotFoundError:
    pass

# 2. Pull 1,500+ Indian Startups & Tech Companies from open GitHub datasets
sources = [
    "https://githubusercontent.com",
    "https://githubusercontent.com"
]

def scrape_csv_names(url):
    found = set()
    try:
        text = fetch_text(url)
        for line in text.splitlines()[1:1500]:
            cols = [c.strip('" ') for c in line.split(",")]
            for col in cols[:3]:
                if 3 <= len(col) <= 35 and not col.isdigit() and "/" not in col and "-" not in col[:4]:
                    c = clean_name(col)
                    if 3 <= len(c) <= 30:
                        found.add(c)
    except Exception:
        pass
    return found

# 3. High-Yield Verified ATS Slugs (Greenhouse / Lever / Ashby / SmartRecruiters)
verified_ats_slugs = [
    "razorpay", "phonepe", "swiggy", "zomato", "meesho", "zepto", "blinkit", "nykaa",
    "lenskart", "urbancompany", "delhivery", "shiprocket", "udaan", "moglix", "ofbusiness",
    "zetwerk", "browserstack", "postman", "chargebee", "freshworks", "druva", "clevertap",
    "moengage", "webengage", "gupshup", "yellowai", "koreai", "uniphore", "observeai",
    "sprinto", "scrut", "hasura", "lambdatest", "whatfix", "wingify", "leadsquared",
    "darwinbox", "kissflow", "icertis", "highradius", "amagi", "atlan", "sirionlabs",
    "mindtickle", "sprinklr", "tekion", "innovaccer", "practo", "pharmeasy", "1mg",
    "curefit", "healthifyme", "truemeds", "makemytrip", "ixigo", "oyorooms", "nobroker",
    "livspace", "atherenergy", "spinny", "cars24", "cardekho", "groww", "zerodha",
    "cred", "pinelabs", "juspay", "cashfree", "payu", "mobikwik", "slice", "jupiter",
    "niyo", "khatabook", "navi", "policybazaar", "acko", "digit", "cleartax", "perfios",
    "setu", "decentro", "fibe", "onecard", "signzy", "hyperverge", "idfy", "yubi",
    "onsurity", "plumhq", "loophealth", "sarvamai", "krutrim", "fractal", "tigeranalytics",
    "latentview", "tredence", "qureai", "pixxel", "skyroot", "ideaforge", "yulu",
    "zypp", "statiq", "keka", "greythr", "peoplestrong", "hackerearth", "hackerrank",
    "interviewbit", "scaler", "testbook", "adda247", "physicswallah", "unacademy",
    "upgrad", "eruditus", "classplus", "teachmint", "dream11", "games24x7", "mpl",
    "winzo", "pocketfm", "pratilipi", "kukufm", "sharechat", "inmobi", "glance",
    "wakefit", "furlenco", "rentomojo", "pepperfry", "caratlane", "bluestone",
    "blackbuck", "locus", "fareye", "loginext", "unicommerce", "increff", "shadowfax",
    "xpressbees", "porter", "rapido", "redbus", "cleartrip", "awfis", "indiqube",
    "squareyards", "anarock", "rubrik", "cohesity", "zscaler", "okta", "twilio",
    "mongodb", "elastic", "confluent", "hashicorp", "airtable", "miro", "canva",
    "databricks", "stripe", "cloudflare", "gitlab", "uber", "airbnb", "coinbase",
    "robinhood", "airwallex", "deel", "adyen", "revolut", "wise", "monzo", "atlassian",
    "intuit", "adobe", "salesforce", "servicenow", "nvidia", "qualcomm", "broadcom",
    "cisco", "arista", "paloaltonetworks", "crowdstrike", "fortinet", "splunk",
    "datadog", "snowflake", "palantir", "workday", "sap", "oracle", "vmware", "netapp"
]

for slug in verified_ats_slugs:
    companies.add(slug)

with ThreadPoolExecutor(max_workers=4) as pool:
    for res in pool.map(scrape_csv_names, sources):
        companies.update(res)

sorted_list = sorted(c for c in companies if len(c) >= 3)
with open("india_companies.txt", "w", encoding="utf-8") as f:
    f.write("\n".join(sorted_list) + "\n")

print(f"✅ FAST EXPAND COMPLETE: {len(sorted_list)} unique companies saved to india_companies.txt")
