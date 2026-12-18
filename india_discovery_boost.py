import re
import httpx

YC_INDIA_URL = "https://github.io"

SEED_INDIA_COMPANIES = [
    # Unicorns, Consumer Tech & Fintech
    "swiggy", "zomato", "zepto", "blinkit", "razorpay", "phonepe", "paytm", "cred",
    "groww", "zerodha", "upstox", "angelone", "bharatpe", "slice", "jupiter", "fi",
    "niyo", "open", "cashfree", "juspay", "setu", "perfios", "digit", "acko",
    "policybazaar", "paisabazaar", "lendingkart", "khatabook", "okcredit", "coinDCX",
    "coinswitch", "mudrex", "smallcase", "indmoney", "navi", "credavenue", "yubi",
    "ofbusiness", "oxyzo", "udaan", "moglix", "infra-market", "zetwerk", "bizongo",
    "elasticrun", "ninjacart", "dehaat", "waycool", "countrydelight", "licious",
    "bigbasket", "dunzo", "porter", "shiprocket", "delhivery", "xpressbees",
    "shadowfax", "pickrr", "blackbuck", "rivigo", "ola", "olacabs", "olaelectric",
    "ather", "atherenergy", "rapido", "yulu", "blu-smart", "spinny", "cars24",
    "cardekho", "droom", "nobroker", "housing", "magicbricks", "squareyards",
    "livspace", "homelane", "wakefit", "pepperfry", "urbancompany", "urbanclap",
    "nykaa", "purplle", "mamaearth", "honasa", "boat", "noise", "lenskart",
    "caratlane", "bluestone", "meesho", "myntra", "flipkart", "ajio", "relianceretail",
    "tata1mg", "1mg", "pharmeasy", "netmeds", "practo", "cultfit", "curefit",
    "healthifyme", "ultrahuman", "makemytrip", "goibibo", "cleartrip", "ixigo",
    "easemytrip", "yatra", "oyo", "oyorooms", "treebo", "fabhotels", "zostel",
    "bookmyshow", "insider", "district", "dream11", "dreamsports", "mpl",
    "games24x7", "nazara", "winzo", "zupee", "sharechat", "moj", "dailyhunt",
    "josh", "inmobi", "glance", "kuku-fm", "pocketfm", "pratilipi", "stage",
    "unacademy", "physicswallah", "byjus", "vedantu", "toppr", "upgrad",
    "scaler", "interviewbit", "newtonschool", "masaischool", "guvi", "geeks-for-geeks",
    "eruditus", "simplilearn", "leadsquared", "quizizz", "teachmint", "classplus",
    # Indian SaaS, Developer Tools & AI Startups
    "freshworks", "zoho", "postman", "browserstack", "lambdatest", "chargebee",
    "druva", "icertis", "zenoti", "mindtickle", "highradius", "darwinbox",
    "clevertap", "moengage", "webengage", "netcore", "gupshup", "exotel",
    "kaleyra", "yellow-ai", "haptik", "uniphore", "observe-ai", "sprinklr",
    "whatfix", "wingify", "vwo", "hasura", "appsmith", "tooljet", "superTokens",
    "signoz", "last9", "devrev", "composio", "portkey", "sarvam", "sarvamai",
    "krutrim", "krutrimai", "soket", "coRover", "gnani", "madstreetden", "vue-ai",
    "qure-ai", "sigtuple", "niramai", "artpark", "pixxel", "agnikul", "skyroot",
    "bellatrix", "dhruvaspace", "ideaforge", "asteria", "garuda-aerospace",
    "log9", "exponent-energy", "ultraviolette", "torkmotors", "simpleenergy",
    "ather-energy", "river", "matter", "odysse", "kabira", "euler-motors",
    "altigreen", "zymo", "eka-mobility", "switch-mobility", "greaves",
    "keka", "greythr", "springworks", "plum", "onsurity", "pazcare", "loophealth",
    "vital", "even", "kenko", "turtlemint", "coverfox", "insurancedekho",
    "renewbuy", "acko-tech", "fampay", "junio", "akudo", "walrus", "slonkit",
    "niyo-solutions", "epifi", "hyperverge", "idfy", "signzy", "karza",
    "bureau", "bureau-id", "incogni", "privado", "atlan", "hevo", "hevodata",
    "rudderstack", "fivetran", "spry", "curebay", "dozee", "mfine", "medibuddy",
    "orangehealth", "redcliffelabs", "healthians", "thyrocare", "lalpathlabs",
    "apollo247", "maxhealthcare", "fortis", "narayanahealth", "manipalhospitals",
    # Global Tech & GCCs Hiring Heavily in India
    "uber", "airbnb", "stripe", "coinbase", "databricks", "snowflake", "confluent",
    "elastic", "mongodb", "redis", "cockroachlabs", "planetscale", "supabase",
    "vercel", "netlify", "cloudflare", "fastly", "akamai", "twilio", "okta",
    "auth0", "crowdstrike", "zscaler", "paloaltonetworks", "fortinet", "rubrik",
    "cohesity", "nutanix", "vmware", "broadcom", "cisco", "juniper", "arista",
    "qualcomm", "nvidia", "amd", "intel", "arm", "synopsys", "cadence",
    "texasinstruments", "micron", "appliedmaterials", "lamresearch", "kla",
    "atlassian", "figma", "canva", "miro", "notion", "airtable", "asana",
    "monday", "clickup", "linear", "gitlab", "github", "docker", "hashicorp",
    "datadog", "newrelic", "dynatrace", "splunk", "sumologic", "grafana",
    "sentry", "launchdarkly", "amplitude", "mixpanel", "segment", "braze",
    "hubspot", "salesforce", "servicenow", "workday", "sap", "oracle", "adobe",
    "intuit", "paypal", "visa", "mastercard", "americanexpress", "goldmansachs",
    "jpmorgan", "morganstanley", "barclays", "ubs", "deutschebank", "hsbc",
    "citibank", "wellsfargo", "fidelity", "blackrock", "vanguard", "bny",
    "walmart", "target", "lowes", "homedepot", "nike", "adidas", "puma",
    "tesco", "sainsburys", "marksandspencer", "unilever", "pg", "nestle",
    "pepsico", "cocacola", "ab-inbev", "diageo", "shell", "bp", "schlumberger",
    "halliburton", "ge", "siemens", "bosch", "continental", "zf", "valeo",
    "mercedes-benz", "bmw", "volkswagen", "hyundai", "kia", "ford", "gm",
    "stellantis", "volvo", "airbus", "boeing", "honeywell", "emerson", "abb",
    "schneider-electric", "rockwellautomation", "philips", "medtronic", "gehealthcare",
    "astrazeneca", "novartis", "roche", "pfizer", "sanofi", "gsk", "eli-lilly",
    "expedia", "booking", "agoda", "tripadvisor", "uber-eats", "doordash",
    "instacart", "deliveroo", "grab", "gojek", "shopee", "lazada", "coupang",
    "bytedance", "tiktok", "spotify", "netflix", "disney", "warnerbros",
    "electronicarts", "ubisoft", "zynga", "roblox", "unity", "epicgames",
]

def slugify(name: str) -> str:
    s = re.sub(r"[^a-z0-9]+", "-", name.lower()).strip("-")
    return s

async def fetch_yc_india_slugs(client: httpx.AsyncClient) -> set[str]:
    slugs = set()
    try:
        r = await client.get(YC_INDIA_URL, timeout=15)
        if r.status_code == 200:
            for item in r.json():
                name = item.get("name") or ""
                s = slugify(name)
                if len(s) >= 2:
                    slugs.add(s)
                    slugs.add(s.replace("-", ""))
    except Exception:
        pass
    return slugs

def expand_india_slugs(existing: set[str]) -> set[str]:
    expanded = set(existing)
    for raw in SEED_INDIA_COMPANIES:
        s = slugify(raw)
        if len(s) < 2:
            continue
        compact = s.replace("-", "")
        expanded.update({s, compact, f"{compact}india", f"{s}-india", f"{compact}hq"})
    return expanded
