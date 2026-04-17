import json
import math
import os
import re
import secrets
import socket
import subprocess
from datetime import datetime, timezone
from hashlib import sha1, sha256
from http import HTTPStatus
from http.server import SimpleHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from urllib.error import HTTPError
from urllib.parse import parse_qs, quote, urlencode, urlparse
from urllib.request import Request, urlopen


ROOT = Path(__file__).resolve().parent
ENV_PATH = ROOT.parent / ".env"
VEHICLE_CATALOG_PATH = ROOT / "toyota_vehicle_catalog.json"


def load_dotenv(path: Path):
    if not path.exists():
        return
    for raw_line in path.read_text(encoding="utf-8").splitlines():
        line = raw_line.strip()
        if not line or line.startswith("#") or "=" not in line:
            continue
        key, value = line.split("=", 1)
        key = key.strip()
        value = value.strip().strip('"').strip("'")
        os.environ[key] = value


load_dotenv(ENV_PATH)

PORT = int(os.environ.get("TOYOTA_UI_PORT", "8020"))
HOST = os.environ.get("TOYOTA_UI_HOST", "0.0.0.0").strip() or "0.0.0.0"
EXPORTS_DIR = ROOT.parent / "exports"
CALENDAR_EXPORT_PATH = EXPORTS_DIR / "toyota_os_calendar.ics"
GOOGLE_TOKENS_PATH = EXPORTS_DIR / "google_calendar_tokens.json"
GOOGLE_CONFIG_PATH = EXPORTS_DIR / "google_calendar_config.json"
GOOGLE_STATE_PATH = EXPORTS_DIR / "google_calendar_oauth_state.json"

DB_CONTAINER = "toyota_postgres"
DB_NAME = "toyota_os"
DB_USER = "toyota_user"
INTAKE_URL = os.environ.get(
    "TOYOTA_UI_INTAKE_URL",
    "http://127.0.0.1:5679/webhook/k8qW6kaAZSCEurCx/new_lead_webhook/new-lead",
)
SAFETY_CONTROL_URL = os.environ.get(
    "TOYOTA_UI_SAFETY_CONTROL_URL",
    "http://127.0.0.1:5679/webhook/T0pyQX2on3fBTK6M/message_safety_control_webhook/message-safety-control",
)
GOOGLE_CALENDAR_SYNC_URL = os.environ.get("TOYOTA_UI_GOOGLE_CALENDAR_SYNC_URL", "").strip()
APPROVAL_MODE = os.environ.get("TOYOTA_UI_APPROVAL_MODE", "n8n").strip().lower()
APPROVAL_FALLBACK_MODE = os.environ.get("TOYOTA_UI_APPROVAL_FALLBACK", "off").strip().lower()
GOOGLE_CLIENT_ID = os.environ.get("GOOGLE_CLIENT_ID", "").strip()
GOOGLE_CLIENT_SECRET = os.environ.get("GOOGLE_CLIENT_SECRET", "").strip()
GOOGLE_REDIRECT_URI = os.environ.get(
    "TOYOTA_UI_GOOGLE_REDIRECT_URI",
    f"http://127.0.0.1:{PORT}/oauth/google-calendar/callback",
).strip()
GOOGLE_CALENDAR_SCOPE = "https://www.googleapis.com/auth/calendar"
GOOGLE_AUTH_URL = "https://accounts.google.com/o/oauth2/v2/auth"
GOOGLE_TOKEN_URL = "https://oauth2.googleapis.com/token"
GOOGLE_CALENDAR_API = "https://www.googleapis.com/calendar/v3"
DEFAULT_CALENDAR_ID = os.environ.get("TOYOTA_UI_GOOGLE_CALENDAR_ID", "primary").strip() or "primary"
RESEND_API_KEY = os.environ.get("RESEND_API_KEY", "").strip()
RESEND_FROM_EMAIL = os.environ.get("RESEND_FROM_EMAIL", "").strip()
RESEND_REPLY_TO = os.environ.get("RESEND_REPLY_TO", "").strip()
RESEND_API_BASE = os.environ.get("RESEND_API_BASE", "https://api.resend.com").strip().rstrip("/")
OLLAMA_UI_URL = os.environ.get("TOYOTA_UI_OLLAMA_URL", "http://127.0.0.1:11434").strip().rstrip("/")
OLLAMA_TRANSLATION_MODEL = os.environ.get("TOYOTA_UI_TRANSLATION_MODEL", "qwen2.5:14b").strip() or "qwen2.5:14b"
ENGINE_STATE = {"drafts": []}


def sql_string(value: str) -> str:
    return str(value).replace("'", "''")


def run_sql(sql: str) -> str:
    result = subprocess.run(
        [
            "docker",
            "exec",
            "-i",
            DB_CONTAINER,
            "psql",
            "-U",
            DB_USER,
            "-d",
            DB_NAME,
            "-t",
            "-A",
            "-c",
            sql,
        ],
        capture_output=True,
        text=True,
        check=False,
    )
    if result.returncode != 0:
        raise RuntimeError(result.stderr.strip() or result.stdout.strip() or "SQL query failed")
    return result.stdout.strip()


def fetch_json(sql: str):
    raw = run_sql(sql)
    if not raw:
        return None
    return json.loads(raw)


def sql_bool(value) -> str:
    return "TRUE" if value else "FALSE"


def ensure_exports_dir():
    EXPORTS_DIR.mkdir(parents=True, exist_ok=True)


def load_json_file(path: Path, default):
    if not path.exists():
        return default
    try:
        return json.loads(path.read_text(encoding="utf-8"))
    except Exception:
        return default


def detect_local_ipv4():
    try:
        with socket.socket(socket.AF_INET, socket.SOCK_DGRAM) as probe:
            probe.connect(("8.8.8.8", 80))
            return probe.getsockname()[0]
    except Exception:
        return "127.0.0.1"


def save_json_file(path: Path, payload):
    ensure_exports_dir()
    path.write_text(json.dumps(payload, indent=2), encoding="utf-8")


def ensure_finance_schema():
    statements = [
        "ALTER TABLE leads ADD COLUMN IF NOT EXISTS routeone_stage TEXT DEFAULT 'NOT_STARTED';",
        "ALTER TABLE leads ADD COLUMN IF NOT EXISTS routeone_missing_stips JSONB DEFAULT '[]'::jsonb;",
        "ALTER TABLE leads ADD COLUMN IF NOT EXISTS routeone_next_action TEXT;",
        "ALTER TABLE leads ADD COLUMN IF NOT EXISTS routeone_notes TEXT;",
        "ALTER TABLE leads ADD COLUMN IF NOT EXISTS routeone_last_updated_at TIMESTAMPTZ;",
        "ALTER TABLE leads ADD COLUMN IF NOT EXISTS jacket_status TEXT DEFAULT 'NEEDS_PREP';",
        "ALTER TABLE leads ADD COLUMN IF NOT EXISTS jacket_missing_items JSONB DEFAULT '[]'::jsonb;",
        "ALTER TABLE leads ADD COLUMN IF NOT EXISTS jacket_print_queue JSONB DEFAULT '[]'::jsonb;",
        "ALTER TABLE leads ADD COLUMN IF NOT EXISTS jacket_upload_queue JSONB DEFAULT '[]'::jsonb;",
        "ALTER TABLE leads ADD COLUMN IF NOT EXISTS jacket_notes TEXT;",
        "ALTER TABLE leads ADD COLUMN IF NOT EXISTS jacket_last_updated_at TIMESTAMPTZ;",
        "ALTER TABLE leads ADD COLUMN IF NOT EXISTS delivery_status TEXT DEFAULT 'NEEDS_PREP';",
        "ALTER TABLE leads ADD COLUMN IF NOT EXISTS delivery_notes TEXT;",
    ]
    for statement in statements:
        run_sql(statement)


VEHICLE_CATALOG = load_json_file(VEHICLE_CATALOG_PATH, {"models": [], "credit_tiers": [], "source_notes": {}})
COMMON_VEHICLE_MAKES = [
    {"name": "Toyota", "aliases": ["toyota"]},
    {"name": "Honda", "aliases": ["honda"]},
    {"name": "Ford", "aliases": ["ford"]},
    {"name": "Chevrolet", "aliases": ["chevrolet", "chevy"]},
    {"name": "Nissan", "aliases": ["nissan"]},
    {"name": "Subaru", "aliases": ["subaru"]},
    {"name": "Hyundai", "aliases": ["hyundai"]},
    {"name": "Kia", "aliases": ["kia"]},
    {"name": "Mazda", "aliases": ["mazda"]},
    {"name": "Jeep", "aliases": ["jeep"]},
    {"name": "GMC", "aliases": ["gmc"]},
    {"name": "Ram", "aliases": ["ram"]},
    {"name": "Lexus", "aliases": ["lexus"]},
    {"name": "Acura", "aliases": ["acura"]},
    {"name": "BMW", "aliases": ["bmw"]},
    {"name": "Mercedes-Benz", "aliases": ["mercedes", "mercedes-benz", "benz"]},
    {"name": "Audi", "aliases": ["audi"]},
    {"name": "Volkswagen", "aliases": ["volkswagen", "vw"]},
]
GENERIC_TRIM_PATTERNS = [
    "TRD Off-Road", "TRD Sport", "XLE Premium", "Hybrid XLE", "Hybrid LE",
    "Touring", "Sport Touring", "Limited", "Platinum", "Premium", "Sport",
    "XSE", "XLE", "EX-L", "EX", "LX", "SE", "LE", "SR5", "S", "SV"
]
GENERIC_MODEL_STOPWORDS = {
    "interested", "interest", "looking", "wants", "wanted", "need", "needs",
    "options", "option", "with", "for", "from", "and", "the", "this", "that",
    "used", "trade", "in", "available", "inventory", "customer", "vehicle"
}


def get_vehicle_catalog():
    return VEHICLE_CATALOG


def get_credit_tiers():
    return list(get_vehicle_catalog().get("credit_tiers", []))


def infer_credit_tier(score=None, band: str = ""):
    tiers = get_credit_tiers()
    band = (band or "").strip().upper()
    if band:
        exact = next((tier for tier in tiers if tier.get("band") == band), None)
        if exact:
            return exact
    if score is not None:
        try:
            score_value = int(score)
        except (TypeError, ValueError):
            score_value = None
        if score_value is not None:
            for tier in tiers:
                if tier.get("score_min", 0) <= score_value <= tier.get("score_max", 850):
                    return tier
    return tiers[0] if tiers else {"band": "UNKNOWN", "label": "Unknown", "default_apr": 0}


def money_value(value, default=0.0):
    raw = str(value or "").replace(",", "").replace("$", "").strip()
    if not raw:
        return float(default)
    try:
        return round(float(raw), 2)
    except ValueError:
        return float(default)


def int_value(value, default=0):
    try:
        return int(value)
    except (TypeError, ValueError):
        return int(default)


def normalize_text_list(value):
    if value is None:
        return []
    if isinstance(value, list):
        items = value
    else:
        items = re.split(r"[\n,]+", str(value))
    cleaned = []
    for item in items:
        text = clean_display_text(str(item).strip())
        if text:
            cleaned.append(text)
    return cleaned


def clean_display_text(value):
    text = str(value or "").replace("Â·", "·").replace("â€™", "'").replace("â€“", "–").replace("â€”", "—")
    text = re.sub(r"\s+", " ", text).strip()
    return text


def normalize_key_text(value):
    return re.sub(r"[^a-z0-9]+", "", clean_display_text(value).lower())


def format_currency(value):
    return f"${money_value(value, 0):,.0f}"


def call_ollama_generate(prompt: str, model: str = ""):
    payload = {
        "model": model or OLLAMA_TRANSLATION_MODEL,
        "prompt": prompt,
        "stream": False,
        "options": {
            "temperature": 0.2,
        }
    }
    request = Request(
        f"{OLLAMA_UI_URL}/api/generate",
        data=json.dumps(payload).encode("utf-8"),
        headers={"Content-Type": "application/json"},
        method="POST",
    )
    with urlopen(request, timeout=180) as response:
        body = response.read().decode("utf-8")
        parsed = json.loads(body) if body else {}
        return (parsed.get("response") or "").strip()


def parse_json_from_text(value: str):
    raw = str(value or "").strip()
    if not raw:
        return {}
    try:
        parsed = json.loads(raw)
        return parsed if isinstance(parsed, dict) else {}
    except json.JSONDecodeError:
        pass
    match = re.search(r"\{.*\}", raw, re.S)
    if match:
        try:
            parsed = json.loads(match.group(0))
            return parsed if isinstance(parsed, dict) else {}
        except json.JSONDecodeError:
            return {}
    return {}


def parse_vehicle_interest_text(*parts):
    return " ".join(str(part or "").strip() for part in parts if str(part or "").strip())


def get_vehicle_catalog_match(text: str):
    catalog = get_vehicle_catalog().get("models", [])
    lowered = text.lower()
    best = None
    best_score = 0
    for model in catalog:
        score = 0
        for alias in model.get("aliases", []):
            alias_value = alias.lower()
            if alias_value in lowered:
                score = max(score, len(alias_value))
        if score > best_score:
            best = model
            best_score = score
    return best


def get_generic_make_match(text: str):
    lowered = text.lower()
    for make in COMMON_VEHICLE_MAKES:
        for alias in make.get("aliases", []):
            pattern = rf"(?<![a-z0-9]){re.escape(alias.lower())}(?![a-z0-9])"
            if re.search(pattern, lowered):
                return make
    return None


def extract_generic_model(corpus: str, make_aliases: list[str], trim_patterns: list[str]):
    lowered = corpus.lower()
    trim_tokens = {
        token.lower()
        for item in trim_patterns
        for token in re.split(r"[\s-]+", item)
        if token
    }
    for alias in make_aliases:
        match = re.search(rf"(?<![a-z0-9]){re.escape(alias.lower())}(?![a-z0-9])", lowered)
        if not match:
            continue
        tail = corpus[match.end():].strip()
        if not tail:
            continue
        tokens = re.findall(r"[A-Za-z0-9-]+", tail)
        model_tokens = []
        for token in tokens:
            if token.lower() in GENERIC_MODEL_STOPWORDS:
                break
            if token.lower() in trim_tokens:
                break
            if re.fullmatch(r"20\d{2}", token):
                continue
            model_tokens.append(token)
            if len(model_tokens) >= 2:
                break
        if model_tokens:
            return " ".join(model_tokens)
    return ""


def build_generic_vehicle_story(make_name: str, model_name: str, body_style: str, powertrain: str, trim: str):
    display = " ".join(part for part in [make_name, model_name] if part).strip() or "this vehicle"
    selling_points = [
        f"Lead with fit first: make sure the {display} lines up with how the customer will actually use it day to day.",
        "For traded units, value and condition are usually as important as badge and trim, so tie the conversation to overall ownership cost and confidence.",
        "Use the payment desk early so you can keep the customer focused on a realistic monthly path instead of letting the conversation drift."
    ]
    feature_highlights = []
    if body_style:
        feature_highlights.append(f"{body_style} layout")
    if powertrain:
        feature_highlights.append(f"{powertrain} powertrain")
    if trim:
        feature_highlights.append(f"{trim} trim")
    feature_highlights.append("Confirm exact equipment on the used unit before promising any specific feature")
    talk_track = [
        f"Start by confirming the customer's priorities and position the {display} around overall fit, value, and confidence.",
        "For non-Toyota trade-ins, verify the exact options on the vehicle before leaning too hard on equipment claims.",
        "Anchor the conversation around payment comfort and whether this unit gets the customer driving home in something that works for them today."
    ]
    return {
        "selling_points": selling_points,
        "feature_highlights": feature_highlights,
        "talk_track": talk_track,
        "source_notes": {
            "catalog_basis": "Generic used-vehicle profile inferred from lead language.",
            "pricing_note": "Use the payment desk or actual used-car sticker to quote this unit accurately.",
            "finance_note": "Payment scenarios are estimates, not lender quotes. Confirm APR, taxes, fees, book value, and vehicle equipment before quoting a customer."
        }
    }


def infer_vehicle_profile(lead: dict, activities: list):
    trim_patterns = list(GENERIC_TRIM_PATTERNS)
    year_pattern = re.search(r"\b(20\d{2})\b", parse_vehicle_interest_text(
        lead.get("vehicle_interest"),
        lead.get("ai_summary"),
        lead.get("next_action"),
        lead.get("notes_raw"),
        " ".join(activity.get("content", "") for activity in activities[:8]),
    ))
    corpus = parse_vehicle_interest_text(
        lead.get("vehicle_interest"),
        lead.get("ai_summary"),
        lead.get("next_action"),
        lead.get("notes_raw"),
        " ".join(activity.get("content", "") for activity in activities[:8]),
    )
    match = get_vehicle_catalog_match(corpus)
    trim = ""
    for candidate in trim_patterns:
        normalized = re.escape(candidate.lower()).replace(r"\ ", r"[\s-]+")
        if re.search(rf"(?<![a-z0-9]){normalized}(?![a-z0-9])", corpus.lower()):
            trim = candidate.upper() if candidate.isupper() else candidate
            break
    powertrain = ""
    lowered = corpus.lower()
    if "hybrid" in lowered:
        powertrain = "Hybrid"
    elif "awd" in lowered or "all-wheel" in lowered:
        powertrain = "AWD"
    vehicle_year = int(year_pattern.group(1)) if year_pattern else (match.get("year_default") if match else None)
    confidence = 0.15
    if match:
        confidence += 0.55
    if trim:
        confidence += 0.15
    if year_pattern:
        confidence += 0.1
    if powertrain:
        confidence += 0.05
    confidence = min(confidence, 0.98)
    selling_points = list(match.get("selling_points", [])) if match else []
    feature_highlights = list(match.get("feature_highlights", [])) if match else []
    trim_note = ""
    if match and trim:
        trim_note = match.get("trim_notes", {}).get(trim.upper()) or match.get("trim_notes", {}).get(trim.title()) or ""
    buyer_fit = list(match.get("buyer_fit", [])) if match else []
    if not match:
        generic_make = get_generic_make_match(corpus)
        if generic_make:
            generic_model = extract_generic_model(corpus, generic_make.get("aliases", []), trim_patterns)
            body_style = ""
            if any(token in lowered for token in ["truck", "pickup"]):
                body_style = "Pickup"
            elif any(token in lowered for token in ["suv", "crossover"]):
                body_style = "SUV"
            elif any(token in lowered for token in ["sedan", "car"]):
                body_style = "Sedan"
            generic_story = build_generic_vehicle_story(
                generic_make["name"],
                generic_model,
                body_style,
                powertrain,
                trim,
            )
            display_name = " ".join(part for part in [generic_make["name"], generic_model] if part).strip() or generic_make["name"]
            confidence = min(max(confidence, 0.52), 0.86)
            return {
                "catalog_match": None,
                "desired_make": generic_make["name"],
                "desired_model": generic_model,
                "desired_trim": trim,
                "desired_year": vehicle_year,
                "desired_powertrain": powertrain,
                "desired_body_style": body_style,
                "vehicle_match_confidence": round(confidence, 2),
                "selling_points": generic_story["selling_points"],
                "feature_highlights": generic_story["feature_highlights"],
                "trim_note": f"{trim} trim detected from the lead language." if trim else "",
                "buyer_fit": [
                    "used-car buyers shopping value first",
                    "payment-driven buyers who are flexible on brand",
                    "customers open to trade-in inventory if the monthly works"
                ],
                "catalog_reference": {
                    "display_name": display_name,
                    "base_msrp": None,
                    "year_default": vehicle_year,
                    "source_notes": generic_story["source_notes"],
                },
                "talk_track": generic_story["talk_track"],
            }
        if lead.get("desired_make") or lead.get("desired_model"):
            manual_make = (lead.get("desired_make") or "").strip()
            manual_model = (lead.get("desired_model") or "").strip()
            manual_trim = (lead.get("desired_trim") or trim or "").strip()
            manual_powertrain = (lead.get("desired_powertrain") or powertrain or "").strip()
            manual_body_style = (lead.get("desired_body_style") or "").strip()
            manual_year = lead.get("desired_year") or vehicle_year
            manual_story = build_generic_vehicle_story(
                manual_make,
                manual_model,
                manual_body_style,
                manual_powertrain,
                manual_trim,
            )
            display_name = " ".join(part for part in [manual_make, manual_model] if part).strip() or lead.get("vehicle_interest") or "Vehicle"
            return {
                "catalog_match": None,
                "desired_make": manual_make,
                "desired_model": manual_model,
                "desired_trim": manual_trim,
                "desired_year": manual_year,
                "desired_powertrain": manual_powertrain,
                "desired_body_style": manual_body_style,
                "vehicle_match_confidence": round(max(confidence, lead.get("vehicle_match_confidence") or 0.5), 2),
                "selling_points": manual_story["selling_points"],
                "feature_highlights": manual_story["feature_highlights"],
                "trim_note": f"{manual_trim} trim saved on the lead." if manual_trim else "",
                "buyer_fit": [
                    "payment-driven buyers",
                    "value-first used-car shoppers",
                    "customers who care more about fit than badge"
                ],
                "catalog_reference": {
                    "display_name": display_name,
                    "base_msrp": None,
                    "year_default": manual_year,
                    "source_notes": manual_story["source_notes"],
                },
                "talk_track": manual_story["talk_track"],
            }
    return {
        "catalog_match": match,
        "desired_make": "Toyota" if match else "",
        "desired_model": match.get("model") if match else "",
        "desired_trim": trim,
        "desired_year": vehicle_year,
        "desired_powertrain": powertrain,
        "desired_body_style": match.get("body_style") if match else "",
        "vehicle_match_confidence": round(confidence, 2),
        "selling_points": selling_points,
        "feature_highlights": feature_highlights,
        "trim_note": trim_note,
        "buyer_fit": buyer_fit,
        "catalog_reference": {
            "display_name": match.get("display_name") if match else "",
            "base_msrp": match.get("base_msrp") if match else None,
            "year_default": match.get("year_default") if match else None,
            "source_notes": get_vehicle_catalog().get("source_notes", {}),
        },
    }


def build_vehicle_talk_track(profile: dict):
    match = profile.get("catalog_match") or {}
    if not match and profile.get("talk_track"):
        return profile.get("talk_track", [])[:5]
    if not match:
        return []
    lines = []
    display = match.get("display_name", "Toyota")
    if profile.get("desired_trim"):
        lines.append(f"Start with what makes the {profile['desired_trim']} version of the {display} stand out for this customer.")
    else:
        lines.append(f"Lead with why the {display} fits the customer's stated use case.")
    for point in profile.get("selling_points", [])[:3]:
        lines.append(point)
    trim_note = profile.get("trim_note")
    if trim_note:
        lines.append(trim_note)
    if profile.get("feature_highlights"):
        lines.append(f"Feature anchors: {', '.join(profile['feature_highlights'][:3])}.")
    return lines[:5]


def calculate_payment_quote(body: dict):
    selling_price = money_value(body.get("selling_price"), 0)
    down_payment = money_value(body.get("down_payment"), 0)
    trade_in_credit = money_value(body.get("trade_in_credit"), 0)
    fees = money_value(body.get("fees"), 0)
    tax_rate = float(body.get("tax_rate") or 0)
    term_months = int_value(body.get("term_months"), 72) or 72
    credit_score = body.get("credit_score")
    credit_band = (body.get("credit_band") or "").strip().upper()
    tier = infer_credit_tier(credit_score, credit_band)
    apr = float(body.get("apr") or tier.get("default_apr") or 0)
    taxable_amount = max(selling_price - trade_in_credit, 0)
    sales_tax = round(taxable_amount * (tax_rate / 100.0), 2)
    amount_financed = round(max(selling_price + fees + sales_tax - down_payment - trade_in_credit, 0), 2)
    monthly_rate = apr / 100.0 / 12.0
    if amount_financed <= 0:
        monthly_payment = 0.0
    elif monthly_rate == 0:
        monthly_payment = amount_financed / term_months
    else:
        monthly_payment = amount_financed * monthly_rate / (1 - math.pow(1 + monthly_rate, -term_months))
    monthly_payment = round(monthly_payment, 2)
    total_paid = round(monthly_payment * term_months + down_payment, 2)
    total_interest = round(max(monthly_payment * term_months - amount_financed, 0), 2)
    return {
        "selling_price": selling_price,
        "down_payment": down_payment,
        "trade_in_credit": trade_in_credit,
        "fees": fees,
        "tax_rate": round(tax_rate, 3),
        "sales_tax": sales_tax,
        "amount_financed": amount_financed,
        "term_months": term_months,
        "apr": round(apr, 3),
        "monthly_payment": monthly_payment,
        "total_paid": total_paid,
        "total_interest": total_interest,
        "credit_tier": tier,
        "disclaimer": get_vehicle_catalog().get("source_notes", {}).get("finance_note", ""),
    }


def calculate_payment_matrix(body: dict):
    base_down = money_value(body.get("down_payment"), 0)
    down_options = []
    for candidate in [base_down, 0, 3000, 5000]:
        if candidate not in down_options:
            down_options.append(candidate)
    down_options = down_options[:3]
    scenarios = []
    for term in [60, 72, 84]:
        quote_input = {
            **body,
            "term_months": term,
            "down_payment": base_down,
        }
        quote = calculate_payment_quote(quote_input)
        scenarios.append(
            {
                "label": f"{term} months",
                "term_months": term,
                "down_payment": base_down,
                "quote": quote,
            }
        )
    for down in down_options:
        quote_input = {
            **body,
            "term_months": body.get("term_months") or 72,
            "down_payment": down,
        }
        quote = calculate_payment_quote(quote_input)
        scenarios.append(
            {
                "label": f"{format_currency(down)} down",
                "term_months": quote["term_months"],
                "down_payment": down,
                "quote": quote,
            }
        )
    return {
        "status": "ok",
        "scenarios": scenarios,
        "summary": "Use these scenarios as fast payment guides, then tighten the numbers once you confirm credit, taxes, fees, and exact equipment."
    }


def translate_text(body: dict):
    text = (body.get("text") or "").strip()
    if not text:
        raise ValueError("text is required")
    source_language = (body.get("source_language") or "English").strip()
    target_language = (body.get("target_language") or "Spanish").strip()
    preserve_names = body.get("preserve_names", True)
    tone = (body.get("tone") or "professional, warm, dealership-appropriate").strip()
    prompt = (
        f"You are a dealership translation assistant. Translate the customer's or salesperson's message from {source_language} to {target_language}. "
        f"Keep the tone {tone}. Preserve names, trim names, model names, and numbers exactly. "
        "Do not explain the translation. Return only the translated message.\n\n"
        f"Message:\n{text}"
    )
    translated = call_ollama_generate(prompt)
    if not translated:
        raise RuntimeError("Translation model returned an empty response")
    return {
        "status": "ok",
        "source_language": source_language,
        "target_language": target_language,
        "preserve_names": bool(preserve_names),
        "translated_text": translated,
    }


def update_language_profile(lead_id: str, body: dict):
    lead = get_lead_row(lead_id)
    if not lead:
        raise ValueError("Lead not found")
    preferred_language = (body.get("preferred_language") or "ENGLISH").strip().upper()
    if preferred_language not in {"ENGLISH", "SPANISH", "BILINGUAL", "UNKNOWN"}:
        preferred_language = "UNKNOWN"
    safe_lead_id = sql_string(lead_id)
    run_sql(
        f"""
        UPDATE leads
        SET preferred_language = '{sql_string(preferred_language)}',
            updated_at = NOW()
        WHERE id = '{safe_lead_id}'::uuid;
        """
    )
    return {
        "status": "updated",
        "lead": get_lead_row(lead_id),
    }


def get_first_name(lead: dict):
    return (lead.get("first_name") or (lead.get("full_name") or "").split(" ")[0] or "").strip()


def get_vehicle_label(lead: dict):
    return (lead.get("vehicle_interest") or "").strip() or "the vehicle you asked about"


def build_sales_scripts(lead: dict):
    first_name = get_first_name(lead) or "there"
    vehicle = get_vehicle_label(lead)
    english_first_touch = (
        f"Hi {first_name}, this is Jack with Toyota. I saw your interest in {vehicle} and wanted to reach out. "
        "I’m happy to answer questions, check availability, or help you compare options. "
        "What would be most helpful for you right now?"
    )
    english_follow_up = (
        f"Hi {first_name}, this is Jack with Toyota. I wanted to follow up on {vehicle} and see where things stand for you. "
        "If it helps, I can walk through pricing, payment options, trade value, or next steps. "
        "What would you like to look at first?"
    )
    spanish_first_touch = (
        f"Hola {first_name}, soy Jack de Toyota. Vi su interés en {vehicle} y quería comunicarme con usted. "
        "Con gusto puedo responder sus preguntas, revisar disponibilidad o ayudarle a comparar opciones. "
        "¿Qué sería lo más útil para usted en este momento?"
    )
    spanish_follow_up = (
        f"Hola {first_name}, soy Jack de Toyota. Quería dar seguimiento a {vehicle} para ver en qué punto se encuentra. "
        "Si le ayuda, puedo explicarle precios, pagos mensuales, valor de intercambio o próximos pasos. "
        "¿Qué le gustaría revisar primero?"
    )
    return {
        "first_touch": {
            "english": english_first_touch,
            "spanish": spanish_first_touch,
        },
        "follow_up": {
            "english": english_follow_up,
            "spanish": spanish_follow_up,
        },
    }


SPANISH_SIGNAL_WORDS = {
    "hola", "buenos", "buenas", "gracias", "precio", "pago", "pagos", "mensual",
    "carro", "auto", "coche", "quiero", "quisiera", "busco", "necesito", "familia",
    "garantia", "garantía", "interesado", "interesada", "hablo", "espanol", "español",
    "puede", "puedo", "financiamiento", "cuanto", "cuánto", "hoy", "mañana", "si", "sí"
}


def detect_spanish_signal(text: str):
    tokens = re.findall(r"[a-záéíóúñü]+", (text or "").lower())
    if not tokens:
        return False
    matches = [token for token in tokens if token in SPANISH_SIGNAL_WORDS]
    return len(matches) >= 2


def auto_detect_lead_language(lead_id: str):
    lead = get_lead_row(lead_id)
    if not lead:
        return None
    current = (lead.get("preferred_language") or "ENGLISH").strip().upper()
    activities = get_lead_activity_rows(lead_id, 20)
    inbound_text = " ".join(
        (activity.get("content") or "")
        for activity in activities
        if str(activity.get("activity_type") or "").lower() in {"customer_reply", "call_capture"}
        or str(activity.get("outcome") or "").lower().find("qualification_extracted") >= 0
    )
    detected = "SPANISH" if detect_spanish_signal(inbound_text) else current
    if detected != current and detected in {"SPANISH", "ENGLISH", "BILINGUAL", "UNKNOWN"}:
        safe_lead_id = sql_string(lead_id)
        run_sql(
            f"""
            UPDATE leads
            SET preferred_language = '{sql_string(detected)}',
                updated_at = NOW()
            WHERE id = '{safe_lead_id}'::uuid;
            """
        )
        lead = get_lead_row(lead_id)
    return lead


def translate_latest_draft(lead_id: str, body: dict):
    lead = get_lead_row(lead_id)
    if not lead:
        raise ValueError("Lead not found")
    safe_lead_id = sql_string(lead_id)
    sql = f"""
    SELECT row_to_json(t)::text
    FROM (
      SELECT COALESCE(edited_message_body, original_message_body) AS message_body
      FROM approval_queue
      WHERE lead_id = '{safe_lead_id}'::uuid
      ORDER BY created_at DESC
      LIMIT 1
    ) t;
    """
    latest = fetch_json(sql)
    if not latest or not (latest.get("message_body") or "").strip():
        raise ValueError("No recent draft found for this lead")
    source_text = normalize_customer_facing_copy(latest.get("message_body"), lead)
    return {
        "status": "ok",
        "source_text": source_text,
        "translation": translate_text(
            {
                "text": source_text,
                "source_language": body.get("source_language") or "English",
                "target_language": body.get("target_language") or "Spanish",
            }
        ),
    }


def normalize_customer_facing_copy(text: str, lead: dict = None):
    normalized = str(text or "")
    replacements = {
        "Iâ€™m": "I'm",
        "â€™": "'",
        "â€œ": '"',
        "â€\x9d": '"',
        "â€“": "-",
        "â€”": "-",
        "Â": "",
        "[Customer Name]": (lead or {}).get("full_name") or "there",
        "[Your Name]": "Jack",
    }
    for old, new in replacements.items():
        normalized = normalized.replace(old, new)
    normalized = re.sub(r"\s+", " ", normalized).strip()
    return normalized


def finalize_call_script(lead: dict, analysis_payload: dict):
    first_name = get_first_name(lead) or "there"
    vehicle_label = get_vehicle_label(lead)
    backend_focus = normalize_text_list((analysis_payload or {}).get("backend_products_interest"))
    backend_bridge = ""
    if backend_focus:
        backend_label = str(backend_focus[0]).replace("_", " ").strip().title()
        backend_bridge = f" I can also show you a simple {backend_label} option that protects the ownership side if it makes sense."
    fallback_script = normalize_customer_facing_copy(
        (
            f"Hi {first_name}, this is Jack at Toyota in San Rafael. I wanted to follow up on {vehicle_label}. "
            f"From our last conversation, it sounds like you want something reliable with the numbers landing in a comfortable place.{backend_bridge} "
            "If everything lines up, would coming in this weekend still make sense for you?"
        ),
        lead,
    )
    normalized_script = normalize_customer_facing_copy((analysis_payload or {}).get("call_script") or "", lead)
    if (
        not normalized_script
        or "[Your Name]" in normalized_script
        or "DriveCentric" in normalized_script
        or "Toyota in San Rafael" not in normalized_script
    ):
        return fallback_script
    return normalized_script


def build_sales_scripts(lead: dict):
    first_name = get_first_name(lead) or "there"
    vehicle = get_vehicle_label(lead)
    english_first_touch = normalize_customer_facing_copy(
        f"Hi {first_name}, this is Jack at Toyota in San Rafael. I saw your interest in {vehicle} and wanted to reach out. "
        "If it helps, I can check availability, go over payments, or answer questions. "
        "What would be most helpful for you right now?",
        lead,
    )
    english_follow_up = normalize_customer_facing_copy(
        f"Hi {first_name}, this is Jack at Toyota in San Rafael. I just wanted to follow up on {vehicle}. "
        "I can help with pricing, payment options, trade value, or next steps whenever you're ready. "
        "What would you like to look at first?",
        lead,
    )
    spanish_first_touch = normalize_customer_facing_copy(
        f"Hola {first_name}, soy Jack de Toyota en San Rafael. Vi su interes en {vehicle} y queria comunicarme con usted. "
        "Si le ayuda, puedo revisar disponibilidad, pagos mensuales o responder sus preguntas. "
        "Que seria lo mas util para usted en este momento?",
        lead,
    )
    spanish_follow_up = normalize_customer_facing_copy(
        f"Hola {first_name}, soy Jack de Toyota en San Rafael. Solo queria dar seguimiento a {vehicle}. "
        "Puedo ayudarle con precios, pagos mensuales, valor de intercambio o proximos pasos cuando guste. "
        "Que le gustaria revisar primero?",
        lead,
    )
    return {
        "first_touch": {
            "english": english_first_touch,
            "spanish": spanish_first_touch,
        },
        "follow_up": {
            "english": english_follow_up,
            "spanish": spanish_follow_up,
        },
    }


SPANISH_SIGNAL_WORDS = {
    "hola", "buenos", "buenas", "gracias", "precio", "pago", "pagos", "mensual",
    "carro", "auto", "coche", "quiero", "quisiera", "busco", "necesito", "familia",
    "garantia", "interesado", "interesada", "hablo", "espanol", "puede", "puedo",
    "financiamiento", "cuanto", "hoy", "manana", "si"
}


def detect_spanish_signal(text: str):
    tokens = re.findall(r"[a-z]+", (text or "").lower())
    if not tokens:
        return False
    matches = [token for token in tokens if token in SPANISH_SIGNAL_WORDS]
    return len(matches) >= 2


def translate_latest_customer_message(lead_id: str, body: dict):
    lead = get_lead_row(lead_id)
    if not lead:
        raise ValueError("Lead not found")
    safe_lead_id = sql_string(lead_id)
    sql = f"""
    SELECT row_to_json(t)::text
    FROM (
      SELECT content
      FROM lead_activities
      WHERE lead_id = '{safe_lead_id}'::uuid
        AND (
          COALESCE(direction, '') = 'INBOUND'
          OR activity_type = 'customer_reply'
        )
        AND COALESCE(TRIM(content), '') <> ''
      ORDER BY created_at DESC
      LIMIT 1
    ) t;
    """
    latest = fetch_json(sql)
    if not latest or not (latest.get("content") or "").strip():
        raise ValueError("No recent customer message found for this lead")
    source_text = normalize_customer_facing_copy(latest.get("content"), lead)
    return {
        "status": "ok",
        "source_text": source_text,
        "translation": translate_text(
            {
                "text": source_text,
                "source_language": body.get("source_language") or "Spanish",
                "target_language": body.get("target_language") or "English",
                "tone": body.get("tone") or "clear and direct for an English-speaking salesperson",
            }
        ),
    }


def get_latest_call_transcript(lead_id: str):
    safe_lead_id = sql_string(lead_id)
    sql = f"""
    SELECT row_to_json(t)::text
    FROM (
      SELECT activity_type, content, outcome, created_at
      FROM lead_activities
      WHERE lead_id = '{safe_lead_id}'::uuid
        AND (
          LOWER(COALESCE(activity_type, '')) = 'call_capture'
          OR LOWER(COALESCE(outcome, '')) LIKE '%call%'
        )
        AND COALESCE(TRIM(content), '') <> ''
      ORDER BY created_at DESC
      LIMIT 1
    ) t;
    """
    return fetch_json(sql)


def build_call_intelligence_profile(lead: dict, activities: list):
    latest_call = next(
        (
            activity
            for activity in activities
            if str(activity.get("activity_type") or "").lower() == "call_capture"
            and str(activity.get("content") or "").strip()
        ),
        None,
    )
    latest_analysis = next(
        (
            activity
            for activity in activities
            if str(activity.get("activity_type") or "").lower() == "call_intelligence_analyzed"
            and str(activity.get("content") or "").strip()
        ),
        None,
    )
    latest_outcome = next(
        (
            activity
            for activity in activities
            if str(activity.get("activity_type") or "").lower() == "call_outcome_logged"
            and str(activity.get("content") or "").strip()
        ),
        None,
    )
    analysis_payload = {}
    if latest_analysis:
        analysis_payload = parse_json_from_text((latest_analysis or {}).get("content") or "") or {}
    outcome_payload = {}
    if latest_outcome:
        outcome_payload = parse_json_from_text((latest_outcome or {}).get("content") or "") or {}
    transcript = normalize_customer_facing_copy((latest_call or {}).get("content") or "", lead)
    if not transcript and analysis_payload:
        transcript = normalize_customer_facing_copy(
            analysis_payload.get("transcript_excerpt")
            or analysis_payload.get("summary")
            or "",
            lead
        )
    if not transcript:
        transcript = normalize_customer_facing_copy((lead.get("notes_raw") or lead.get("ai_summary") or ""), lead)

    backend_products = normalize_text_list(lead.get("backend_products_interest"))
    if not transcript:
        return {
            "status": "waiting",
            "latest_call_at": (latest_call or {}).get("created_at"),
            "latest_transcript": "",
            "summary": "No call transcript is available yet. Use the call intelligence panel after a recorded call or paste a transcript.",
            "wants": [],
            "objections": [],
            "backend_signals": backend_products,
            "customer_language": (lead.get("preferred_language") or "ENGLISH").strip().upper(),
            "next_action": lead.get("next_action") or "Run call intelligence after the next customer call.",
            "recommended_follow_up": [],
            "latest_outcome": outcome_payload.get("call_outcome") or "",
            "latest_outcome_notes": outcome_payload.get("notes") or "",
            "latest_outcome_at": (latest_outcome or {}).get("created_at"),
        }

    summary = (
        analysis_payload.get("summary")
        or lead.get("ai_summary")
        or lead.get("notes_raw")
        or ""
    )
    wants = []
    if analysis_payload.get("customer_wants"):
        wants.extend(normalize_text_list(analysis_payload.get("customer_wants")))
    if lead.get("vehicle_interest"):
        wants.append(lead.get("vehicle_interest"))
    if lead.get("target_monthly_budget"):
        wants.append(f"monthly target around {format_currency(lead.get('target_monthly_budget'))}")
    if lead.get("target_down_payment"):
        wants.append(f"down payment near {format_currency(lead.get('target_down_payment'))}")
    if lead.get("preferred_language"):
        wants.append(f"language preference: {lead.get('preferred_language')}")
    objections = []
    if analysis_payload.get("objections"):
        objections.extend(normalize_text_list(analysis_payload.get("objections")))
    if lead.get("budget_sensitivity"):
        objections.append(f"budget sensitivity: {lead.get('budget_sensitivity')}")
    if lead.get("timeline"):
        objections.append(f"timeline: {lead.get('timeline')}")
    backend_signals = normalize_text_list(analysis_payload.get("backend_products_interest")) or backend_products or []
    if lead.get("backend_value_band") and lead.get("backend_value_band") != "UNKNOWN":
        backend_signals.append(f"value band {lead.get('backend_value_band')}")
    if lead.get("finance_readiness") and lead.get("finance_readiness") != "UNKNOWN":
        backend_signals.append(f"finance readiness {lead.get('finance_readiness')}")
    return {
        "status": "ready",
        "latest_call_at": (latest_analysis or latest_call or {}).get("created_at"),
        "latest_transcript": transcript,
        "summary": summary or transcript[:220],
        "wants": wants,
        "objections": objections,
        "backend_signals": list(dict.fromkeys(backend_signals)),
        "customer_language": (lead.get("preferred_language") or "ENGLISH").strip().upper(),
        "next_action": lead.get("next_action") or "Use the call transcript to set the next touch.",
        "recommended_follow_up": normalize_text_list(lead.get("next_action") or []),
        "next_call_script": finalize_call_script(lead, analysis_payload),
        "latest_outcome": outcome_payload.get("call_outcome") or "",
        "latest_outcome_notes": outcome_payload.get("notes") or "",
        "latest_outcome_at": (latest_outcome or {}).get("created_at"),
    }


def analyze_call_intelligence(lead: dict, transcript: str):
    transcript = normalize_customer_facing_copy(transcript, lead)
    if not transcript:
        raise ValueError("A call transcript is required")

    lead_name = lead.get("full_name") or "Unknown lead"
    prompt = (
        "You are Toyota OS call intelligence for a Toyota dealership finance and sales desk.\n"
        "Analyze the recorded or transcribed call below and return ONLY valid JSON.\n"
        "The customer has already been pre-notified that calls may be recorded, so you may analyze the call content for sales follow-up.\n"
        "Write the output in English even if the transcript contains Spanish; translate customer meaning into English for the salesperson.\n\n"
        "Return a JSON object with these keys:\n"
        "summary (string)\n"
        "customer_wants (array of strings)\n"
        "primary_motivation (string)\n"
        "use_case (string)\n"
        "desired_features (array of strings)\n"
        "timeline (string)\n"
        "budget_sensitivity (string: low, medium, high, unknown)\n"
        "decision_maker (string)\n"
        "objections (array of strings)\n"
        "backend_interest_score (integer 0-100)\n"
        "backend_value_band (string: LOW, MEDIUM, HIGH, VERY_HIGH, UNKNOWN)\n"
        "backend_products_interest (array of strings from: warranty, service_contract, gap, maintenance, appearance, tire_wheel, prepaid_service, carrx, 9h_ceramic)\n"
        "finance_readiness (string: UNKNOWN, CURIOUS, DISCUSSING, READY, PREAPPROVED)\n"
        "payment_preference (string)\n"
        "next_action (string)\n"
        "follow_up_task_title (string)\n"
        "follow_up_task_description (string)\n"
        "follow_up_hours (integer)\n"
        "customer_language (string: ENGLISH, SPANISH, BILINGUAL, UNKNOWN)\n"
        "call_script (string)\n"
        "For call_script, write a ready-to-say next-call script for Jack at Toyota in San Rafael.\n"
        "It must be in English, under 130 words, contain no placeholders, and use only details supported by the transcript or lead.\n"
        "The script should include: a friendly opener, one discovery question, a payment or visit bridge, one backend value bridge if supported, and an easy close.\n"
        "Do not include markdown or code fences.\n\n"
        f"Lead name: {lead_name}\n"
        f"Lead vehicle interest: {lead.get('vehicle_interest') or 'Unknown'}\n"
        f"Lead current summary: {lead.get('ai_summary') or 'None'}\n"
        f"Lead finance readiness: {lead.get('finance_readiness') or 'UNKNOWN'}\n"
        f"Lead backend interests: {', '.join(normalize_text_list(lead.get('backend_products_interest')) or ['none'])}\n\n"
        f"Transcript:\n{transcript}"
    )
    raw = call_ollama_generate(prompt)
    parsed = parse_json_from_text(raw)
    if not parsed:
        lowered = transcript.lower()
        guessed_products = []
        for product in ("warranty", "service contract", "gap", "maintenance", "appearance", "tire", "wheel", "car rx", "carrx", "9h", "ceramic"):
            if product in lowered:
                guessed_products.append("carrx" if product in {"car rx", "carrx"} else "9h_ceramic" if product in {"9h", "ceramic"} else product.replace(" ", "_"))
        parsed = {
            "summary": transcript[:220],
            "customer_wants": [lead.get("vehicle_interest") or "vehicle purchase"],
            "primary_motivation": lead.get("primary_motivation") or "Vehicle purchase",
            "use_case": lead.get("use_case") or "Personal or family driving",
            "desired_features": normalize_text_list(lead.get("desired_features"))[:5],
            "timeline": lead.get("timeline") or "Soon",
            "budget_sensitivity": lead.get("budget_sensitivity") or "unknown",
            "decision_maker": lead.get("decision_maker") or "",
            "objections": normalize_text_list(lead.get("backend_notes"))[:3],
            "backend_interest_score": min(100, 25 + len(guessed_products) * 12),
            "backend_value_band": "HIGH" if guessed_products else "MEDIUM",
            "backend_products_interest": guessed_products[:5],
            "finance_readiness": lead.get("finance_readiness") or "DISCUSSING",
            "payment_preference": lead.get("payment_preference") or "",
            "next_action": lead.get("next_action") or "Follow up with menu and payment recap.",
            "follow_up_task_title": f"Follow up with {lead_name}",
            "follow_up_task_description": "Review the call notes, confirm the vehicle, and present the menu and payment options.",
            "follow_up_hours": 24,
            "customer_language": (lead.get("preferred_language") or "ENGLISH").strip().upper(),
            "call_script": lead.get("vehicle_interest") or "",
        }

    parsed.setdefault("summary", transcript[:220])
    parsed.setdefault("customer_wants", [])
    parsed.setdefault("primary_motivation", lead.get("primary_motivation") or "")
    parsed.setdefault("use_case", lead.get("use_case") or "")
    parsed.setdefault("desired_features", [])
    parsed.setdefault("timeline", lead.get("timeline") or "")
    parsed.setdefault("budget_sensitivity", lead.get("budget_sensitivity") or "unknown")
    parsed.setdefault("decision_maker", lead.get("decision_maker") or "")
    parsed.setdefault("objections", [])
    parsed.setdefault("backend_interest_score", lead.get("backend_interest_score") or 0)
    parsed.setdefault("backend_value_band", lead.get("backend_value_band") or "UNKNOWN")
    parsed.setdefault("backend_products_interest", normalize_text_list(lead.get("backend_products_interest")))
    parsed.setdefault("finance_readiness", lead.get("finance_readiness") or "UNKNOWN")
    parsed.setdefault("payment_preference", lead.get("payment_preference") or "")
    parsed.setdefault("next_action", lead.get("next_action") or "")
    parsed.setdefault("follow_up_task_title", f"Follow up with {lead_name}")
    parsed.setdefault("follow_up_task_description", "Review the recorded call and continue the deal.")
    parsed.setdefault("follow_up_hours", 24)
    parsed.setdefault("customer_language", (lead.get("preferred_language") or "ENGLISH").strip().upper())
    parsed["call_script"] = finalize_call_script(lead, parsed)
    return parsed


def update_call_intelligence(lead_id: str, body: dict):
    lead = get_lead_row(lead_id)
    if not lead:
        raise ValueError("Lead not found")

    transcript = (body.get("transcript") or "").strip()
    if not transcript:
        latest_call = get_latest_call_transcript(lead_id)
        transcript = (latest_call or {}).get("content") or ""
    analysis = analyze_call_intelligence(lead, transcript)

    safe_lead_id = sql_string(lead_id)
    safe_summary = sql_string((analysis.get("summary") or "")[:1000])
    safe_primary = sql_string((analysis.get("primary_motivation") or "").strip())
    safe_use_case = sql_string((analysis.get("use_case") or "").strip())
    desired_features = json.dumps(normalize_text_list(analysis.get("desired_features")))
    budget_sensitivity = (analysis.get("budget_sensitivity") or "unknown").strip().lower()
    if budget_sensitivity not in {"low", "medium", "high", "unknown"}:
        budget_sensitivity = "unknown"
    safe_timeline = sql_string((analysis.get("timeline") or "").strip())
    safe_decision_maker = sql_string((analysis.get("decision_maker") or "").strip())
    objections = json.dumps(normalize_text_list(analysis.get("objections")))
    backend_interest_score = max(0, min(int(analysis.get("backend_interest_score") or 0), 100))
    backend_value_band = (analysis.get("backend_value_band") or "UNKNOWN").strip().upper()
    if backend_value_band not in {"UNKNOWN", "LOW", "MEDIUM", "HIGH", "VERY_HIGH"}:
        backend_value_band = "UNKNOWN"
    backend_products = normalize_text_list(analysis.get("backend_products_interest"))
    allowed_products = {"warranty", "service_contract", "gap", "maintenance", "appearance", "tire_wheel", "prepaid_service", "carrx", "9h_ceramic"}
    backend_products = [item for item in backend_products if normalize_key_text(item) in {normalize_key_text(value) for value in allowed_products}]
    finance_readiness = (analysis.get("finance_readiness") or "UNKNOWN").strip().upper()
    if finance_readiness not in {"UNKNOWN", "CURIOUS", "DISCUSSING", "READY", "PREAPPROVED"}:
        finance_readiness = "UNKNOWN"
    safe_payment_preference = sql_string((analysis.get("payment_preference") or "").strip())
    safe_next_action = sql_string((analysis.get("next_action") or "").strip())
    customer_language = (analysis.get("customer_language") or lead.get("preferred_language") or "ENGLISH").strip().upper()
    if customer_language not in {"ENGLISH", "SPANISH", "BILINGUAL", "UNKNOWN"}:
        customer_language = "UNKNOWN"
    follow_up_hours = max(int(analysis.get("follow_up_hours") or 24), 0)
    follow_up_title = (analysis.get("follow_up_task_title") or f"Follow up with {lead.get('full_name') or 'lead'}").strip()
    follow_up_description = (analysis.get("follow_up_task_description") or "Review the recorded call and continue the deal.").strip()
    transcript_excerpt = clean_display_text(transcript)
    transcript_excerpt = transcript_excerpt[:2000]
    call_content = {
        "summary": analysis.get("summary") or "",
        "customer_wants": normalize_text_list(analysis.get("customer_wants")),
        "objections": normalize_text_list(analysis.get("objections")),
        "backend_products_interest": backend_products,
        "call_script": analysis.get("call_script") or "",
        "transcript_excerpt": transcript_excerpt[:600],
    }
    safe_call_content = sql_string(json.dumps(call_content))
    due_at_sql = "NULL" if follow_up_hours <= 0 else f"NOW() + INTERVAL '{follow_up_hours} hours'"
    follow_up_task_sql = f"""
    INSERT INTO lead_tasks (lead_id, task_type, title, description, due_at, priority, status)
    SELECT
      '{safe_lead_id}'::uuid,
      'call_follow_up',
      '{sql_string(follow_up_title)}',
      '{sql_string(follow_up_description)}',
      {due_at_sql},
      4,
      'OPEN'
    WHERE NOT EXISTS (
      SELECT 1
      FROM lead_tasks
      WHERE lead_id = '{safe_lead_id}'::uuid
        AND task_type = 'call_follow_up'
        AND title = '{sql_string(follow_up_title)}'
        AND status = 'OPEN'
    );
    """
    run_sql(
        f"""
        WITH updated AS (
          UPDATE leads
          SET ai_summary = NULLIF('{safe_summary}', ''),
              primary_motivation = NULLIF('{safe_primary}', ''),
              use_case = NULLIF('{safe_use_case}', ''),
              desired_features = '{desired_features}'::jsonb,
              budget_sensitivity = NULLIF('{sql_string(budget_sensitivity)}', ''),
              timeline = NULLIF('{safe_timeline}', ''),
              emotional_driver = COALESCE(NULLIF(emotional_driver, ''), NULLIF('{safe_primary}', '')),
              backend_interest_score = {backend_interest_score},
              backend_value_band = '{sql_string(backend_value_band)}',
              backend_products_interest = '{sql_string(json.dumps(sorted(set(backend_products))))}'::jsonb,
              finance_readiness = '{sql_string(finance_readiness)}',
              payment_preference = NULLIF('{safe_payment_preference}', ''),
              decision_maker = NULLIF('{safe_decision_maker}', ''),
              next_action = NULLIF('{safe_next_action}', ''),
              next_action_at = CASE WHEN {follow_up_hours} > 0 THEN NOW() + INTERVAL '{follow_up_hours} hours' ELSE NULL END,
              last_inbound_at = NOW(),
              consent_recording_status = COALESCE(NULLIF(consent_recording_status, ''), 'RECORDED'),
              preferred_language = '{sql_string(customer_language)}',
              updated_at = NOW()
          WHERE id = '{safe_lead_id}'::uuid
          RETURNING
            id,
            full_name,
            ai_summary,
            primary_motivation,
            use_case,
            desired_features,
            budget_sensitivity,
            timeline,
            backend_interest_score,
            backend_value_band,
            backend_products_interest,
            finance_readiness,
            payment_preference,
            decision_maker,
            next_action,
            next_action_at,
            preferred_language,
            updated_at
        )
        SELECT row_to_json(updated)::text FROM updated;
        """
    )
    run_sql(
        f"""
        INSERT INTO lead_activities (
          lead_id,
          activity_type,
          channel,
          direction,
          content,
          outcome,
          workflow_run_id
        )
        VALUES (
          '{safe_lead_id}'::uuid,
          'call_intelligence_analyzed',
          'call',
          'INTERNAL',
          '{safe_call_content}',
          'call_intelligence_saved',
          'ui_call_intelligence'
        );
        """
    )
    run_sql(follow_up_task_sql)
    refreshed = get_lead_row(lead_id)
    activities = get_lead_activity_rows(lead_id, 12)
    return {
        "status": "updated",
        "lead": refreshed,
        "call_intelligence": build_call_intelligence_profile(refreshed, activities),
        "analysis": analysis,
    }


def create_call_script_draft(lead_id: str, body: dict):
    lead = get_lead_row(lead_id)
    if not lead:
        raise ValueError("Lead not found")

    activities = get_lead_activity_rows(lead_id, 12)
    profile = build_call_intelligence_profile(lead, activities)
    message = (body.get("message") or "").strip() or (profile.get("next_call_script") or "").strip()
    if not message:
        raise ValueError("Toyota OS needs a call script before it can queue a follow-up draft")

    channel = (body.get("channel") or "sms").strip().lower()
    if channel not in {"sms", "email"}:
        channel = "sms"

    payload = {
        "message": message,
        "draft_purpose": "call_script_follow_up",
        "source_workflow": "ui_call_script_draft",
    }
    if channel == "email":
        result = create_email_draft(lead_id, payload)
    else:
        result = create_sms_draft(lead_id, payload)
    return {
        **result,
        "channel": channel,
    }


def update_call_outcome(lead_id: str, body: dict):
    lead = get_lead_row(lead_id)
    if not lead:
        raise ValueError("Lead not found")

    allowed_outcomes = {
        "LEFT_VOICEMAIL": {
            "next_action": "Send a short follow-up and try the customer again later today.",
            "follow_up_hours": 3,
            "task_type": "call_outcome_follow_up",
            "task_title": lambda name: f"Retry {name} after voicemail",
            "task_description": lambda name, vehicle, notes: (
                f"Retry {name} after voicemail and move the {vehicle} conversation forward."
                + (f" Note: {notes}" if notes else "")
            ),
        },
        "NO_ANSWER": {
            "next_action": "Try the customer again later and keep a short text follow-up ready.",
            "follow_up_hours": 2,
            "task_type": "call_outcome_follow_up",
            "task_title": lambda name: f"Reconnect with {name}",
            "task_description": lambda name, vehicle, notes: (
                f"Try {name} again and keep the {vehicle} conversation moving."
                + (f" Note: {notes}" if notes else "")
            ),
        },
        "SPOKE_LIVE": {
            "next_action": "Keep the deal moving with the next concrete step: numbers, appointment, or vehicle confirmation.",
            "follow_up_hours": 4,
            "task_type": "call_outcome_follow_up",
            "task_title": lambda name: f"Continue live follow-up with {name}",
            "task_description": lambda name, vehicle, notes: (
                f"Continue the live conversation with {name} and move the {vehicle} deal to the next step."
                + (f" Note: {notes}" if notes else "")
            ),
        },
        "APPOINTMENT_SET": {
            "next_action": "Confirm the appointment, prep the vehicle, and have the numbers ready.",
            "follow_up_hours": 1,
            "task_type": "appointment_prep",
            "task_title": lambda name: f"Prepare appointment for {name}",
            "task_description": lambda name, vehicle, notes: (
                f"Prepare the {vehicle} appointment for {name} and make sure the next step is ready."
                + (f" Note: {notes}" if notes else "")
            ),
        },
        "NEEDS_NUMBERS": {
            "next_action": "Build the numbers and come back with a clean monthly path and ownership options.",
            "follow_up_hours": 1,
            "task_type": "numbers_follow_up",
            "task_title": lambda name: f"Send numbers to {name}",
            "task_description": lambda name, vehicle, notes: (
                f"Prepare numbers for {name} on the {vehicle} and come back with a clean structure."
                + (f" Note: {notes}" if notes else "")
            ),
        },
        "CALLBACK_REQUESTED": {
            "next_action": "Call the customer back at the requested time and pick the deal up where it paused.",
            "follow_up_hours": 2,
            "task_type": "call_outcome_follow_up",
            "task_title": lambda name: f"Call {name} back",
            "task_description": lambda name, vehicle, notes: (
                f"Call {name} back and continue the {vehicle} conversation."
                + (f" Note: {notes}" if notes else "")
            ),
        },
    }

    outcome = (body.get("call_outcome") or "").strip().upper()
    if outcome not in allowed_outcomes:
        raise ValueError("A valid call outcome is required")

    notes = (body.get("notes") or "").strip()
    config = allowed_outcomes[outcome]
    next_action = (body.get("next_action") or "").strip() or config["next_action"]
    follow_up_hours = max(int(body.get("follow_up_hours") or config["follow_up_hours"]), 0)
    lead_name = lead.get("full_name") or "customer"
    vehicle = lead.get("vehicle_interest") or lead.get("desired_model") or "vehicle"
    task_type = config["task_type"]
    task_title = config["task_title"](lead_name)
    task_description = config["task_description"](lead_name, vehicle, notes)

    current_status = str(lead.get("status") or "NEW").strip().upper()
    next_status = current_status
    if outcome == "APPOINTMENT_SET":
        next_status = "APPOINTMENT_SET"

    safe_lead_id = sql_string(lead_id)
    safe_outcome = sql_string(outcome)
    safe_notes = sql_string(notes)
    safe_next_action = sql_string(next_action)
    safe_status = sql_string(next_status)
    due_at_sql = "NULL" if follow_up_hours <= 0 else f"NOW() + INTERVAL '{follow_up_hours} hours'"
    task_title_sql = sql_string(task_title)
    task_description_sql = sql_string(task_description)

    updated = fetch_json(
        f"""
        WITH updated AS (
          UPDATE leads
          SET next_action = NULLIF('{safe_next_action}', ''),
              next_action_at = {due_at_sql},
              status = '{safe_status}',
              last_outbound_at = NOW(),
              consent_recording_status = COALESCE(NULLIF(consent_recording_status, ''), 'RECORDED'),
              updated_at = NOW()
          WHERE id = '{safe_lead_id}'::uuid
          RETURNING
            id,
            full_name,
            status,
            next_action,
            next_action_at,
            updated_at
        )
        SELECT row_to_json(updated)::text FROM updated;
        """
    )

    outcome_payload = {
        "call_outcome": outcome,
        "notes": notes,
        "next_action": next_action,
        "follow_up_hours": follow_up_hours,
    }
    run_sql(
        f"""
        INSERT INTO lead_activities (
          lead_id,
          activity_type,
          channel,
          direction,
          content,
          outcome,
          workflow_run_id
        )
        VALUES (
          '{safe_lead_id}'::uuid,
          'call_outcome_logged',
          'call',
          'OUTBOUND',
          '{sql_string(json.dumps(outcome_payload))}',
          '{safe_outcome}',
          'ui_call_outcome'
        );
        """
    )
    run_sql(
        f"""
        INSERT INTO lead_tasks (lead_id, task_type, title, description, due_at, priority, status)
        SELECT
          '{safe_lead_id}'::uuid,
          '{sql_string(task_type)}',
          '{task_title_sql}',
          '{task_description_sql}',
          {due_at_sql},
          4,
          'OPEN'
        WHERE NOT EXISTS (
          SELECT 1
          FROM lead_tasks
          WHERE lead_id = '{safe_lead_id}'::uuid
            AND task_type = '{sql_string(task_type)}'
            AND title = '{task_title_sql}'
            AND status = 'OPEN'
        );
        """
    )

    refreshed = get_lead_row(lead_id)
    activities = get_lead_activity_rows(lead_id, 12)
    return {
        "status": "updated",
        "lead": refreshed,
        "call_intelligence": build_call_intelligence_profile(refreshed, activities),
        "call_outcome": outcome,
        "notes": notes,
        "next_action": next_action,
    }


def get_mission_control():
    sql = """
    WITH lead_base AS (
      SELECT *
      FROM leads
    ),
    recent_leads AS (
      SELECT *
      FROM lead_base
      WHERE created_at >= NOW() - INTERVAL '30 days'
    ),
    first_outbound AS (
      SELECT lead_id, MIN(created_at) AS first_outbound_at
      FROM lead_activities
      WHERE direction = 'OUTBOUND'
      GROUP BY lead_id
    ),
    inbound_after_contact AS (
      SELECT DISTINCT la.lead_id
      FROM lead_activities la
      JOIN first_outbound fo ON fo.lead_id = la.lead_id
      WHERE la.direction = 'INBOUND'
        AND la.created_at >= fo.first_outbound_at
    ),
    outbound_gaps AS (
      SELECT
        lead_id,
        EXTRACT(EPOCH FROM (created_at - LAG(created_at) OVER (PARTITION BY lead_id ORDER BY created_at))) / 3600.0 AS gap_hours
      FROM lead_activities
      WHERE direction = 'OUTBOUND'
    ),
    weekly_sales AS (
      SELECT *
      FROM lead_base
      WHERE sold_at IS NOT NULL
        AND sold_at >= date_trunc('week', NOW())
        AND sold_at < date_trunc('week', NOW()) + INTERVAL '7 days'
    ),
    weekly_sales_ranked AS (
      SELECT
        id,
        full_name,
        COALESCE(net_profit, 0) AS net_profit,
        COALESCE(still_bonus_amount, 0) AS still_bonus_amount,
        ROW_NUMBER() OVER (ORDER BY COALESCE(sold_at, updated_at, created_at) ASC, created_at ASC) AS sale_rank
      FROM weekly_sales
    ),
    weekly_payroll AS (
      SELECT
        COUNT(*) AS units_sold,
        COALESCE(SUM(net_profit), 0) AS weekly_net_profit,
        COALESCE(SUM(still_bonus_amount), 0) AS weekly_stills_bonus,
        COALESCE(SUM(
          CASE
            WHEN sale_rank <= 3 THEN 100
            WHEN sale_rank <= 6 THEN 200
            WHEN sale_rank <= 9 THEN 300
            WHEN sale_rank <= 12 THEN 400
            ELSE 500
          END
        ), 0) AS unit_tier_bonus
      FROM weekly_sales_ranked
    ),
    backend_flags AS (
      SELECT
        id,
        COALESCE(backend_interest_score, 0) AS backend_interest_score,
        COALESCE(jsonb_array_length(COALESCE(backend_products_interest, '[]'::jsonb)), 0) AS backend_product_count,
        UPPER(COALESCE(backend_value_band, 'UNKNOWN')) AS backend_value_band,
        UPPER(COALESCE(finance_readiness, 'UNKNOWN')) AS finance_readiness
      FROM lead_base
    ),
    activity_counts AS (
      SELECT lead_id, COUNT(*) AS touches
      FROM lead_activities
      GROUP BY lead_id
    ),
    benchmarks AS (
      SELECT json_build_object(
        'lead_flow', json_build_object(
          'new_leads_today', (SELECT COUNT(*) FROM lead_base WHERE created_at >= date_trunc('day', NOW())),
          'pct_with_phone', ROUND(100.0 * COALESCE((SELECT COUNT(*) FROM recent_leads WHERE COALESCE(phone, '') <> ''), 0) / NULLIF((SELECT COUNT(*) FROM recent_leads), 0), 1),
          'pct_contacted_10m', ROUND(
            100.0 * COALESCE((
              SELECT COUNT(*)
              FROM recent_leads rl
              JOIN first_outbound fo ON fo.lead_id = rl.id
              WHERE fo.first_outbound_at <= rl.created_at + INTERVAL '10 minutes'
            ), 0) / NULLIF((
              SELECT COUNT(*)
              FROM recent_leads rl
              JOIN first_outbound fo ON fo.lead_id = rl.id
            ), 0),
            1
          )
        ),
        'conversion_funnel', json_build_object(
          'contact_response_rate', ROUND(
            100.0 * COALESCE((SELECT COUNT(*) FROM inbound_after_contact), 0) / NULLIF((SELECT COUNT(*) FROM first_outbound), 0),
            1
          ),
          'response_appointment_rate', ROUND(
            100.0 * COALESCE((
              SELECT COUNT(*)
              FROM lead_base l
              JOIN inbound_after_contact iac ON iac.lead_id = l.id
              WHERE l.appointment_at IS NOT NULL
            ), 0) / NULLIF((SELECT COUNT(*) FROM inbound_after_contact), 0),
            1
          ),
          'appointment_show_rate', ROUND(
            100.0 * COALESCE((
              SELECT COUNT(*)
              FROM lead_base
              WHERE appointment_at IS NOT NULL
                AND UPPER(COALESCE(status, '')) IN ('SHOWED', 'CLOSED_WON')
            ), 0) / NULLIF((SELECT COUNT(*) FROM lead_base WHERE appointment_at IS NOT NULL), 0),
            1
          ),
          'show_close_rate', ROUND(
            100.0 * COALESCE((
              SELECT COUNT(*)
              FROM lead_base
              WHERE UPPER(COALESCE(status, '')) = 'CLOSED_WON'
            ), 0) / NULLIF((
              SELECT COUNT(*)
              FROM lead_base
              WHERE UPPER(COALESCE(status, '')) IN ('SHOWED', 'CLOSED_WON')
            ), 0),
            1
          )
        ),
        'speed', json_build_object(
          'avg_first_contact_minutes', ROUND((
            SELECT AVG(EXTRACT(EPOCH FROM (fo.first_outbound_at - l.created_at)) / 60.0)
            FROM lead_base l
            JOIN first_outbound fo ON fo.lead_id = l.id
          )::numeric, 1),
          'avg_followup_gap_hours', ROUND((
            SELECT AVG(gap_hours)
            FROM outbound_gaps
            WHERE gap_hours IS NOT NULL
          )::numeric, 1),
          'avg_touches_per_lead', ROUND((
            SELECT AVG(touches)
            FROM activity_counts
          )::numeric, 1)
        ),
        'pipeline_health', json_build_object(
          'active_leads', (
            SELECT COUNT(*)
            FROM lead_base
            WHERE UPPER(COALESCE(status, '')) NOT IN ('CLOSED_WON', 'CLOSED_LOST', 'DO_NOT_CONTACT')
          ),
          'stalled_leads_48h', (
            SELECT COUNT(*)
            FROM lead_base
            WHERE UPPER(COALESCE(status, '')) NOT IN ('CLOSED_WON', 'CLOSED_LOST', 'DO_NOT_CONTACT')
              AND COALESCE(last_contact_at, created_at) < NOW() - INTERVAL '48 hours'
          ),
          'hot_leads', (
            SELECT COUNT(*)
            FROM lead_base
            WHERE COALESCE(urgency_score, 0) >= 80
               OR COALESCE(lead_score, 0) >= 80
               OR (next_action_at IS NOT NULL AND next_action_at <= NOW() + INTERVAL '24 hours')
          )
        ),
        'execution_quality', json_build_object(
          'pct_messages_approved', ROUND(
            100.0 * COALESCE((SELECT COUNT(*) FROM approval_queue WHERE approval_status = 'APPROVED'), 0) / NULLIF((SELECT COUNT(*) FROM approval_queue), 0),
            1
          ),
          'pct_messages_blocked', ROUND(
            100.0 * COALESCE((SELECT COUNT(*) FROM approval_queue WHERE safety_check_status = 'BLOCKED'), 0) / NULLIF((SELECT COUNT(*) FROM approval_queue), 0),
            1
          ),
          'avg_lead_score_sold', ROUND((
            SELECT AVG(lead_score)
            FROM lead_base
            WHERE UPPER(COALESCE(status, '')) = 'CLOSED_WON'
          )::numeric, 1),
          'avg_lead_score_open', ROUND((
            SELECT AVG(lead_score)
            FROM lead_base
            WHERE UPPER(COALESCE(status, '')) NOT IN ('CLOSED_WON', 'CLOSED_LOST', 'DO_NOT_CONTACT')
          )::numeric, 1),
          'tasks_completion_rate', ROUND(
            100.0 * COALESCE((SELECT COUNT(*) FROM lead_tasks WHERE status = 'COMPLETED'), 0) / NULLIF((SELECT COUNT(*) FROM lead_tasks), 0),
            1
          )
        ),
        'backend_opportunity', json_build_object(
          'leads_with_backend_interest', (
            SELECT COUNT(*)
            FROM backend_flags
            WHERE backend_interest_score >= 60
               OR backend_product_count > 0
          ),
          'backend_interest_rate', ROUND(
            100.0 * COALESCE((
              SELECT COUNT(*)
              FROM backend_flags
              WHERE backend_interest_score >= 60
                 OR backend_product_count > 0
            ), 0) / NULLIF((SELECT COUNT(*) FROM lead_base), 0),
            1
          ),
          'high_backend_value_leads', (
            SELECT COUNT(*)
            FROM backend_flags
            WHERE backend_value_band IN ('HIGH', 'VERY_HIGH')
          ),
          'finance_ready_leads', (
            SELECT COUNT(*)
            FROM backend_flags
            WHERE finance_readiness IN ('READY', 'PREAPPROVED')
          ),
          'avg_backend_interest_score', ROUND((
            SELECT AVG(backend_interest_score)
            FROM backend_flags
          )::numeric, 1)
        ),
        'backend_products', json_build_object(
          'warranty_interest', (
            SELECT COUNT(*)
            FROM lead_base
            WHERE COALESCE(backend_products_interest, '[]'::jsonb) ? 'warranty'
          ),
          'service_contract_interest', (
            SELECT COUNT(*)
            FROM lead_base
            WHERE COALESCE(backend_products_interest, '[]'::jsonb) ? 'service_contract'
          ),
          'gap_interest', (
            SELECT COUNT(*)
            FROM lead_base
            WHERE COALESCE(backend_products_interest, '[]'::jsonb) ? 'gap'
          ),
          'maintenance_interest', (
            SELECT COUNT(*)
            FROM lead_base
            WHERE COALESCE(backend_products_interest, '[]'::jsonb) ? 'maintenance'
          ),
          'appearance_interest', (
            SELECT COUNT(*)
            FROM lead_base
            WHERE COALESCE(backend_products_interest, '[]'::jsonb) ? 'appearance'
          )
        ),
        'compensation', json_build_object(
          'units_sold_this_week', (SELECT units_sold FROM weekly_payroll),
          'unit_tier_bonus', ROUND((SELECT unit_tier_bonus FROM weekly_payroll)::numeric, 2),
          'stills_bonus', ROUND((SELECT weekly_stills_bonus FROM weekly_payroll)::numeric, 2),
          'weekly_net_profit', ROUND((SELECT weekly_net_profit FROM weekly_payroll)::numeric, 2),
          'net_bonus_goal', 27000,
          'net_bonus_earned', CASE WHEN (SELECT weekly_net_profit FROM weekly_payroll) >= 27000 THEN 2700 ELSE 0 END,
          'units_to_next_tier', CASE
            WHEN (SELECT units_sold FROM weekly_payroll) < 3 THEN 3 - (SELECT units_sold FROM weekly_payroll)
            WHEN (SELECT units_sold FROM weekly_payroll) < 6 THEN 6 - (SELECT units_sold FROM weekly_payroll)
            WHEN (SELECT units_sold FROM weekly_payroll) < 9 THEN 9 - (SELECT units_sold FROM weekly_payroll)
            WHEN (SELECT units_sold FROM weekly_payroll) < 12 THEN 12 - (SELECT units_sold FROM weekly_payroll)
            ELSE 0
          END,
          'next_unit_rate', CASE
            WHEN (SELECT units_sold FROM weekly_payroll) < 3 THEN 100
            WHEN (SELECT units_sold FROM weekly_payroll) < 6 THEN 200
            WHEN (SELECT units_sold FROM weekly_payroll) < 9 THEN 300
            WHEN (SELECT units_sold FROM weekly_payroll) < 12 THEN 400
            ELSE 500
          END,
          'gross_to_bonus_goal', GREATEST(27000 - (SELECT weekly_net_profit FROM weekly_payroll), 0),
          'estimated_total_bonus', ROUND((
            (SELECT unit_tier_bonus FROM weekly_payroll)
            + (SELECT weekly_stills_bonus FROM weekly_payroll)
            + CASE WHEN (SELECT weekly_net_profit FROM weekly_payroll) >= 27000 THEN 2700 ELSE 0 END
          )::numeric, 2)
        ),
        'benchmark_targets', json_build_object(
          'response_rate', '35-50%+',
          'appointment_set_rate', '20-30%',
          'show_rate', '60-75%',
          'close_rate', '20-30% of shows'
        ),
          'notes', json_build_object(
          'window', 'Most rate metrics use the current Toyota OS dataset, with lead flow based on the last 30 days and per-day lead count for today.',
          'inference', 'Show and close metrics now use canonical lead statuses, primarily SHOWED and CLOSED_WON, instead of non-canonical dealership outcome labels.',
          'backend', 'Backend opportunity tracks appetite for warranty, service contract, GAP, maintenance, and appearance products so Toyota OS can surface backend gross potential alongside selling activity.',
          'compensation', 'Weekly compensation tracks your stair-step unit bonus, stills, and the $27,000 net profit gate that unlocks the $2,700 store bonus.'
        )
      ) AS payload
    )
    SELECT json_build_object(
      'summary', json_build_object(
        'total_leads', (SELECT COUNT(*) FROM leads),
        'pending_queue', (SELECT COUNT(*) FROM approval_queue WHERE approval_status = 'PENDING'),
        'open_tasks', (SELECT COUNT(*) FROM lead_tasks WHERE status = 'OPEN'),
        'latest_execution', (
          SELECT json_build_object(
            'id', id,
            'status', status,
            'finished', finished,
            'started_at', "startedAt",
            'stopped_at', "stoppedAt"
          )
          FROM execution_entity
          WHERE "workflowId" = 'k8qW6kaAZSCEurCx'
          ORDER BY id DESC
          LIMIT 1
        )
      ),
      'benchmarks', (SELECT payload FROM benchmarks),
      'selected_lead', (
        SELECT row_to_json(t)
        FROM (
          SELECT
            l.id,
            l.full_name,
            l.phone,
            l.email,
            l.vehicle_interest,
            l.source,
            l.status,
            l.lead_score,
            l.urgency_score,
            l.backend_interest_score,
            l.backend_value_band,
            l.backend_products_interest,
            l.finance_readiness,
            l.routeone_stage,
            l.routeone_missing_stips,
            l.routeone_next_action,
            l.routeone_notes,
            l.jacket_status,
            l.jacket_missing_items,
            l.jacket_print_queue,
            l.jacket_upload_queue,
            l.jacket_notes,
            l.delivery_status,
            l.routeone_last_updated_at,
            l.jacket_last_updated_at,
            l.net_profit,
            l.still_bonus_amount,
            l.next_action,
            l.ai_summary,
            COALESCE(
              (
                SELECT lt.status
                FROM lead_tasks lt
                WHERE lt.lead_id = l.id
                ORDER BY lt.created_at DESC
                LIMIT 1
              ),
              'NONE'
            ) AS task_status,
            COALESCE(
              (
                SELECT aq.approval_status
                FROM approval_queue aq
                WHERE aq.lead_id = l.id
                ORDER BY aq.created_at DESC
                LIMIT 1
              ),
              'NONE'
            ) AS approval_status,
            COALESCE(
              (
                SELECT COALESCE(aq.edited_message_body, aq.original_message_body)
                FROM approval_queue aq
                WHERE aq.lead_id = l.id
                ORDER BY aq.created_at DESC
                LIMIT 1
              ),
              ''
            ) AS latest_draft
          FROM leads l
          ORDER BY l.updated_at DESC
          LIMIT 1
        ) t
      ),
      'runtime_trace', (
        SELECT COALESCE(json_agg(row_to_json(t)), '[]'::json)
        FROM (
          SELECT 'OK' AS state, 'webhook received' AS label, 1 AS ord
          UNION ALL SELECT 'OK', 'lead upserted in Postgres', 2
          UNION ALL SELECT 'OK', 'lead scored', 3
          UNION ALL SELECT 'OK', 'first-contact task created', 4
          UNION ALL SELECT 'OK', 'approval queue row inserted', 5
          UNION ALL SELECT 'OK', 'lead activity logged', 6
          ORDER BY ord
        ) t
      ),
      'recent_activity', (
        SELECT COALESCE(json_agg(row_to_json(t)), '[]'::json)
        FROM (
          SELECT
            la.id,
            COALESCE(l.full_name, 'Unknown lead') AS lead_name,
            la.activity_type,
            la.outcome,
            la.content,
            la.created_at
          FROM lead_activities la
          LEFT JOIN leads l ON l.id = la.lead_id
          ORDER BY la.created_at DESC
          LIMIT 8
        ) t
      ),
      'schedule', (
        SELECT COALESCE(json_agg(row_to_json(t)), '[]'::json)
        FROM (
          SELECT
            id,
            block_type,
            title,
            instructions,
            start_time,
            end_time,
            status
          FROM daily_schedule_blocks
          ORDER BY start_time ASC
          LIMIT 8
        ) t
      )
    )::text;
    """
    return fetch_json(sql)


def get_leads():
    sql = """
    SELECT COALESCE(json_agg(row_to_json(t)), '[]'::json)::text
    FROM (
      SELECT
        id,
        full_name,
        phone,
        email,
        preferred_language,
        vehicle_interest,
        source,
        status,
        lead_score,
        urgency_score,
        backend_interest_score,
        backend_value_band,
        routeone_stage,
        routeone_missing_stips,
        routeone_next_action,
        routeone_notes,
        jacket_status,
        jacket_missing_items,
        jacket_print_queue,
        jacket_upload_queue,
        jacket_notes,
        delivery_status,
        routeone_last_updated_at,
        jacket_last_updated_at,
        next_action,
        updated_at
      FROM leads
      ORDER BY updated_at DESC
      LIMIT 50
    ) t;
    """
    return fetch_json(sql)


def get_lead_detail(lead_id: str):
    auto_detected = auto_detect_lead_language(lead_id)
    safe_id = sql_string(lead_id)
    sql = f"""
    SELECT json_build_object(
      'lead', (
        SELECT row_to_json(t)
        FROM (
          SELECT
            id,
            full_name,
            phone,
            email,
            preferred_language,
            vehicle_interest,
            desired_make,
            desired_model,
            desired_trim,
            desired_year,
            desired_powertrain,
            desired_body_style,
            vehicle_match_confidence,
            target_monthly_budget,
            target_down_payment,
            estimated_credit_band,
            estimated_credit_score,
            estimated_apr,
            payment_term_months,
            source,
            source_system,
            source_record_id,
            status,
            lead_score,
            urgency_score,
            ai_confidence,
            backend_interest_score,
            backend_value_band,
            backend_products_interest,
            finance_readiness,
            routeone_stage,
            routeone_missing_stips,
            routeone_next_action,
            routeone_notes,
            jacket_status,
            jacket_missing_items,
            jacket_print_queue,
            jacket_upload_queue,
            jacket_notes,
            delivery_status,
            routeone_last_updated_at,
            jacket_last_updated_at,
            payment_preference,
            backend_notes,
            sold_at,
            front_gross,
            backend_gross,
            net_profit,
            still_name,
            still_bonus_amount,
            next_action,
            next_action_at,
            ai_summary,
            notes_raw,
            updated_at
          FROM leads
          WHERE id = '{safe_id}'::uuid
        ) t
      ),
      'tasks', (
        SELECT COALESCE(json_agg(row_to_json(t)), '[]'::json)
        FROM (
          SELECT id, task_type, title, description, due_at, priority, status, created_at
          FROM lead_tasks
          WHERE lead_id = '{safe_id}'::uuid
          ORDER BY created_at DESC
          LIMIT 20
        ) t
      ),
      'queue', (
        SELECT COALESCE(json_agg(row_to_json(t)), '[]'::json)
        FROM (
          SELECT id, approval_status, safety_check_status, safety_block_reason, sent_at, draft_purpose, message_type, created_at,
                 COALESCE(edited_message_body, original_message_body) AS message_body,
                 reviewer_name, review_notes
          FROM approval_queue
          WHERE lead_id = '{safe_id}'::uuid
          ORDER BY created_at DESC
          LIMIT 20
        ) t
      ),
      'activity', (
        SELECT COALESCE(json_agg(row_to_json(t)), '[]'::json)
        FROM (
          SELECT id, activity_type, channel, direction, content, outcome, created_at
          FROM lead_activities
          WHERE lead_id = '{safe_id}'::uuid
          ORDER BY created_at DESC
          LIMIT 20
        ) t
      )
    )::text;
    """
    payload = fetch_json(sql)
    if not payload:
        return None
    if auto_detected:
        payload["lead"]["preferred_language"] = auto_detected.get("preferred_language")
    lead = payload.get("lead") or {}
    activities = payload.get("activity") or []
    profile = infer_vehicle_profile(lead, activities)
    payload["vehicle_intelligence"] = {
        **profile,
        "talk_track": build_vehicle_talk_track(profile),
        "credit_tiers": get_credit_tiers(),
        "source_notes": get_vehicle_catalog().get("source_notes", {}),
    }
    payload["call_intelligence"] = build_call_intelligence_profile(lead, activities)
    payload["script_library"] = build_sales_scripts(lead)
    return payload


def get_lead_row(lead_id: str):
    safe_id = sql_string(lead_id)
    sql = f"""
    SELECT row_to_json(t)::text
    FROM (
      SELECT
        id,
        full_name,
        phone,
        email,
        preferred_language,
        vehicle_interest,
        desired_make,
        desired_model,
        desired_trim,
        desired_year,
        desired_powertrain,
        desired_body_style,
        vehicle_match_confidence,
        target_monthly_budget,
        target_down_payment,
        estimated_credit_band,
        estimated_credit_score,
        estimated_apr,
        payment_term_months,
        source,
        ai_summary,
        backend_interest_score,
        backend_value_band,
        backend_products_interest,
        finance_readiness,
        routeone_stage,
        routeone_missing_stips,
        routeone_next_action,
        routeone_notes,
        jacket_status,
        jacket_missing_items,
        jacket_print_queue,
        jacket_upload_queue,
        jacket_notes,
        delivery_status,
        routeone_last_updated_at,
        jacket_last_updated_at,
        payment_preference,
        backend_notes,
        sold_at,
        front_gross,
        backend_gross,
        net_profit,
        still_name,
        still_bonus_amount,
        next_action,
        status
      FROM leads
      WHERE id = '{safe_id}'::uuid
      LIMIT 1
    ) t;
    """
    return fetch_json(sql)


def get_lead_activity_rows(lead_id: str, limit: int = 12):
    safe_id = sql_string(lead_id)
    sql = f"""
    SELECT COALESCE(json_agg(row_to_json(t)), '[]'::json)::text
    FROM (
      SELECT activity_type, content, outcome, created_at
      FROM lead_activities
      WHERE lead_id = '{safe_id}'::uuid
      ORDER BY created_at DESC
      LIMIT {int(limit)}
    ) t;
    """
    return fetch_json(sql) or []


def update_vehicle_intelligence(lead_id: str):
    lead = get_lead_row(lead_id)
    if not lead:
        raise ValueError("Lead not found")
    activities = get_lead_activity_rows(lead_id, 12)
    profile = infer_vehicle_profile(lead, activities)
    if not profile.get("catalog_match"):
        return {
            "status": "no_match",
            "vehicle_intelligence": {
                **profile,
                "talk_track": [],
                "activities_scanned": len(activities),
            }
        }

    safe_lead_id = sql_string(lead_id)
    safe_model = sql_string(profile.get("desired_model") or "")
    safe_trim = sql_string(profile.get("desired_trim") or "")
    safe_powertrain = sql_string(profile.get("desired_powertrain") or "")
    safe_body_style = sql_string(profile.get("desired_body_style") or "")
    desired_year_sql = "NULL" if not profile.get("desired_year") else str(int(profile["desired_year"]))
    run_sql(
        f"""
        UPDATE leads
        SET desired_make = 'Toyota',
            desired_model = NULLIF('{safe_model}', ''),
            desired_trim = NULLIF('{safe_trim}', ''),
            desired_year = {desired_year_sql},
            desired_powertrain = NULLIF('{safe_powertrain}', ''),
            desired_body_style = NULLIF('{safe_body_style}', ''),
            vehicle_match_confidence = {profile.get("vehicle_match_confidence", 0)},
            updated_at = NOW()
        WHERE id = '{safe_lead_id}'::uuid;
        """
    )
    talk_track = build_vehicle_talk_track(profile)
    return {
        "status": "updated",
        "vehicle_intelligence": {
            **profile,
            "talk_track": talk_track,
            "activities_scanned": len(activities),
        }
    }


def update_vehicle_profile(lead_id: str, body: dict):
    lead = get_lead_row(lead_id)
    if not lead:
        raise ValueError("Lead not found")
    safe_lead_id = sql_string(lead_id)
    desired_make = sql_string((body.get("desired_make") or "").strip())
    desired_model = sql_string((body.get("desired_model") or "").strip())
    desired_trim = sql_string((body.get("desired_trim") or "").strip())
    desired_powertrain = sql_string((body.get("desired_powertrain") or "").strip())
    desired_body_style = sql_string((body.get("desired_body_style") or "").strip())
    desired_year = int_value(body.get("desired_year"), 0)
    confidence = float(body.get("vehicle_match_confidence") or 0.6)
    year_sql = "NULL" if desired_year <= 0 else str(desired_year)
    run_sql(
        f"""
        UPDATE leads
        SET desired_make = NULLIF('{desired_make}', ''),
            desired_model = NULLIF('{desired_model}', ''),
            desired_trim = NULLIF('{desired_trim}', ''),
            desired_year = {year_sql},
            desired_powertrain = NULLIF('{desired_powertrain}', ''),
            desired_body_style = NULLIF('{desired_body_style}', ''),
            vehicle_match_confidence = {round(max(min(confidence, 0.99), 0.1), 2)},
            updated_at = NOW()
        WHERE id = '{safe_lead_id}'::uuid;
        """
    )
    refreshed = get_lead_row(lead_id)
    activities = get_lead_activity_rows(lead_id, 12)
    profile = infer_vehicle_profile(refreshed, activities)
    return {
        "status": "updated",
        "lead": refreshed,
        "vehicle_intelligence": {
            **profile,
            "talk_track": build_vehicle_talk_track(profile),
            "activities_scanned": len(activities),
        },
    }


def update_payment_profile(lead_id: str, body: dict):
    lead = get_lead_row(lead_id)
    if not lead:
        raise ValueError("Lead not found")
    safe_lead_id = sql_string(lead_id)
    target_monthly_budget = money_value(body.get("target_monthly_budget"), 0)
    target_down_payment = money_value(body.get("target_down_payment"), 0)
    estimated_credit_band = (body.get("estimated_credit_band") or "UNKNOWN").strip().upper()
    estimated_credit_score = int_value(body.get("estimated_credit_score"), 0)
    estimated_apr = float(body.get("estimated_apr") or 0)
    payment_term_months = int_value(body.get("payment_term_months"), 0)
    credit_score_sql = "NULL" if estimated_credit_score <= 0 else str(estimated_credit_score)
    apr_sql = "NULL" if estimated_apr <= 0 else str(round(estimated_apr, 3))
    term_sql = "NULL" if payment_term_months <= 0 else str(payment_term_months)
    run_sql(
        f"""
        UPDATE leads
        SET target_monthly_budget = {target_monthly_budget or 0},
            target_down_payment = {target_down_payment or 0},
            estimated_credit_band = '{sql_string(estimated_credit_band)}',
            estimated_credit_score = {credit_score_sql},
            estimated_apr = {apr_sql},
            payment_term_months = {term_sql},
            updated_at = NOW()
        WHERE id = '{safe_lead_id}'::uuid;
        """
    )
    return {
        "status": "updated",
        "lead": get_lead_row(lead_id)
    }


def get_queue():
    sql = """
    SELECT COALESCE(json_agg(row_to_json(t)), '[]'::json)::text
    FROM (
      SELECT
        aq.id,
        aq.lead_id,
        l.full_name,
        l.phone,
        l.vehicle_interest,
        aq.source_workflow,
        aq.message_type,
        aq.draft_purpose,
        aq.approval_status,
        aq.safety_check_status,
        aq.safety_block_reason,
        aq.sent_at,
        aq.created_at,
        COALESCE(aq.edited_message_body, aq.original_message_body) AS message_body
      FROM approval_queue aq
      JOIN leads l ON l.id = aq.lead_id
      ORDER BY aq.created_at DESC
      LIMIT 50
    ) t;
    """
    return fetch_json(sql)


def get_queue_review():
    sql = """
    SELECT COALESCE(json_agg(row_to_json(t)), '[]'::json)::text
    FROM (
      SELECT
        aq.id,
        aq.lead_id,
        l.full_name,
        l.phone,
        l.vehicle_interest,
        aq.source_workflow,
        aq.message_type,
        aq.draft_purpose,
        aq.approval_status,
        aq.safety_check_status,
        aq.safety_block_reason,
        aq.sent_at,
        aq.created_at,
        aq.updated_at,
        COALESCE(aq.edited_message_body, aq.original_message_body) AS message_body
      FROM approval_queue aq
      JOIN leads l ON l.id = aq.lead_id
      WHERE aq.approval_status IN ('PENDING', 'APPROVED')
         OR aq.safety_check_status = 'BLOCKED'
      ORDER BY aq.updated_at DESC, aq.created_at DESC
      LIMIT 100
    ) t;
    """
    return fetch_json(sql)


def get_workflow_errors(limit: int = 100):
    safe_limit = max(1, min(int(limit), 250))
    sql = f"""
    SELECT COALESCE(json_agg(row_to_json(t)), '[]'::json)::text
    FROM (
      SELECT
        id,
        workflow_name,
        error_message,
        payload,
        created_at
      FROM workflow_errors
      ORDER BY created_at DESC
      LIMIT {safe_limit}
    ) t;
    """
    return fetch_json(sql)


def build_integrations_status():
    return {
        "approval": {
            "mode": APPROVAL_MODE,
            "fallback_mode": APPROVAL_FALLBACK_MODE,
            "intake_url": INTAKE_URL,
            "safety_control_url": SAFETY_CONTROL_URL,
            "outbound_authority": "toyota_os",
            "policy": {
                "default_customer_outbound": "approval_queue_only",
                "drivecentric_auto_send": "disable_or_log_only",
                "duplicate_protection": [
                    "approval_queue gate",
                    "message hash",
                    "cooldown checks",
                    "activity sync before draft generation",
                ],
            },
        },
        "google_calendar": build_google_status(),
        "resend": build_resend_status(),
        "platforms": build_platform_registry(),
    }


def build_platform_registry():
    return {
        "outbound_authority": {
            "system": "toyota_os",
            "reason": "Customer-facing outbound messaging should be approved and dispatched from Toyota OS to avoid duplicate sends across platforms.",
        },
        "platforms": [
            {
                "name": "DriveCentric",
                "category": "crm",
                "priority": "high",
                "direction": "bidirectional_with_outbound_guardrails",
                "recommended_mode": "api_or_webhook",
                "messaging_policy": "inbound_activity_and_status_sync_only_unless_toyota_os_is_dispatch_authority",
                "notes": [
                    "Primary CRM and first integration target.",
                    "Sync leads, appointments, tasks, ownership, inbound messages, and outbound message events.",
                    "Disable DriveCentric auto messaging when Toyota OS is generating outreach, or downgrade DriveCentric automations to log-only.",
                ],
            },
            {
                "name": "Dealer Daily",
                "category": "dealer_ops",
                "priority": "high",
                "direction": "read_heavy_selective_writeback",
                "recommended_mode": "approved_export_or_api",
                "messaging_policy": "no_customer_messaging_authority",
                "notes": [
                    "Use for deal and dealership operational context, not as the customer messaging source.",
                    "Prefer Toyota-approved integration points over browser automation.",
                ],
            },
            {
                "name": "Tekion",
                "category": "dms_crm",
                "priority": "medium",
                "direction": "inbound_first",
                "recommended_mode": "csv_or_api_adapter",
                "messaging_policy": "sync_activity_before_new_draft_generation",
                "notes": [
                    "Existing adapter branch already exists for Tekion CSV-style ingestion.",
                ],
            },
            {
                "name": "vAuto",
                "category": "inventory",
                "priority": "high",
                "direction": "inbound_to_toyota_os",
                "recommended_mode": "inventory_feed",
                "messaging_policy": "no_customer_messaging_authority",
                "notes": [
                    "Use for inventory availability, pricing position, and merchandising context.",
                ],
            },
            {
                "name": "RouteOne",
                "category": "finance",
                "priority": "medium",
                "direction": "status_sync",
                "recommended_mode": "api_or_manual_checkpoint",
                "messaging_policy": "no_customer_messaging_authority",
                "notes": [
                    "Treat as finance workflow/status context rather than a lead-generation source.",
                ],
            },
            {
                "name": "AutoHub",
                "category": "sales_ops",
                "priority": "medium",
                "direction": "inbound_first",
                "recommended_mode": "api_or_csv",
                "messaging_policy": "no_customer_messaging_authority",
                "notes": [
                    "Map only the operational data Toyota OS needs, not every field the system exposes.",
                ],
            },
            {
                "name": "Purple Cloud",
                "category": "delivery_f_and_i",
                "priority": "low",
                "direction": "status_sync",
                "recommended_mode": "manual_or_api",
                "messaging_policy": "no_customer_messaging_authority",
                "notes": [
                    "Best handled as milestone/status sync unless customer communications originate there.",
                ],
            },
            {
                "name": "comTracker",
                "category": "telecom",
                "priority": "medium",
                "direction": "inbound_activity",
                "recommended_mode": "call_log_import",
                "messaging_policy": "no_customer_messaging_authority",
                "notes": [
                    "Useful for call logs, missed calls, and possibly recordings or dispositions.",
                ],
            },
            {
                "name": "Dealer Guard",
                "category": "compliance_security",
                "priority": "low",
                "direction": "manual_or_reference_only",
                "recommended_mode": "manual",
                "messaging_policy": "no_customer_messaging_authority",
                "notes": [
                    "Treat as access/compliance tooling unless you later discover usable APIs.",
                ],
            },
            {
                "name": "Key Machine iLot",
                "category": "store_ops",
                "priority": "low",
                "direction": "manual_or_reference_only",
                "recommended_mode": "manual",
                "messaging_policy": "no_customer_messaging_authority",
                "notes": [
                    "Operational access tool, not part of customer lead orchestration.",
                ],
            },
            {
                "name": "Trip Pad",
                "category": "store_ops",
                "priority": "low",
                "direction": "manual_or_reference_only",
                "recommended_mode": "manual",
                "messaging_policy": "no_customer_messaging_authority",
                "notes": [
                    "Treat as operational hardware/software access, not lead system integration.",
                ],
            },
            {
                "name": "HR and workstation provisioning tools",
                "category": "identity_access",
                "priority": "excluded",
                "direction": "do_not_integrate_into_lead_flow",
                "recommended_mode": "manual",
                "messaging_policy": "not_applicable",
                "notes": [
                    "Includes Tekion HR, PC/Windows HR, eMail HR, and work tablet provisioning from the checklist image.",
                    "These should stay outside the Toyota OS sales integration layer.",
                ],
            },
        ],
    }


def repair_queue_item(queue_id: str, action: str):
    current = get_queue_item(queue_id)
    if not current:
        raise ValueError("Queue item not found")

    safe_id = sql_string(queue_id)
    if action == "reset_block":
        sql = f"""
        WITH updated AS (
          UPDATE approval_queue
          SET safety_check_status = 'NOT_RUN',
              safety_block_reason = NULL,
              blocked_at = NULL,
              updated_at = NOW()
          WHERE id = '{safe_id}'::uuid
          RETURNING id, approval_status, safety_check_status, safety_block_reason, blocked_at, updated_at
        )
        SELECT row_to_json(updated)::text FROM updated;
        """
        result = fetch_json(sql)
        log_workflow_error(
            "ui_queue_repair",
            "Queue block reset for replay",
            {
                "approval_queue_id": queue_id,
                "previous_safety_check_status": current.get("safety_check_status"),
            },
        )
        return {"status": "reset", "action": action, "queue_item": result}

    if action == "reopen_review":
        if current.get("sent_at"):
            raise ValueError("Cannot reopen review for a message that has already been sent")
        sql = f"""
        WITH updated AS (
          UPDATE approval_queue
          SET approval_status = 'PENDING',
              safety_check_status = 'NOT_RUN',
              safety_block_reason = NULL,
              blocked_at = NULL,
              updated_at = NOW()
          WHERE id = '{safe_id}'::uuid
          RETURNING id, approval_status, safety_check_status, safety_block_reason, blocked_at, updated_at
        )
        SELECT row_to_json(updated)::text FROM updated;
        """
        result = fetch_json(sql)
        log_workflow_error(
            "ui_queue_repair",
            "Queue item reopened for review",
            {
                "approval_queue_id": queue_id,
                "previous_approval_status": current.get("approval_status"),
            },
        )
        return {"status": "reopened", "action": action, "queue_item": result}

    raise ValueError("Unsupported queue repair action")


def create_email_draft(lead_id: str, body: dict):
    lead = get_lead_row(lead_id)
    if not lead:
        raise ValueError("Lead not found")
    if not (lead.get("email") or "").strip():
        raise ValueError("Lead does not have an email address")

    raw_message = (body.get("message") or "").strip()
    if not raw_message:
        vehicle = lead.get("vehicle_interest") or "your Toyota"
        raw_message = (
            f"Hi {lead.get('full_name') or 'there'}, this is Jack with Toyota. "
            f"I wanted to follow up on the {vehicle} and see what questions you have. "
            "Let me know what you're looking for and the best time to connect."
        )

    draft_purpose = (body.get("draft_purpose") or "manual_email_follow_up").strip()
    source_workflow = (body.get("source_workflow") or "ui_manual_email_draft").strip()
    safe_lead_id = sql_string(lead_id)
    safe_body = sql_string(raw_message)
    safe_purpose = sql_string(draft_purpose)
    safe_source_workflow = sql_string(source_workflow)

    dedupe_sql = f"""
    SELECT row_to_json(t)::text
    FROM (
      SELECT id, approval_status, created_at
      FROM approval_queue
      WHERE lead_id = '{safe_lead_id}'::uuid
        AND message_type = 'email'
        AND draft_purpose = '{safe_purpose}'
        AND approval_status = 'PENDING'
        AND COALESCE(edited_message_body, original_message_body) = '{safe_body}'
      ORDER BY created_at DESC
      LIMIT 1
    ) t;
    """
    existing = fetch_json(dedupe_sql)
    if existing:
        return {"status": "existing", "queue_item": existing}

    insert_sql = f"""
    WITH inserted AS (
      INSERT INTO approval_queue (
        lead_id,
        source_workflow,
        source_execution_id,
        message_type,
        draft_purpose,
        original_message_body,
        approval_status,
        safety_check_status,
        created_at,
        updated_at
      )
      VALUES (
        '{safe_lead_id}'::uuid,
        '{safe_source_workflow}',
        NULL,
        'email',
        '{safe_purpose}',
        '{safe_body}',
        'PENDING',
        'NOT_RUN',
        NOW(),
        NOW()
      )
      RETURNING id, approval_status, created_at
    )
    SELECT row_to_json(inserted)::text FROM inserted;
    """
    queue_item = fetch_json(insert_sql)
    run_sql(
        f"""
        INSERT INTO lead_activities (lead_id, activity_type, channel, direction, content, outcome, workflow_run_id)
        VALUES (
          '{safe_lead_id}'::uuid,
          'email_draft_created',
          'email',
          'OUTBOUND',
          '{safe_body}',
          'pending_approval',
          '{safe_source_workflow}'
        );
        """
    )
    return {"status": "created", "queue_item": queue_item}


def update_backend_profile(lead_id: str, body: dict):
    lead = get_lead_row(lead_id)
    if not lead:
        raise ValueError("Lead not found")

    backend_interest_score = max(0, min(int(body.get("backend_interest_score") or 0), 100))
    backend_value_band = (body.get("backend_value_band") or "UNKNOWN").strip().upper()
    if backend_value_band not in {"UNKNOWN", "LOW", "MEDIUM", "HIGH", "VERY_HIGH"}:
        backend_value_band = "UNKNOWN"
    finance_readiness = (body.get("finance_readiness") or "UNKNOWN").strip().upper()
    if finance_readiness not in {"UNKNOWN", "CURIOUS", "DISCUSSING", "READY", "PREAPPROVED"}:
        finance_readiness = "UNKNOWN"
    payment_preference = (body.get("payment_preference") or "").strip()
    backend_notes = (body.get("backend_notes") or "").strip()

    allowed_products = {"warranty", "service_contract", "gap", "maintenance", "appearance", "tire_wheel", "prepaid_service", "carrx", "9h_ceramic"}
    products = body.get("backend_products_interest") or []
    if not isinstance(products, list):
        products = []
    products = [str(item).strip().lower() for item in products if str(item).strip().lower() in allowed_products]
    products_json = json.dumps(sorted(set(products)))

    safe_lead_id = sql_string(lead_id)
    safe_value_band = sql_string(backend_value_band)
    safe_finance_readiness = sql_string(finance_readiness)
    safe_payment_preference = sql_string(payment_preference)
    safe_backend_notes = sql_string(backend_notes)
    safe_products = sql_string(products_json)

    sql = f"""
    WITH updated AS (
      UPDATE leads
      SET backend_interest_score = {backend_interest_score},
          backend_value_band = '{safe_value_band}',
          backend_products_interest = '{safe_products}'::jsonb,
          finance_readiness = '{safe_finance_readiness}',
          payment_preference = NULLIF('{safe_payment_preference}', ''),
          backend_notes = NULLIF('{safe_backend_notes}', ''),
          updated_at = NOW()
      WHERE id = '{safe_lead_id}'::uuid
      RETURNING
        id,
        full_name,
        backend_interest_score,
        backend_value_band,
        backend_products_interest,
        finance_readiness,
        payment_preference,
        backend_notes,
        updated_at
    )
    SELECT row_to_json(updated)::text FROM updated;
    """
    updated = fetch_json(sql)
    run_sql(
        f"""
        INSERT INTO lead_activities (lead_id, activity_type, channel, direction, content, outcome, workflow_run_id)
        VALUES (
          '{safe_lead_id}'::uuid,
          'backend_profile_updated',
          'internal',
          'OUTBOUND',
          '{sql_string(json.dumps({
              "backend_interest_score": backend_interest_score,
              "backend_value_band": backend_value_band,
              "backend_products_interest": sorted(set(products)),
              "finance_readiness": finance_readiness,
              "payment_preference": payment_preference,
          }))}',
          'backend_profile_saved',
          'ui_backend_profile'
        );
        """
    )
    return {"status": "updated", "lead": updated}


def update_routeone_status(lead_id: str, body: dict):
    lead = get_lead_row(lead_id)
    if not lead:
        raise ValueError("Lead not found")

    allowed_stage_values = {
        "NOT_STARTED",
        "APPLICATION_STARTED",
        "BUREAU_PULLED",
        "OFAC_CLEARED",
        "ID_VERIFIED",
        "SUBMITTED_TO_LENDERS",
        "APPROVED",
        "CONDITIONAL",
        "STIPS_REQUESTED",
        "CONTRACTING_READY",
        "FUNDED_PENDING",
        "FUNDED_COMPLETE",
        "DECLINED",
    }
    routeone_stage = (body.get("routeone_stage") or "NOT_STARTED").strip().upper()
    if routeone_stage not in allowed_stage_values:
        routeone_stage = "NOT_STARTED"
    routeone_missing_stips = normalize_text_list(body.get("routeone_missing_stips"))
    routeone_next_action = (body.get("routeone_next_action") or "").strip()
    routeone_notes = (body.get("routeone_notes") or "").strip()

    safe_lead_id = sql_string(lead_id)
    safe_stage = sql_string(routeone_stage)
    safe_missing_stips = sql_string(json.dumps(routeone_missing_stips))
    safe_next_action = sql_string(routeone_next_action)
    safe_notes = sql_string(routeone_notes)

    sql = f"""
    WITH updated AS (
      UPDATE leads
      SET routeone_stage = '{safe_stage}',
          routeone_missing_stips = '{safe_missing_stips}'::jsonb,
          routeone_next_action = NULLIF('{safe_next_action}', ''),
          routeone_notes = NULLIF('{safe_notes}', ''),
          next_action = NULLIF('{safe_next_action}', ''),
          routeone_last_updated_at = NOW(),
          updated_at = NOW()
      WHERE id = '{safe_lead_id}'::uuid
      RETURNING
        id,
        full_name,
        routeone_stage,
        routeone_missing_stips,
        routeone_next_action,
        routeone_notes,
        routeone_last_updated_at,
        updated_at
    )
    SELECT row_to_json(updated)::text FROM updated;
    """
    updated = fetch_json(sql)
    run_sql(
        f"""
        INSERT INTO lead_activities (lead_id, activity_type, channel, direction, content, outcome, workflow_run_id)
        VALUES (
          '{safe_lead_id}'::uuid,
          'routeone_status_updated',
          'internal',
          'OUTBOUND',
          '{sql_string(json.dumps({
              "routeone_stage": routeone_stage,
              "routeone_missing_stips": routeone_missing_stips,
              "routeone_next_action": routeone_next_action,
          }))}',
          'routeone_status_saved',
          'ui_routeone_status'
        );
        """
    )
    return {"status": "updated", "lead": updated}


def update_deal_jacket(lead_id: str, body: dict):
    lead = get_lead_row(lead_id)
    if not lead:
        raise ValueError("Lead not found")

    allowed_status_values = {
        "NEEDS_PREP",
        "READY_TO_PRINT",
        "PRINTING",
        "READY_TO_UPLOAD",
        "WAITING_ON_STIPS",
        "DELIVERY_READY",
        "DELIVERED",
    }
    jacket_status = (body.get("jacket_status") or "NEEDS_PREP").strip().upper()
    if jacket_status not in allowed_status_values:
        jacket_status = "NEEDS_PREP"
    jacket_missing_items = normalize_text_list(body.get("jacket_missing_items"))
    jacket_print_queue = normalize_text_list(body.get("jacket_print_queue"))
    jacket_upload_queue = normalize_text_list(body.get("jacket_upload_queue"))
    delivery_status = (body.get("delivery_status") or "NEEDS_PREP").strip().upper()
    if delivery_status not in allowed_status_values:
        delivery_status = "NEEDS_PREP"
    jacket_notes = (body.get("jacket_notes") or "").strip()

    safe_lead_id = sql_string(lead_id)
    safe_jacket_status = sql_string(jacket_status)
    safe_missing_items = sql_string(json.dumps(jacket_missing_items))
    safe_print_queue = sql_string(json.dumps(jacket_print_queue))
    safe_upload_queue = sql_string(json.dumps(jacket_upload_queue))
    safe_delivery_status = sql_string(delivery_status)
    safe_notes = sql_string(jacket_notes)

    sql = f"""
    WITH updated AS (
      UPDATE leads
      SET jacket_status = '{safe_jacket_status}',
          jacket_missing_items = '{safe_missing_items}'::jsonb,
          jacket_print_queue = '{safe_print_queue}'::jsonb,
          jacket_upload_queue = '{safe_upload_queue}'::jsonb,
          jacket_notes = NULLIF('{safe_notes}', ''),
          delivery_status = '{safe_delivery_status}',
          jacket_last_updated_at = NOW(),
          updated_at = NOW()
      WHERE id = '{safe_lead_id}'::uuid
      RETURNING
        id,
        full_name,
        jacket_status,
        jacket_missing_items,
        jacket_print_queue,
        jacket_upload_queue,
        jacket_notes,
        delivery_status,
        jacket_last_updated_at,
        updated_at
    )
    SELECT row_to_json(updated)::text FROM updated;
    """
    updated = fetch_json(sql)
    run_sql(
        f"""
        INSERT INTO lead_activities (lead_id, activity_type, channel, direction, content, outcome, workflow_run_id)
        VALUES (
          '{safe_lead_id}'::uuid,
          'deal_jacket_updated',
          'internal',
          'OUTBOUND',
          '{sql_string(json.dumps({
              "jacket_status": jacket_status,
              "jacket_missing_items": jacket_missing_items,
              "jacket_print_queue": jacket_print_queue,
              "jacket_upload_queue": jacket_upload_queue,
              "delivery_status": delivery_status,
          }))}',
          'deal_jacket_saved',
          'ui_deal_jacket'
        );
        """
    )
    return {"status": "updated", "lead": updated}


def update_deal_economics(lead_id: str, body: dict):
    lead = get_lead_row(lead_id)
    if not lead:
        raise ValueError("Lead not found")

    def parse_money(value):
        raw = str(value or "").replace(",", "").replace("$", "").strip()
        if not raw:
            return 0.0
        return round(float(raw), 2)

    sold_at = (body.get("sold_at") or "").strip()
    front_gross = parse_money(body.get("front_gross"))
    backend_gross = parse_money(body.get("backend_gross"))
    net_profit = parse_money(body.get("net_profit"))
    still_name = (body.get("still_name") or "").strip()
    still_bonus_amount = parse_money(body.get("still_bonus_amount"))

    safe_lead_id = sql_string(lead_id)
    safe_sold_at = sql_string(sold_at)
    safe_still_name = sql_string(still_name)
    sold_at_sql = "NULL" if not sold_at else f"'{safe_sold_at}'::timestamptz"

    sql = f"""
    WITH updated AS (
      UPDATE leads
      SET sold_at = {sold_at_sql},
          front_gross = {front_gross},
          backend_gross = {backend_gross},
          net_profit = {net_profit},
          still_name = NULLIF('{safe_still_name}', ''),
          still_bonus_amount = {still_bonus_amount},
          updated_at = NOW()
      WHERE id = '{safe_lead_id}'::uuid
      RETURNING
        id,
        full_name,
        sold_at,
        front_gross,
        backend_gross,
        net_profit,
        still_name,
        still_bonus_amount,
        updated_at
    )
    SELECT row_to_json(updated)::text FROM updated;
    """
    updated = fetch_json(sql)
    run_sql(
        f"""
        INSERT INTO lead_activities (lead_id, activity_type, channel, direction, content, outcome, workflow_run_id)
        VALUES (
          '{safe_lead_id}'::uuid,
          'deal_economics_updated',
          'internal',
          'OUTBOUND',
          '{sql_string(json.dumps({
              "sold_at": sold_at,
              "front_gross": front_gross,
              "backend_gross": backend_gross,
              "net_profit": net_profit,
              "still_name": still_name,
              "still_bonus_amount": still_bonus_amount,
          }))}',
          'deal_economics_saved',
          'ui_deal_economics'
        );
        """
    )
    return {"status": "updated", "lead": updated}


def create_sms_draft(lead_id: str, body: dict):
    lead = get_lead_row(lead_id)
    if not lead:
        raise ValueError("Lead not found")
    if not (lead.get("phone") or "").strip():
        raise ValueError("Lead does not have a phone number")

    raw_message = (body.get("message") or "").strip()
    if not raw_message:
        scripts = build_sales_scripts(lead)
        preferred_language = (lead.get("preferred_language") or "ENGLISH").strip().upper()
        script_key = "spanish" if preferred_language == "SPANISH" else "english"
        raw_message = scripts["follow_up"][script_key]
    raw_message = normalize_customer_facing_copy(raw_message, lead)

    draft_purpose = (body.get("draft_purpose") or "manual_sms_follow_up").strip()
    source_workflow = (body.get("source_workflow") or "ui_engine_sms_draft").strip()
    safe_lead_id = sql_string(lead_id)
    safe_body = sql_string(raw_message)
    safe_purpose = sql_string(draft_purpose)
    safe_source_workflow = sql_string(source_workflow)

    dedupe_sql = f"""
    SELECT row_to_json(t)::text
    FROM (
      SELECT id, approval_status, created_at
      FROM approval_queue
      WHERE lead_id = '{safe_lead_id}'::uuid
        AND message_type = 'sms'
        AND draft_purpose = '{safe_purpose}'
        AND approval_status = 'PENDING'
        AND COALESCE(edited_message_body, original_message_body) = '{safe_body}'
      ORDER BY created_at DESC
      LIMIT 1
    ) t;
    """
    existing = fetch_json(dedupe_sql)
    if existing:
        return {"status": "existing", "queue_item": existing}

    insert_sql = f"""
    WITH inserted AS (
      INSERT INTO approval_queue (
        lead_id,
        source_workflow,
        source_execution_id,
        message_type,
        draft_purpose,
        original_message_body,
        approval_status,
        safety_check_status,
        created_at,
        updated_at
      )
      VALUES (
        '{safe_lead_id}'::uuid,
        '{safe_source_workflow}',
        NULL,
        'sms',
        '{safe_purpose}',
        '{safe_body}',
        'PENDING',
        'NOT_RUN',
        NOW(),
        NOW()
      )
      RETURNING id, approval_status, created_at
    )
    SELECT row_to_json(inserted)::text FROM inserted;
    """
    queue_item = fetch_json(insert_sql)
    run_sql(
        f"""
        INSERT INTO lead_activities (lead_id, activity_type, channel, direction, content, outcome, workflow_run_id)
        VALUES (
          '{safe_lead_id}'::uuid,
          'sms_draft_created',
          'sms',
          'OUTBOUND',
          '{safe_body}',
          'pending_approval',
          '{safe_source_workflow}'
        );
        """
    )
    return {"status": "created", "queue_item": queue_item}


def get_queue_item(queue_id: str):
    safe_id = sql_string(queue_id)
    sql = f"""
    SELECT row_to_json(t)::text
    FROM (
      SELECT
        aq.id,
        aq.lead_id,
        aq.source_workflow,
        aq.message_type,
        aq.draft_purpose,
        aq.approval_status,
        aq.safety_check_status,
        aq.safety_block_reason,
        aq.sent_at,
        aq.approved_at,
        aq.review_notes,
        COALESCE(aq.edited_message_body, aq.original_message_body) AS message_body
      FROM approval_queue aq
      WHERE aq.id = '{safe_id}'::uuid
      LIMIT 1
    ) t;
    """
    return fetch_json(sql)


def get_schedule():
    sql = """
    SELECT COALESCE(json_agg(row_to_json(t)), '[]'::json)::text
    FROM (
      SELECT
        id,
        block_date,
        start_time,
        end_time,
        block_type,
        title,
        instructions,
        status
      FROM daily_schedule_blocks
      ORDER BY start_time ASC
      LIMIT 50
    ) t;
    """
    return fetch_json(sql)


def get_calendar_preview():
    sql = """
    SELECT json_build_object(
      'generated_at', NOW(),
      'events', COALESCE(
        (
          SELECT json_agg(row_to_json(t))
          FROM (
            SELECT
              'schedule_block' AS source_type,
              id::text AS source_id,
              NULL::uuid AS lead_id,
              title,
              COALESCE(instructions, block_type, '') AS description,
              start_time,
              end_time,
              'Toyota OS Daily Command' AS calendar_name
            FROM daily_schedule_blocks
            WHERE start_time IS NOT NULL
            UNION ALL
            SELECT
              'lead_appointment' AS source_type,
              l.id::text AS source_id,
              l.id AS lead_id,
              'Appointment: ' || COALESCE(l.full_name, 'Unknown lead') ||
                CASE WHEN COALESCE(l.vehicle_interest, '') <> '' THEN ' - ' || l.vehicle_interest ELSE '' END AS title,
              COALESCE(l.ai_summary, l.notes_raw, l.source, '') AS description,
              l.appointment_at AS start_time,
              l.appointment_at + INTERVAL '60 minutes' AS end_time,
              'Toyota Sales Appointments' AS calendar_name
            FROM leads l
            WHERE l.appointment_at IS NOT NULL
              AND COALESCE(l.appointment_status, '') <> 'CANCELLED'
            UNION ALL
            SELECT
              'lead_task' AS source_type,
              ltq.id::text AS source_id,
              ltq.lead_id,
              'Follow-up: ' || COALESCE(l.full_name, 'Unknown lead') || ' - ' || COALESCE(ltq.title, ltq.task_type, 'Open task') AS title,
              COALESCE(ltq.description, l.vehicle_interest, l.source, '') AS description,
              ltq.due_at AS start_time,
              ltq.due_at + INTERVAL '30 minutes' AS end_time,
              'Toyota Follow-Up Tasks' AS calendar_name
            FROM (
              SELECT DISTINCT ON (lead_id, COALESCE(title, ''), COALESCE(task_type, ''))
                id, lead_id, title, task_type, description, due_at, status, created_at
              FROM lead_tasks
              WHERE due_at IS NOT NULL
                AND status = 'OPEN'
              ORDER BY lead_id, COALESCE(title, ''), COALESCE(task_type, ''), created_at DESC
            ) ltq
            LEFT JOIN leads l ON l.id = ltq.lead_id
          ) t
        ),
        '[]'::json
      )
    )::text;
    """
    preview = fetch_json(sql) or {"generated_at": None, "events": []}
    preview["event_count"] = len(preview.get("events", []))
    preview["google_sync_enabled"] = bool(GOOGLE_CALENDAR_SYNC_URL)
    preview["export_path"] = str(CALENDAR_EXPORT_PATH)
    return preview


def get_today_call_sheet(limit: int = 25):
    safe_limit = max(1, min(int(limit), 50))
    sql = f"""
    SELECT COALESCE(json_agg(row_to_json(t)), '[]'::json)::text
    FROM (
      SELECT
        lt.id AS task_id,
        lt.lead_id,
        lt.task_type,
        lt.title,
        lt.description,
        lt.due_at,
        lt.priority,
        l.full_name,
        l.phone,
        l.email,
        l.preferred_language,
        l.vehicle_interest,
        l.source,
        l.status,
        l.next_action,
        l.next_action_at
      FROM lead_tasks lt
      JOIN leads l ON l.id = lt.lead_id
      WHERE lt.status = 'OPEN'
        AND (
          lt.due_at::date = CURRENT_DATE
          OR (lt.due_at IS NULL AND l.next_action_at::date = CURRENT_DATE)
        )
        AND UPPER(COALESCE(l.status, '')) NOT IN ('CLOSED_WON', 'CLOSED_LOST', 'DO_NOT_CONTACT')
      ORDER BY
        COALESCE(lt.priority, 99) ASC,
        COALESCE(lt.due_at, l.next_action_at, NOW()) ASC
      LIMIT {safe_limit}
    ) t;
    """
    return fetch_json(sql) or []


def get_today_agenda_items(limit: int = 40):
    safe_limit = max(1, min(int(limit), 100))
    sql = f"""
    SELECT COALESCE(json_agg(row_to_json(t) ORDER BY t.start_time ASC NULLS LAST, t.title ASC), '[]'::json)::text
    FROM (
      SELECT
        'schedule_block' AS item_type,
        id::text AS item_id,
        title,
        COALESCE(instructions, block_type, '') AS detail,
        start_time,
        end_time,
        NULL::text AS full_name,
        NULL::text AS phone,
        NULL::text AS vehicle_interest
      FROM daily_schedule_blocks
      WHERE block_date = CURRENT_DATE

      UNION ALL

      SELECT
        'appointment' AS item_type,
        l.id::text AS item_id,
        'Appointment: ' || COALESCE(l.full_name, 'Unknown lead') AS title,
        COALESCE(l.vehicle_interest, l.ai_summary, l.source, '') AS detail,
        l.appointment_at AS start_time,
        l.appointment_at + INTERVAL '60 minutes' AS end_time,
        l.full_name,
        l.phone,
        l.vehicle_interest
      FROM leads l
      WHERE l.appointment_at::date = CURRENT_DATE
        AND COALESCE(l.appointment_status, '') <> 'CANCELLED'

      UNION ALL

      SELECT
        'task' AS item_type,
        lt.id::text AS item_id,
        COALESCE(lt.title, lt.task_type, 'Open task') AS title,
        COALESCE(lt.description, l.vehicle_interest, l.source, '') AS detail,
        COALESCE(lt.due_at, l.next_action_at, NOW()) AS start_time,
        COALESCE(lt.due_at, l.next_action_at, NOW()) + INTERVAL '30 minutes' AS end_time,
        l.full_name,
        l.phone,
        l.vehicle_interest
      FROM lead_tasks lt
      LEFT JOIN leads l ON l.id = lt.lead_id
      WHERE lt.status = 'OPEN'
        AND COALESCE(lt.due_at::date, l.next_action_at::date) = CURRENT_DATE
      LIMIT {safe_limit}
    ) t;
    """
    return fetch_json(sql) or []


def get_hot_leads(limit: int = 5):
    safe_limit = max(1, min(int(limit), 20))
    sql = f"""
    SELECT COALESCE(json_agg(row_to_json(t)), '[]'::json)::text
    FROM (
      SELECT
        id::text AS lead_id,
        full_name,
        phone,
        email,
        preferred_language,
        vehicle_interest,
        source,
        lead_score,
        urgency_score,
        next_action,
        next_action_at
      FROM leads
      WHERE UPPER(COALESCE(status, '')) NOT IN ('CLOSED_WON', 'CLOSED_LOST', 'DO_NOT_CONTACT')
        AND (
          COALESCE(NULLIF(TRIM(full_name), ''), NULLIF(TRIM(phone), ''), NULLIF(TRIM(email), '')) IS NOT NULL
        )
        AND (
          COALESCE(urgency_score, 0) >= 80
          OR COALESCE(lead_score, 0) >= 80
          OR (next_action_at IS NOT NULL AND next_action_at <= NOW() + INTERVAL '24 hours')
        )
      ORDER BY
        COALESCE(urgency_score, 0) DESC,
        COALESCE(lead_score, 0) DESC,
        COALESCE(next_action_at, NOW() + INTERVAL '7 days') ASC
      LIMIT {safe_limit}
    ) t;
    """
    return fetch_json(sql) or []


def get_pending_queue_overview(limit: int = 5):
    safe_limit = max(1, min(int(limit), 20))
    sql = f"""
    SELECT COALESCE(json_agg(row_to_json(t)), '[]'::json)::text
    FROM (
      SELECT
        q.id::text AS queue_id,
        q.approval_status,
        q.message_type,
        q.draft_purpose,
        q.created_at,
        q.safety_check_status,
        q.safety_block_reason,
        l.id::text AS lead_id,
        l.full_name,
        l.vehicle_interest
      FROM approval_queue q
      LEFT JOIN leads l ON l.id = q.lead_id
      WHERE q.approval_status = 'PENDING'
         OR (q.approval_status = 'APPROVED' AND q.sent_at IS NULL)
      ORDER BY q.created_at ASC
      LIMIT {safe_limit}
    ) t;
    """
    return fetch_json(sql) or []


def get_blocked_queue_overview(limit: int = 5):
    safe_limit = max(1, min(int(limit), 20))
    sql = f"""
    SELECT COALESCE(json_agg(row_to_json(t)), '[]'::json)::text
    FROM (
      SELECT
        q.id::text AS queue_id,
        q.approval_status,
        q.message_type,
        q.draft_purpose,
        q.created_at,
        q.safety_check_status,
        q.safety_block_reason,
        l.id::text AS lead_id,
        l.full_name,
        l.vehicle_interest
      FROM approval_queue q
      LEFT JOIN leads l ON l.id = q.lead_id
      WHERE q.safety_check_status = 'BLOCKED'
      ORDER BY q.created_at DESC
      LIMIT {safe_limit}
    ) t;
    """
    return fetch_json(sql) or []


def get_today_appointments(limit: int = 10):
    safe_limit = max(1, min(int(limit), 25))
    sql = f"""
    SELECT COALESCE(json_agg(row_to_json(t) ORDER BY t.appointment_at ASC), '[]'::json)::text
    FROM (
      SELECT
        id::text AS lead_id,
        full_name,
        phone,
        vehicle_interest,
        appointment_at,
        appointment_status
      FROM leads
      WHERE appointment_at::date = CURRENT_DATE
        AND COALESCE(appointment_status, '') <> 'CANCELLED'
      ORDER BY appointment_at ASC
      LIMIT {safe_limit}
    ) t;
    """
    return fetch_json(sql) or []


def get_best_buyers_today(limit: int = 5):
    safe_limit = max(1, min(int(limit), 20))
    sql = f"""
    SELECT COALESCE(json_agg(row_to_json(t)), '[]'::json)::text
    FROM (
      SELECT
        id::text AS lead_id,
        full_name,
        phone,
        email,
        vehicle_interest,
        appointment_at,
        lead_score,
        urgency_score,
        next_action,
        next_action_at,
        CASE
          WHEN appointment_at::date = CURRENT_DATE THEN 'appointment_today'
          WHEN COALESCE(urgency_score, 0) >= 80 THEN 'high_urgency'
          WHEN COALESCE(lead_score, 0) >= 80 THEN 'high_score'
          WHEN next_action_at IS NOT NULL AND next_action_at <= NOW() + INTERVAL '24 hours' THEN 'action_due'
          ELSE 'pipeline_focus'
        END AS priority_reason
      FROM leads
      WHERE UPPER(COALESCE(status, '')) NOT IN ('CLOSED_WON', 'CLOSED_LOST', 'DO_NOT_CONTACT')
        AND COALESCE(NULLIF(TRIM(full_name), ''), NULLIF(TRIM(phone), ''), NULLIF(TRIM(email), '')) IS NOT NULL
        AND (
          appointment_at::date = CURRENT_DATE
          OR COALESCE(urgency_score, 0) >= 80
          OR COALESCE(lead_score, 0) >= 80
          OR (next_action_at IS NOT NULL AND next_action_at <= NOW() + INTERVAL '24 hours')
        )
      ORDER BY
        CASE WHEN appointment_at::date = CURRENT_DATE THEN 0 ELSE 1 END ASC,
        COALESCE(urgency_score, 0) DESC,
        COALESCE(lead_score, 0) DESC,
        COALESCE(next_action_at, NOW() + INTERVAL '7 days') ASC
      LIMIT {safe_limit}
    ) t;
    """
    return fetch_json(sql) or []


def get_untouched_leads_this_week(limit: int = 12):
    safe_limit = max(1, min(int(limit), 25))
    sql = f"""
    SELECT COALESCE(json_agg(row_to_json(t)), '[]'::json)::text
    FROM (
      SELECT
        id::text AS lead_id,
        full_name,
        phone,
        email,
        preferred_language,
        vehicle_interest,
        source,
        status,
        next_action,
        last_contact_at,
        created_at,
        EXTRACT(EPOCH FROM (NOW() - COALESCE(last_contact_at, created_at))) / 3600.0 AS hours_since_touch
      FROM leads
      WHERE UPPER(COALESCE(status, '')) NOT IN ('CLOSED_WON', 'CLOSED_LOST', 'DO_NOT_CONTACT')
        AND COALESCE(NULLIF(TRIM(full_name), ''), NULLIF(TRIM(phone), ''), NULLIF(TRIM(email), '')) IS NOT NULL
        AND COALESCE(last_contact_at, created_at) < date_trunc('week', NOW())
      ORDER BY COALESCE(last_contact_at, created_at) ASC
      LIMIT {safe_limit}
    ) t;
    """
    return fetch_json(sql) or []


def get_changes_since_morning(limit: int = 12):
    safe_limit = max(1, min(int(limit), 30))
    sql = f"""
    SELECT COALESCE(json_agg(row_to_json(t) ORDER BY t.created_at DESC), '[]'::json)::text
    FROM (
      SELECT
        la.id::text AS activity_id,
        la.created_at,
        la.activity_type,
        la.direction,
        la.outcome,
        la.content,
        la.workflow_run_id,
        l.id::text AS lead_id,
        l.full_name,
        l.vehicle_interest
      FROM lead_activities la
      LEFT JOIN leads l ON l.id = la.lead_id
      WHERE la.created_at >= date_trunc('day', NOW())
      ORDER BY la.created_at DESC
      LIMIT {safe_limit}
    ) t;
    """
    return fetch_json(sql) or []


def get_changes_since(timestamp_iso: str, limit: int = 12):
    safe_limit = max(1, min(int(limit), 30))
    safe_ts = sql_string(timestamp_iso)
    sql = f"""
    SELECT COALESCE(json_agg(row_to_json(t) ORDER BY t.created_at DESC), '[]'::json)::text
    FROM (
      SELECT
        la.id::text AS activity_id,
        la.created_at,
        la.activity_type,
        la.direction,
        la.outcome,
        la.content,
        la.workflow_run_id,
        l.id::text AS lead_id,
        l.full_name,
        l.vehicle_interest
      FROM lead_activities la
      LEFT JOIN leads l ON l.id = la.lead_id
      WHERE la.created_at >= '{safe_ts}'::timestamptz
      ORDER BY la.created_at DESC
      LIMIT {safe_limit}
    ) t;
    """
    return fetch_json(sql) or []


def get_cold_leads(limit: int = 8):
    safe_limit = max(1, min(int(limit), 20))
    sql = f"""
    SELECT COALESCE(json_agg(row_to_json(t)), '[]'::json)::text
    FROM (
      SELECT
        id::text AS lead_id,
        full_name,
        phone,
        email,
        vehicle_interest,
        source,
        status,
        lead_score,
        urgency_score,
        next_action,
        next_action_at,
        last_contact_at,
        created_at,
        EXTRACT(EPOCH FROM (NOW() - COALESCE(last_contact_at, created_at))) / 3600.0 AS hours_since_touch
      FROM leads
      WHERE UPPER(COALESCE(status, '')) NOT IN ('CLOSED_WON', 'CLOSED_LOST', 'DO_NOT_CONTACT')
        AND COALESCE(NULLIF(TRIM(full_name), ''), NULLIF(TRIM(phone), ''), NULLIF(TRIM(email), '')) IS NOT NULL
        AND COALESCE(last_contact_at, created_at) < NOW() - INTERVAL '48 hours'
      ORDER BY COALESCE(last_contact_at, created_at) ASC
      LIMIT {safe_limit}
    ) t;
    """
    return fetch_json(sql) or []


def get_recent_no_shows(limit: int = 8):
    safe_limit = max(1, min(int(limit), 20))
    sql = f"""
    SELECT COALESCE(json_agg(row_to_json(t) ORDER BY t.appointment_at DESC), '[]'::json)::text
    FROM (
      SELECT
        id::text AS lead_id,
        full_name,
        phone,
        email,
        vehicle_interest,
        appointment_at,
        appointment_status,
        next_action
      FROM leads
      WHERE appointment_at >= NOW() - INTERVAL '7 days'
        AND UPPER(COALESCE(appointment_status, '')) IN ('NO_SHOW', 'NO SHOW', 'MISSED')
      ORDER BY appointment_at DESC
      LIMIT {safe_limit}
    ) t;
    """
    return fetch_json(sql) or []


def parse_power_block_request(normalized: str):
    target_minutes = 120
    focus = "general"
    internet_only = "internet" in normalized or "website" in normalized or "web lead" in normalized
    hour_match = re.search(r"(\d+)\s*[- ]?\s*hour", normalized)
    minute_match = re.search(r"(\d+)\s*[- ]?\s*minute", normalized)
    if hour_match:
        target_minutes = max(30, min(int(hour_match.group(1)) * 60, 480))
    elif minute_match:
        target_minutes = max(30, min(int(minute_match.group(1)), 480))
    if "appointment-set" in normalized or "appointment set" in normalized:
        focus = "appointment_set"
    elif "approval" in normalized or "queue" in normalized:
        focus = "queue"
    elif "call" in normalized:
        focus = "calls"
    return {"target_minutes": target_minutes, "focus": focus, "internet_only": internet_only}


def build_power_block(target_minutes: int = 120, focus: str = "general", internet_only: bool = False):
    target_minutes = max(30, min(int(target_minutes), 480))
    block = []
    used_keys = set()
    total_minutes = 0
    chunks = []

    def is_internet_source(value: str):
        text = (value or "").strip().lower()
        return any(token in text for token in ["internet", "website", "web", "drivecentric"])

    def can_add(minutes: int):
        return total_minutes < target_minutes and len(block) < 32

    def get_chunk(name: str):
        for chunk in chunks:
            if chunk["name"] == name:
                return chunk
        chunk = {"name": name, "minutes": 0, "items": []}
        chunks.append(chunk)
        return chunk

    def add_block(entry: dict):
        nonlocal total_minutes
        key = entry.get("dedupe_key")
        if key and key in used_keys:
            return
        duration = int(entry.get("duration_minutes") or 0)
        if duration <= 0 or not can_add(duration):
            return
        if key:
            used_keys.add(key)
        entry = {k: v for k, v in entry.items() if k != "dedupe_key"}
        block.append(entry)
        total_minutes += duration
        chunk = get_chunk(entry.get("chunk_name") or "Work Block")
        chunk["items"].append(entry)
        chunk["minutes"] += duration

    call_items = get_today_call_sheet(limit=12)
    pending_items = get_pending_queue_overview(limit=12)
    blocked_items = get_blocked_queue_overview(limit=8)
    buyer_items = get_best_buyers_today(limit=10)
    cold_items = get_cold_leads(limit=10)
    untouched_items = get_untouched_leads_this_week(limit=10)
    no_show_items = get_recent_no_shows(limit=8)

    if internet_only:
        call_items = [item for item in call_items if is_internet_source(item.get("source"))]
        buyer_items = [item for item in buyer_items if is_internet_source(item.get("source"))]
        cold_items = [item for item in cold_items if is_internet_source(item.get("source"))]
        untouched_items = [item for item in untouched_items if is_internet_source(item.get("source"))]
        no_show_items = [item for item in no_show_items if is_internet_source(item.get("source"))]

    if focus == "appointment_set":
        ordered_groups = ["buyers", "cold", "untouched", "calls", "queue", "blocked"]
    elif focus == "queue":
        ordered_groups = ["queue", "blocked", "buyers", "calls", "cold", "untouched"]
    elif focus == "calls":
        ordered_groups = ["calls", "buyers", "cold", "untouched", "queue", "blocked"]
    else:
        ordered_groups = ["calls", "queue", "blocked", "buyers", "cold", "untouched"]

    for group in ordered_groups:
        if group == "calls":
            for item in call_items:
                add_block(
                    {
                        "block_type": "call",
                        "lead_id": item.get("lead_id"),
                        "full_name": item.get("full_name"),
                        "title": item.get("task_title") or "Call lead",
                        "detail": item.get("vehicle_interest") or item.get("description") or "",
                        "duration_minutes": 15,
                        "chunk_name": "Morning Calls",
                        "dedupe_key": f"lead:{item.get('lead_id') or item.get('task_id')}",
                    }
                )
        elif group == "queue":
            for item in pending_items:
                add_block(
                    {
                        "block_type": "queue_review",
                        "lead_id": item.get("lead_id"),
                        "full_name": item.get("full_name"),
                        "title": "Review approval draft",
                        "detail": item.get("draft_purpose") or item.get("message_type") or "",
                        "duration_minutes": 10,
                        "chunk_name": "Approval Cleanup",
                        "dedupe_key": f"lead:{item.get('lead_id') or item.get('queue_id')}",
                    }
                )
        elif group == "blocked":
            for item in blocked_items:
                add_block(
                    {
                        "block_type": "blocked_recovery",
                        "lead_id": item.get("lead_id"),
                        "full_name": item.get("full_name"),
                        "title": "Resolve blocked outreach",
                        "detail": item.get("safety_block_reason") or item.get("draft_purpose") or "",
                        "duration_minutes": 10,
                        "chunk_name": "Approval Cleanup",
                        "dedupe_key": f"lead:{item.get('lead_id') or item.get('queue_id')}",
                    }
                )
        elif group == "buyers":
            for item in buyer_items:
                add_block(
                    {
                        "block_type": "priority_followup",
                        "lead_id": item.get("lead_id"),
                        "full_name": item.get("full_name"),
                        "title": "Priority follow-up",
                        "detail": item.get("vehicle_interest") or item.get("next_action") or "",
                        "duration_minutes": 15,
                        "chunk_name": "Appointment Push",
                        "dedupe_key": f"lead:{item.get('lead_id')}",
                    }
                )
        elif group == "cold":
            for item in cold_items:
                add_block(
                    {
                        "block_type": "cold_lead_revival",
                        "lead_id": item.get("lead_id"),
                        "full_name": item.get("full_name"),
                        "title": "Cold lead recovery",
                        "detail": item.get("vehicle_interest") or item.get("next_action") or "",
                        "duration_minutes": 15,
                        "chunk_name": "Pipeline Reset",
                        "dedupe_key": f"lead:{item.get('lead_id')}",
                    }
                )
        elif group == "untouched":
            for item in untouched_items:
                add_block(
                    {
                        "block_type": "untouched_pipeline",
                        "lead_id": item.get("lead_id"),
                        "full_name": item.get("full_name"),
                        "title": "Untouched pipeline follow-up",
                        "detail": item.get("vehicle_interest") or item.get("next_action") or "",
                        "duration_minutes": 15,
                        "chunk_name": "Pipeline Reset",
                        "dedupe_key": f"lead:{item.get('lead_id')}",
                    }
                )

    for item in no_show_items:
        add_block(
            {
                "block_type": "no_show_recovery",
                "lead_id": item.get("lead_id"),
                "full_name": item.get("full_name"),
                "title": "No-show recovery",
                "detail": item.get("vehicle_interest") or item.get("next_action") or "",
                "duration_minutes": 15,
                "chunk_name": "Appointment Push",
                "dedupe_key": f"lead:{item.get('lead_id')}",
            }
        )

    operational_fillers = [
        {
            "block_type": "admin",
            "title": "CRM cleanup and note updates",
            "detail": "Update DriveCentric notes, outcomes, and next actions across your active pipeline.",
            "duration_minutes": 30,
            "chunk_name": "Pipeline Reset",
        },
        {
            "block_type": "admin",
            "title": "Approval queue cleanup",
            "detail": "Clear pending drafts, blocked items, and message edits before the next outreach wave.",
            "duration_minutes": 20,
            "chunk_name": "Approval Cleanup",
        },
        {
            "block_type": "admin",
            "title": "Appointment-setting sprint",
            "detail": "Work your best buyers, cold leads, and untouched records to set appointments.",
            "duration_minutes": 30,
            "chunk_name": "Appointment Push",
        },
        {
            "block_type": "admin",
            "title": "Pipeline review and next-step planning",
            "detail": "Re-rank hot leads, mark stale records, and prep the next outbound sequence.",
            "duration_minutes": 30,
            "chunk_name": "Pipeline Reset",
        },
        {
            "block_type": "admin",
            "title": "Morning call ladder",
            "detail": "Work through prioritized phone follow-up and leave clean notes after each touch.",
            "duration_minutes": 30,
            "chunk_name": "Morning Calls",
        },
    ]

    filler_index = 0
    while total_minutes < target_minutes and filler_index < 12:
        filler = operational_fillers[filler_index % len(operational_fillers)].copy()
        filler["dedupe_key"] = f"filler:{filler_index}"
        add_block(filler)
        filler_index += 1

    return {
        "target_minutes": target_minutes,
        "scheduled_minutes": total_minutes,
        "blocks": block,
        "chunks": chunks,
        "focus": focus,
        "internet_only": internet_only,
    }


def build_follow_up_drafts(limit: int = 3):
    drafts = []
    candidates = get_today_call_sheet(limit=limit)
    if not candidates:
        candidates = get_hot_leads(limit=limit)
    if not candidates:
        candidates = get_cold_leads(limit=limit)

    for row in candidates[:limit]:
        preferred_language = (row.get("preferred_language") or "ENGLISH").strip().upper()
        lead_stub = {
            "full_name": row.get("full_name"),
            "first_name": (row.get("full_name") or "").split(" ")[0] if row.get("full_name") else "",
            "vehicle_interest": row.get("vehicle_interest"),
        }
        scripts = build_sales_scripts(lead_stub)
        message = normalize_customer_facing_copy(
            scripts["follow_up"]["spanish" if preferred_language == "SPANISH" else "english"],
            lead_stub,
        )
        drafts.append(
            {
                "lead_id": row.get("lead_id"),
                "full_name": row.get("full_name") or "Unknown lead",
                "phone": row.get("phone") or "",
                "email": row.get("email") or "",
                "vehicle_interest": row.get("vehicle_interest") or "the vehicle you asked about",
                "draft_message": message,
                "draft_channel": "sms" if row.get("phone") else "email" if row.get("email") else "review",
            }
        )
    return drafts


def find_lead_by_name(name_query: str):
    safe_query = sql_string(name_query)
    sql = f"""
    SELECT row_to_json(t)::text
    FROM (
      SELECT
        id::text AS lead_id,
        full_name,
        phone,
        email,
        vehicle_interest,
        source,
        status
      FROM leads
      WHERE full_name ILIKE '%' || '{safe_query}' || '%'
      ORDER BY updated_at DESC NULLS LAST, created_at DESC
      LIMIT 1
    ) t;
    """
    return fetch_json(sql)


def execute_engine_action(action: dict):
    action_type = (action.get("type") or "").strip()
    if not action_type:
        raise ValueError("action.type is required")

    if action_type == "create_sms_draft":
        lead_id = (action.get("lead_id") or "").strip()
        if not lead_id:
            raise ValueError("lead_id is required")
        message = (action.get("message") or "").strip()
        draft_purpose = (action.get("draft_purpose") or "engine_follow_up_suggestion").strip()
        result = create_sms_draft(
            lead_id,
            {
                "message": message,
                "draft_purpose": draft_purpose,
            },
        )
        return {
            "status": "ok",
            "action": action_type,
            "result": result,
        }

    if action_type == "approve_queue_item":
        queue_id = (action.get("queue_id") or "").strip()
        if not queue_id:
            raise ValueError("queue_id is required")
        result = update_queue_item(queue_id, "approve", {})
        return {
            "status": "ok",
            "action": action_type,
            "result": result,
        }

    if action_type == "hold_queue_item":
        queue_id = (action.get("queue_id") or "").strip()
        if not queue_id:
            raise ValueError("queue_id is required")
        result = update_queue_item(queue_id, "hold", {})
        return {
            "status": "ok",
            "action": action_type,
            "result": result,
        }

    if action_type == "edit_queue_item":
        queue_id = (action.get("queue_id") or "").strip()
        message = (action.get("message") or "").strip()
        if not queue_id:
            raise ValueError("queue_id is required")
        if not message:
            raise ValueError("message is required")
        result = update_queue_item(queue_id, "edit", {"message": message})
        return {
            "status": "ok",
            "action": action_type,
            "result": result,
        }

    if action_type == "replay_queue_item":
        queue_id = (action.get("queue_id") or "").strip()
        if not queue_id:
            raise ValueError("queue_id is required")
        result = update_queue_item(queue_id, "replay", {})
        return {
            "status": "ok",
            "action": action_type,
            "result": result,
        }

    if action_type == "queue_top_texts":
        drafts = build_follow_up_drafts(limit=3)
        created = []
        for draft in drafts:
            created.append(
                create_sms_draft(
                    draft.get("lead_id", ""),
                    {
                        "message": draft.get("draft_message", ""),
                        "draft_purpose": "engine_top3_text_suggestion",
                    },
                )
            )
        return {
            "status": "ok",
            "action": action_type,
            "result": {
                "count": len(created),
                "items": created,
            },
        }

    if action_type == "sync_calendar":
        result = sync_google_calendar()
        return {
            "status": "ok",
            "action": action_type,
            "result": result,
        }

    raise ValueError("Unsupported engine action")


def answer_engine_query(prompt: str):
    text = (prompt or "").strip()
    if not text:
        raise ValueError("prompt is required")

    now_iso = datetime.now(timezone.utc).isoformat()
    previous_checkin = ENGINE_STATE.get("last_checkin_at")
    ENGINE_STATE["last_checkin_at"] = now_iso
    normalized = text.lower()
    agenda_items = get_today_agenda_items()
    call_sheet = get_today_call_sheet()
    preview = get_calendar_preview()
    hot_leads = get_hot_leads()
    pending_queue = get_pending_queue_overview()
    blocked_queue = get_blocked_queue_overview()
    appointments = get_today_appointments()
    morning_changes = get_changes_since_morning()
    cold_leads = get_cold_leads()
    best_buyers = get_best_buyers_today()
    untouched_week = get_untouched_leads_this_week()
    no_shows = get_recent_no_shows()
    block_request = parse_power_block_request(normalized)
    power_block_plan = build_power_block(
        target_minutes=block_request["target_minutes"],
        focus=block_request["focus"],
        internet_only=block_request["internet_only"],
    )
    power_block = power_block_plan.get("blocks", [])

    agenda_prompts = [
        "agenda",
        "day look like",
        "what does my day look like",
        "what is on my agenda",
        "schedule today",
        "today look like",
    ]
    call_prompts = [
        "who do i have to call",
        "who do i need to call",
        "who should i call",
        "calls today",
        "call today",
        "follow up today",
    ]
    queue_prompts = [
        "approval queue",
        "pending approvals",
        "pending drafts",
        "what needs approval",
        "what is waiting for approval",
    ]
    hot_lead_prompts = [
        "hot leads",
        "priority leads",
        "who should i focus on",
        "who should i call first",
        "top priorities",
    ]
    appointment_prompts = [
        "appointments",
        "this afternoon",
        "this morning",
        "who am i meeting",
        "what appointments do i have",
    ]
    change_prompts = [
        "what changed since this morning",
        "what changed today",
        "what changed",
        "catch me up",
        "give me a briefing",
    ]
    cold_prompts = [
        "gone cold",
        "cold leads",
        "who has gone cold",
        "who is stale",
        "stalled leads",
    ]
    draft_prompts = [
        "draft a follow up",
        "draft follow up",
        "draft a follow-up",
        "draft follow-up",
        "draft messages",
        "draft outreach",
    ]
    buyer_prompts = [
        "most likely to buy today",
        "who is most likely to buy today",
        "buyers today",
        "best buyers today",
    ]
    kpi_prompts = [
        "show my kpis",
        "show me my kpis",
        "what are my kpis",
        "how am i pacing",
        "how am i doing this week",
        "weekly performance",
        "pay tracker",
        "bonus tracker",
    ]
    next_tier_prompts = [
        "how far am i from my next tier",
        "next tier",
        "how close am i to my next tier",
    ]
    net_bonus_prompts = [
        "how close am i to the 27000 bonus",
        "how close am i to the $27,000 bonus",
        "how close am i to the 27,000 bonus",
        "how close am i to the net bonus",
        "27000 bonus",
        "net bonus",
    ]
    product_traction_prompts = [
        "what backend products are getting the most traction",
        "backend products traction",
        "which backend products are getting the most traction",
        "what products are getting the most traction",
    ]
    stills_prompts = [
        "which stills are paying me right now",
        "what stills are paying me right now",
        "stills paying me",
        "what stills do i have",
    ]
    backend_prompts = [
        "backend",
        "warranty",
        "add ons",
        "add-ons",
        "backend gross",
        "service contract",
        "gap",
    ]
    briefing_prompts = [
        "morning briefing",
        "marin toyota morning briefing",
        "san rafael morning briefing",
        "give me my morning briefing",
    ]
    last_checkin_prompts = [
        "since my last check-in",
        "since my last check in",
        "what changed since my last check-in",
        "what changed since my last check in",
    ]
    no_show_prompts = [
        "who no-showed me this week",
        "who no showed me this week",
        "who missed their appointment this week",
        "no-shows this week",
        "no shows this week",
    ]
    power_block_prompts = [
        "build me a 2-hour power block",
        "build me a 2 hour power block",
        "build a 2-hour power block",
        "power block",
        "build me an 8-hour workday",
        "build me an 8 hour workday",
        "8-hour workday",
        "8 hour workday",
        "appointment-set block",
        "appointment set block",
        "call block",
    ]
    lunch_break_prompts = [
        "taking an hour break for lunch",
        "taking a lunch break",
        "hour break for lunch",
        "where to pick up when i get back",
    ]

    def soften_message(message: str):
        softened = message.strip()
        softened = softened.replace("I wanted to follow up on", "I just wanted to gently follow up on")
        softened = softened.replace("see if you are still interested", "see if this is still on your radar")
        softened = softened.replace("What works best for you?", "If it helps, I am happy to work around your schedule.")
        return softened

    def fmt_time(value):
        if not value:
            return "No time set"
        try:
            return datetime.fromisoformat(str(value).replace("Z", "+00:00")).astimezone().strftime("%-I:%M %p")
        except Exception:
            return str(value)

    def current_daypart():
        hour = datetime.now().astimezone().hour
        if hour < 12:
            return "morning"
        if hour < 18:
            return "afternoon"
        return "evening"

    def greeting_prefix(intent: str):
        daypart = current_daypart()
        greeting_map = {
            "morning": "Good morning",
            "afternoon": "Good afternoon",
            "evening": "Good evening",
        }
        if intent in {"morning_briefing", "today_agenda", "today_calls", "return_from_break", "fallback"}:
            return f"{greeting_map[daypart]}. "
        return ""

    def courteous_answer(intent: str, answer: str):
        answer = (answer or "").strip()
        if not answer:
            return answer
        replacements = [
            ("I could not find", "I'm sorry, I couldn't find"),
            ("I could not", "I'm sorry, I couldn't"),
            ("I do not see", "I don't see"),
            ("I do not have", "I don't have"),
            ("Your agenda is clear right now.", "Your agenda is clear at the moment."),
            ("Syncing your Toyota OS calendar now.", "Certainly. I'm syncing your Toyota OS calendar now."),
            ("Opening ", "Certainly. Opening "),
            ("Approving draft ", "Certainly. Approving draft "),
            ("Replaying blocked item ", "Certainly. Replaying blocked item "),
            ("Holding draft ", "Certainly. Holding draft "),
            ("Softening draft ", "Certainly. Softening draft "),
            ("Turning draft ", "Certainly. Turning draft "),
            ("Preparing approval-queue texts for your top 3 leads now.", "Certainly. I'm preparing approval-queue texts for your top 3 leads now."),
            ("I prepared follow-up drafts for your top leads.", "Certainly. I've prepared follow-up drafts for your top leads."),
            ("Showing only blocked approval items.", "Certainly. I'm showing only blocked approval items."),
            ("The buyers most likely to move today are ", "The leads most likely to move today are "),
        ]
        for old, new in replacements:
            if answer.startswith(old):
                answer = answer.replace(old, new, 1)
                break
        prefix = greeting_prefix(intent)
        if prefix and not answer.lower().startswith(("good morning", "good afternoon", "good evening", "welcome back")):
            return f"{prefix}{answer}"
        return answer

    def courteous_brief(intent: str, brief: str, answer: str):
        source = (brief or answer or "").strip()
        if not source:
            return source
        if intent == "fallback":
            return "How may I help you today?"
        if intent == "morning_briefing":
            return f"{greeting_prefix(intent).strip('. ')} briefing is ready."
        if intent == "return_from_break" and not source.lower().startswith("welcome back"):
            return f"Welcome back. {source}"
        if intent in {"approve_draft", "replay_blocked", "hold_draft", "edit_draft", "sync_calendar", "queue_top_texts", "draft_selection"}:
            if not source.lower().startswith(("certainly", "ready", "starting", "welcome back")):
                return f"Certainly. {source[0].lower() + source[1:] if len(source) > 1 else source.lower()}"
        return source

    def build_response(intent: str, answer: str, items=None, brief=None, suggested_actions=None, actions=None, auto_execute=False):
        default_prompts = [
            "What's on my agenda for today?",
            "Who do I have to call today?",
            "Who should I focus on first?",
            "What changed since this morning?",
            "Who has gone cold?",
            "Which leads are open to warranty and add-ons?",
            "Show my KPIs",
            "How far am I from my next tier?",
        ]
        polished_answer = courteous_answer(intent, answer)
        return {
            "intent": intent,
            "prompt": text,
            "answer": polished_answer,
            "brief": courteous_brief(intent, brief, polished_answer),
            "items": items or [],
            "suggested_actions": suggested_actions or [],
            "actions": actions or [],
            "auto_execute": auto_execute,
            "suggested_prompts": default_prompts,
        }

    benchmarks_payload = (get_mission_control() or {}).get("benchmarks", {})

    open_match = re.match(r"^\s*open\s+(.+?)\s*$", normalized)
    if open_match:
        lead = find_lead_by_name(open_match.group(1))
        if not lead:
            return build_response(
                "open_lead",
                f"I could not find a lead matching {open_match.group(1)!r}.",
                brief="No matching lead found.",
                suggested_actions=[
                    "Ask who you should focus on first.",
                    "Open Lead Detail and choose a lead manually.",
                ],
            )
        return build_response(
            "open_lead",
            f"Opening {lead.get('full_name') or 'that lead'} now.",
            items=[lead],
            brief=f"{lead.get('full_name') or 'Lead'} is ready in Lead Detail.",
            actions=[
                {
                    "type": "open_lead",
                    "label": f"Open {lead.get('full_name') or 'lead'}",
                    "lead_id": lead.get("lead_id"),
                }
            ],
            auto_execute=True,
        )

    approve_match = re.match(r"^\s*approve\s+draft\s+(\d+)\s*$", normalized)
    if approve_match:
        pending_drafts = [item for item in pending_queue if (item.get("approval_status") or "").upper() == "PENDING"]
        index = int(approve_match.group(1)) - 1
        if index < 0 or index >= len(pending_drafts):
            return build_response(
                "approve_draft",
                "I could not find that draft number in the pending approval queue.",
                brief="That draft index is not available in the queue right now.",
                suggested_actions=[
                    "Ask what is waiting for approval first.",
                ],
            )
        item = pending_drafts[index]
        return build_response(
            "approve_draft",
            f"Approving draft {index + 1} for {item.get('full_name') or 'that lead'} now.",
            items=[item],
            brief=f"Draft {index + 1} is being approved and sent through safety control.",
            actions=[
                {
                    "type": "approve_queue_item",
                    "label": f"Approve {item.get('full_name') or 'draft'}",
                    "queue_id": item.get("queue_id"),
                }
            ],
            auto_execute=True,
        )

    replay_match = re.match(r"^\s*replay\s+blocked\s+item\s+(\d+)\s*$", normalized)
    if replay_match:
        index = int(replay_match.group(1)) - 1
        if index < 0 or index >= len(blocked_queue):
            return build_response(
                "replay_blocked",
                "I could not find that blocked item number.",
                brief="That blocked item is not available right now.",
                suggested_actions=[
                    "Ask to show only blocked approvals first.",
                ],
            )
        item = blocked_queue[index]
        return build_response(
            "replay_blocked",
            f"Replaying blocked item {index + 1} for {item.get('full_name') or 'that lead'} now.",
            items=[item],
            brief=f"Blocked item {index + 1} is being replayed.",
            actions=[
                {
                    "type": "replay_queue_item",
                    "label": f"Replay {item.get('full_name') or 'blocked item'}",
                    "queue_id": item.get("queue_id"),
                }
            ],
            auto_execute=True,
        )

    hold_match = re.match(r"^\s*hold\s+draft\s+(\d+)\s*$", normalized)
    if hold_match:
        pending_drafts = [item for item in pending_queue if (item.get("approval_status") or "").upper() == "PENDING"]
        index = int(hold_match.group(1)) - 1
        if index < 0 or index >= len(pending_drafts):
            return build_response(
                "hold_draft",
                "I could not find that draft number in the pending approval queue.",
                brief="That draft index is not available in the queue right now.",
                suggested_actions=[
                    "Ask what is waiting for approval first.",
                ],
            )
        item = pending_drafts[index]
        return build_response(
            "hold_draft",
            f"Holding draft {index + 1} for {item.get('full_name') or 'that lead'} now.",
            items=[item],
            brief=f"Draft {index + 1} is being held in the queue.",
            actions=[
                {
                    "type": "hold_queue_item",
                    "label": f"Hold {item.get('full_name') or 'draft'}",
                    "queue_id": item.get("queue_id"),
                }
            ],
            auto_execute=True,
        )

    softer_match = re.match(r"^\s*edit\s+draft\s+(\d+)\s+to\s+sound\s+softer\s*$", normalized)
    if softer_match:
        pending_drafts = [item for item in pending_queue if (item.get("approval_status") or "").upper() == "PENDING"]
        index = int(softer_match.group(1)) - 1
        if index < 0 or index >= len(pending_drafts):
            return build_response(
                "edit_draft",
                "I could not find that draft number in the pending approval queue.",
                brief="That draft index is not available in the queue right now.",
                suggested_actions=[
                    "Ask what is waiting for approval first.",
                ],
            )
        item = pending_drafts[index]
        current_body = (get_queue_item(item.get("queue_id") or "") or {}).get("message_body") or ""
        new_body = soften_message(current_body)
        return build_response(
            "edit_draft",
            f"Softening draft {index + 1} for {item.get('full_name') or 'that lead'} now.",
            items=[{**item, "draft_message": new_body}],
            brief=f"Draft {index + 1} is being rewritten in a softer tone.",
            actions=[
                {
                    "type": "edit_queue_item",
                    "label": f"Soften {item.get('full_name') or 'draft'}",
                    "queue_id": item.get("queue_id"),
                    "message": new_body,
                }
            ],
            auto_execute=True,
        )

    if "sync my calendar now" in normalized or "sync calendar now" in normalized:
        return build_response(
            "sync_calendar",
            "Syncing your Toyota OS calendar now.",
            brief="Starting Google Calendar sync.",
            actions=[
                {
                    "type": "sync_calendar",
                    "label": "Sync Google Calendar",
                }
            ],
            auto_execute=True,
        )

    if "text my top 3 once approved" in normalized or "queue texts for my top 3" in normalized:
        drafts = build_follow_up_drafts(limit=3)
        ENGINE_STATE["drafts"] = drafts
        return build_response(
            "queue_top_texts",
            "Preparing approval-queue texts for your top 3 leads now.",
            items=drafts,
            brief="Top-3 text drafts are being queued for approval.",
            actions=[
                {
                    "type": "queue_top_texts",
                    "label": "Queue top 3 texts",
                }
            ],
            auto_execute=True,
        )

    if any(phrase in normalized for phrase in lunch_break_prompts):
        break_minutes = 60
        hour_match = re.search(r"(\d+)\s*[- ]?\s*hour", normalized)
        minute_match = re.search(r"(\d+)\s*[- ]?\s*minute", normalized)
        if hour_match:
            break_minutes = max(15, min(int(hour_match.group(1)) * 60, 180))
        elif minute_match:
            break_minutes = max(15, min(int(minute_match.group(1)), 180))
        break_until = datetime.now(timezone.utc).timestamp() + (break_minutes * 60)
        resume_plan = build_power_block(target_minutes=120, focus="general")
        ENGINE_STATE["break_context"] = {
            "break_until": break_until,
            "resume_plan": resume_plan,
            "recorded_at": now_iso,
        }
        preview_blocks = resume_plan.get("blocks", [])[:3]
        lines = []
        for idx, row in enumerate(preview_blocks, start=1):
            label = row.get("full_name") or row.get("title") or "Toyota OS item"
            lines.append(f"{idx}. {row.get('title')} for {label}")
        return build_response(
            "lunch_break",
            f"Take your break. When you get back, pick up with: " + " ".join(lines),
            items=preview_blocks,
            brief=f"Lunch break logged for about {break_minutes} minutes.",
            suggested_actions=[
                "I'm back",
                "What changed since my last check-in?",
            ],
        )

    if normalized.strip() in {"im back", "i'm back", "back from lunch", "im back from lunch", "i'm back from lunch"}:
        resume_context = ENGINE_STATE.get("break_context") or {}
        resume_plan = build_power_block(target_minutes=120, focus="general")
        if resume_context.get("resume_plan"):
            resume_plan = build_power_block(target_minutes=120, focus="general")
        blocks = resume_plan.get("blocks", [])
        if not blocks:
            return build_response(
                "return_from_break",
                "Welcome back. I do not see any urgent Toyota OS work waiting right now.",
                brief="No urgent follow-up is waiting after your break.",
                suggested_actions=[
                    "Who is most likely to buy today?",
                    "What is waiting for approval?",
                ],
            )
        lines = []
        for idx, row in enumerate(blocks[:4], start=1):
            label = row.get("full_name") or row.get("title") or "Toyota OS item"
            lines.append(f"{idx}. {row.get('title')} for {label}")
        return build_response(
            "return_from_break",
            "Welcome back. Here is where to pick up: " + " ".join(lines),
            items=blocks[:6],
            brief="Resume plan is ready.",
            suggested_actions=[
                "What changed since my last check-in?",
                "Who do I have to call today?",
            ],
        )

    if "blocked approval" in normalized or "blocked approvals" in normalized or "show only blocked approvals" in normalized:
        return build_response(
            "blocked_queue",
            "Showing only blocked approval items.",
            brief="Filtered the queue to blocked items.",
            actions=[
                {
                    "type": "filter_queue",
                    "label": "Show blocked approvals",
                    "filter": "blocked",
                }
            ],
            auto_execute=True,
        )

    draft_selection = re.match(r"^\s*turn draft\s+(\d+)\s+into an?\s+approval-queue message\s*$", normalized)
    if draft_selection:
        index = int(draft_selection.group(1)) - 1
        drafts = ENGINE_STATE.get("drafts") or []
        if index < 0 or index >= len(drafts):
            return build_response(
                "draft_selection",
                "I could not find that draft number in the current briefing.",
                brief="That draft index is not available right now.",
                suggested_actions=[
                    "Ask me to draft a follow-up for your top leads first.",
                ],
            )
        draft = drafts[index]
        return build_response(
            "draft_selection",
            f"Turning draft {index + 1} into a pending approval-queue message now.",
            items=[draft],
            brief=f"Draft {index + 1} is being added to the approval queue.",
            actions=[
                {
                    "type": "create_sms_draft",
                    "label": f"Create draft for {draft.get('full_name') or 'lead'}",
                    "lead_id": draft.get("lead_id"),
                    "message": draft.get("draft_message"),
                    "draft_purpose": "engine_follow_up_suggestion",
                }
            ],
            auto_execute=True,
        )

    if any(phrase in normalized for phrase in call_prompts):
        if not call_sheet:
            return build_response(
                "today_calls",
                "You do not have any open call tasks due today right now.",
                brief="No call tasks are due today.",
                suggested_actions=[
                    "Run the daily planner to generate today’s call sheet.",
                    "Ask for hot leads if you want the best people to call next.",
                ],
            )
        lines = []
        items = []
        for row in call_sheet[:8]:
            label = row.get("full_name") or "Unknown lead"
            when = fmt_time(row.get("due_at") or row.get("next_action_at"))
            vehicle = row.get("vehicle_interest") or "vehicle not set"
            phone = row.get("phone") or "no phone"
            lines.append(f"{label} at {when} about {vehicle} ({phone})")
            items.append({
                "lead_id": row.get("lead_id"),
                "full_name": label,
                "phone": phone,
                "vehicle_interest": vehicle,
                "task_title": row.get("title"),
                "due_at": row.get("due_at") or row.get("next_action_at"),
            })
        return build_response(
            "today_calls",
            f"You have {len(call_sheet)} call task(s) due today. Start with " + "; ".join(lines[:4]) + ".",
            items=items,
            brief=f"{len(call_sheet)} calls are due today.",
            suggested_actions=[
                "Open Approval Queue if you need fresh follow-up drafts.",
                "Ask what your day looks like for the full agenda.",
            ],
        )

    if any(phrase in normalized for phrase in buyer_prompts):
        if not best_buyers:
            return build_response(
                "best_buyers",
                "I do not see any strong same-day buyers surfaced right now.",
                brief="No obvious buy-today leads are surfaced right now.",
                suggested_actions=[
                    "Ask who you should focus on first.",
                    "Ask what your day looks like.",
                ],
            )
        lines = []
        for row in best_buyers[:5]:
            lead_name = row.get("full_name") or "Unknown lead"
            vehicle = row.get("vehicle_interest") or "vehicle not set"
            reason = row.get("priority_reason") or "pipeline focus"
            when = ""
            if row.get("appointment_at"):
                when = f" with an appointment at {fmt_time(row.get('appointment_at'))}"
            lines.append(f"{lead_name} on {vehicle}{when} because of {reason.replace('_', ' ')}")
        return build_response(
            "best_buyers",
            "The buyers most likely to move today are " + "; ".join(lines[:4]) + ".",
            items=best_buyers,
            brief=f"{len(best_buyers)} lead(s) look like your strongest buy-today opportunities.",
            suggested_actions=[
                "Ask who do I have to call today.",
                "Ask me to draft a follow-up for your top leads.",
            ],
        )

    if any(phrase in normalized for phrase in kpi_prompts):
        lead_flow = benchmarks_payload.get("lead_flow", {})
        funnel = benchmarks_payload.get("conversion_funnel", {})
        pipeline = benchmarks_payload.get("pipeline_health", {})
        execution = benchmarks_payload.get("execution_quality", {})
        backend = benchmarks_payload.get("backend_opportunity", {})
        comp = benchmarks_payload.get("compensation", {})
        answer = (
            f"Here is your current KPI board. "
            f"New leads today: {lead_flow.get('new_leads_today', 0)}. "
            f"Contacted within ten minutes: {lead_flow.get('pct_contacted_10m', 0)}%. "
            f"Contact to response: {funnel.get('contact_response_rate', 0)}%. "
            f"Active leads: {pipeline.get('active_leads', 0)} with {pipeline.get('stalled_leads_48h', 0)} stalled beyond 48 hours. "
            f"Approved outbound: {execution.get('pct_messages_approved', 0)}%. "
            f"Backend-interest leads: {backend.get('leads_with_backend_interest', 0)}. "
            f"You have sold {comp.get('units_sold_this_week', 0)} unit(s) this week, with an estimated total bonus of ${comp.get('estimated_total_bonus', 0)} and ${comp.get('gross_to_bonus_goal', 0)} left to the $27,000 net goal."
        )
        items = [
            {
                "item_type": "kpi",
                "title": "Lead Flow",
                "detail": f"{lead_flow.get('new_leads_today', 0)} new today, {lead_flow.get('pct_contacted_10m', 0)}% under 10 minutes"
            },
            {
                "item_type": "kpi",
                "title": "Pipeline",
                "detail": f"{pipeline.get('active_leads', 0)} active, {pipeline.get('stalled_leads_48h', 0)} stalled, {pipeline.get('hot_leads', 0)} hot"
            },
            {
                "item_type": "kpi",
                "title": "Backend",
                "detail": f"{backend.get('leads_with_backend_interest', 0)} backend-opportunity leads, avg score {backend.get('avg_backend_interest_score', 0)}"
            },
            {
                "item_type": "kpi",
                "title": "Compensation",
                "detail": f"{comp.get('units_sold_this_week', 0)} sold, ${comp.get('estimated_total_bonus', 0)} est. bonus, next rate ${comp.get('next_unit_rate', 0)}"
            },
        ]
        return build_response(
            "kpis",
            answer,
            items=items,
            brief="Your KPI board is ready.",
            suggested_actions=[
                "How far am I from my next tier?",
                "Which leads are open to warranty and add-ons?",
                "How close am I to the $27,000 bonus?",
                "Who should I focus on first?",
            ],
        )

    if any(phrase in normalized for phrase in next_tier_prompts):
        comp = benchmarks_payload.get("compensation", {})
        units_to_next = comp.get("units_to_next_tier", 0)
        next_rate = comp.get("next_unit_rate", 0)
        sold = comp.get("units_sold_this_week", 0)
        if units_to_next <= 0:
            answer = f"You are already at the top visible tier for this week. You have {sold} sold unit(s), and each additional deal is currently paying ${next_rate} per unit."
        else:
            answer = f"You are {units_to_next} unit(s) away from your next pay tier. You have {sold} sold this week, and the next tier is paying ${next_rate} per unit."
        return build_response(
            "next_tier",
            answer,
            items=[{
                "item_type": "compensation",
                "title": "Next Tier",
                "detail": f"{sold} sold, {units_to_next} to next tier, next rate ${next_rate}"
            }],
            brief="Your next-tier pacing is ready.",
            suggested_actions=[
                "How close am I to the $27,000 bonus?",
                "Show my KPIs",
            ],
        )

    if any(phrase in normalized for phrase in net_bonus_prompts):
        comp = benchmarks_payload.get("compensation", {})
        gap = comp.get("gross_to_bonus_goal", 0)
        weekly_net = comp.get("weekly_net_profit", 0)
        earned = comp.get("net_bonus_earned", 0)
        if earned:
            answer = f"You are already across the $27,000 net line this week. Weekly net is ${weekly_net}, so the $2,700 net-profit bonus is in play."
        else:
            answer = f"You are ${gap} away from the $27,000 net-profit bonus. Weekly net is currently ${weekly_net}, and the bonus unlock is $2,700 once you cross the line."
        return build_response(
            "net_bonus",
            answer,
            items=[{
                "item_type": "compensation",
                "title": "Net Bonus",
                "detail": f"Weekly net ${weekly_net}, remaining ${gap}, earned ${earned}"
            }],
            brief="Your net-profit bonus pacing is ready.",
            suggested_actions=[
                "How far am I from my next tier?",
                "Show my KPIs",
            ],
        )

    if any(phrase in normalized for phrase in product_traction_prompts):
        products = benchmarks_payload.get("backend_products", {})
        ranked = [
            ("Warranty", products.get("warranty_interest", 0)),
            ("Service Contract", products.get("service_contract_interest", 0)),
            ("GAP", products.get("gap_interest", 0)),
            ("Maintenance", products.get("maintenance_interest", 0)),
            ("Appearance", products.get("appearance_interest", 0)),
        ]
        ranked.sort(key=lambda item: item[1], reverse=True)
        if not any(value for _, value in ranked):
            answer = "I don't see any backend-product traction logged yet. Once you start tagging warranty, GAP, maintenance, or service-contract interest, I can rank what is pulling best."
        else:
            answer = "Backend product traction right now is " + "; ".join(f"{name} at {value}" for name, value in ranked[:5]) + "."
        return build_response(
            "backend_traction",
            answer,
            items=[{
                "item_type": "backend_product",
                "title": name,
                "detail": f"{value} lead(s) tagged"
            } for name, value in ranked],
            brief="Backend-product traction is ready.",
            suggested_actions=[
                "Which leads are open to warranty and add-ons?",
                "Show my KPIs",
            ],
        )

    if any(phrase in normalized for phrase in stills_prompts):
        sql = """
        SELECT COALESCE(json_agg(row_to_json(t)), '[]'::json)::text
        FROM (
          SELECT
            COALESCE(still_name, 'Unnamed still') AS still_name,
            COUNT(*) AS deal_count,
            ROUND(COALESCE(SUM(still_bonus_amount), 0)::numeric, 2) AS total_bonus
          FROM leads
          WHERE sold_at IS NOT NULL
            AND COALESCE(sold_at, NOW()) >= date_trunc('week', NOW())
            AND COALESCE(sold_at, NOW()) < date_trunc('week', NOW()) + INTERVAL '7 days'
            AND COALESCE(still_bonus_amount, 0) > 0
          GROUP BY COALESCE(still_name, 'Unnamed still')
          ORDER BY total_bonus DESC, deal_count DESC
        ) t;
        """
        still_rows = fetch_json(sql) or []
        if not still_rows:
            answer = "I don't see any stills paying you right now. As soon as sold deals are tagged with a still and bonus amount, I'll show what is paying this week."
        else:
            answer = "Your stills paying right now are " + "; ".join(
                f"{row.get('still_name')} at ${row.get('total_bonus')} across {row.get('deal_count')} deal(s)"
                for row in still_rows[:5]
            ) + "."
        return build_response(
            "stills",
            answer,
            items=[{
                "item_type": "still",
                "title": row.get("still_name"),
                "detail": f"${row.get('total_bonus')} across {row.get('deal_count')} deal(s)"
            } for row in still_rows],
            brief="Your stills board is ready.",
            suggested_actions=[
                "How far am I from my next tier?",
                "How close am I to the $27,000 bonus?",
            ],
        )

    if any(phrase in normalized for phrase in backend_prompts):
        backend_candidates = []
        lead_snapshot = get_leads()
        for row in lead_snapshot:
            if (row.get("backend_interest_score") or 0) >= 60 or str(row.get("backend_value_band") or "").upper() in {"HIGH", "VERY_HIGH"}:
                backend_candidates.append(row)
        if not backend_candidates:
            return build_response(
                "backend_opportunity",
                "I don't see any leads with strong backend-product appetite surfaced right now.",
                brief="No high-backend-opportunity leads are surfaced.",
                suggested_actions=[
                    "Open a lead and update the backend profile after your next conversation.",
                    "Ask who is most likely to buy today.",
                ],
            )
        lines = []
        for row in backend_candidates[:5]:
            lead_name = row.get("full_name") or "Unknown lead"
            score = row.get("backend_interest_score") or 0
            band = row.get("backend_value_band") or "UNKNOWN"
            lines.append(f"{lead_name} is tracking at backend score {score} with a {str(band).lower()} value band")
        return build_response(
            "backend_opportunity",
            "The strongest backend opportunities right now are " + "; ".join(lines[:5]) + ".",
            items=backend_candidates[:5],
            brief=f"{len(backend_candidates)} lead(s) are showing backend-product potential.",
            suggested_actions=[
                "Open a lead and log warranty or add-on interest.",
                "Ask who should I focus on first.",
            ],
        )

    if any(phrase in normalized for phrase in last_checkin_prompts):
        if not previous_checkin:
            return build_response(
                "last_checkin_changes",
                "I do not have a previous check-in timestamp yet. Ask again after your next Toyota OS check-in and I will compare from there.",
                brief="No previous check-in is recorded yet.",
                suggested_actions=[
                    "Give me my San Rafael morning briefing.",
                    "What changed since this morning?",
                ],
            )
        changes = get_changes_since(previous_checkin)
        if not changes:
            return build_response(
                "last_checkin_changes",
                "Nothing new has been logged since your last Toyota OS check-in.",
                brief="No new logged changes since your last check-in.",
                suggested_actions=[
                    "Who is most likely to buy today?",
                    "What is waiting for approval?",
                ],
            )
        lines = []
        for row in changes[:6]:
            lead_name = row.get("full_name") or "Unknown lead"
            activity_type = row.get("activity_type") or "activity"
            outcome = row.get("outcome") or "updated"
            lines.append(f"{lead_name}: {activity_type} ({outcome}) at {fmt_time(row.get('created_at'))}")
        return build_response(
            "last_checkin_changes",
            "Since your last check-in, here is what moved: " + "; ".join(lines[:5]) + ".",
            items=changes,
            brief=f"{len(changes)} logged change(s) happened since your last check-in.",
            suggested_actions=[
                "Who do I have to call today?",
                "What is waiting for approval?",
            ],
        )

    if "have not touched in marin this week" in normalized or "untouched in marin this week" in normalized:
        if not untouched_week:
            return build_response(
                "untouched_week",
                "I do not see any open leads in your Marin pipeline that have gone untouched since the start of the week.",
                brief="No untouched Marin pipeline leads are surfaced this week.",
                suggested_actions=[
                    "Ask who has gone cold.",
                    "Ask who is most likely to buy today.",
                ],
            )
        lines = []
        for row in untouched_week[:6]:
            lead_name = row.get("full_name") or "Unknown lead"
            vehicle = row.get("vehicle_interest") or "vehicle not set"
            hours = round(float(row.get("hours_since_touch") or 0))
            lines.append(f"{lead_name} on {vehicle}, untouched for about {hours} hours")
        return build_response(
            "untouched_week",
            "These leads have not been touched in your Marin pipeline this week: " + "; ".join(lines[:5]) + ".",
            items=untouched_week,
            brief=f"{len(untouched_week)} lead(s) have gone untouched since the start of the week.",
            suggested_actions=[
                "Ask me to draft a follow-up for your top leads.",
                "Open a lead before sending outreach.",
            ],
        )

    if any(phrase in normalized for phrase in no_show_prompts):
        if not no_shows:
            return build_response(
                "no_shows",
                "I do not see any no-shows logged in the last 7 days.",
                brief="No recent no-shows are surfaced.",
                suggested_actions=[
                    "Who is most likely to buy today?",
                    "Show me everyone I have not touched in Marin this week.",
                ],
            )
        lines = []
        for row in no_shows[:5]:
            lead_name = row.get("full_name") or "Unknown lead"
            vehicle = row.get("vehicle_interest") or "vehicle not set"
            lines.append(f"{lead_name} for {vehicle} at {fmt_time(row.get('appointment_at'))}")
        return build_response(
            "no_shows",
            "These leads no-showed this week: " + "; ".join(lines[:5]) + ".",
            items=no_shows,
            brief=f"{len(no_shows)} recent no-show lead(s) are surfaced.",
            suggested_actions=[
                "Draft a follow-up for my top leads.",
                "Open a lead before sending outreach.",
            ],
        )

    if any(phrase in normalized for phrase in power_block_prompts):
        if not power_block:
            return build_response(
                "power_block",
                f"I do not have enough live tasks, queue items, or pipeline work to build a useful {block_request['target_minutes']}-minute block right now.",
                brief="No strong power block is available from current live data.",
                suggested_actions=[
                    "Who is most likely to buy today?",
                    "What is waiting for approval?",
                ],
            )
        lines = []
        for idx, row in enumerate(power_block, start=1):
            label = row.get("full_name") or row.get("title") or "Toyota OS item"
            chunk = row.get("chunk_name") or "Work Block"
            lines.append(f"{idx}. [{chunk}] {row.get('title')} for {label} ({row.get('duration_minutes')} min)")
        target_minutes = power_block_plan.get("target_minutes", block_request["target_minutes"])
        scheduled_minutes = power_block_plan.get("scheduled_minutes", sum(int(item.get("duration_minutes") or 0) for item in power_block))
        chunk_summary = ", ".join(
            f"{chunk.get('name')} {chunk.get('minutes')} min"
            for chunk in power_block_plan.get("chunks", [])
        )
        scope = "Marin internet leads" if power_block_plan.get("internet_only") else "your current Toyota OS workload"
        return build_response(
            "power_block",
            f"Here is a grounded work plan for the next {target_minutes} minutes across {scope}: " + " ".join(lines),
            items=power_block,
            brief=f"{len(power_block)} focused action(s) fill about {scheduled_minutes} of {target_minutes} minutes. {chunk_summary}",
            suggested_actions=[
                "Who do I have to call today?",
                "What is waiting for approval?",
            ],
        )

    if any(phrase in normalized for phrase in briefing_prompts):
        agenda_count = len(agenda_items)
        call_count = len(call_sheet)
        hot_count = len(best_buyers) or len(hot_leads)
        pending_count = len(pending_queue)
        blocked_count = len(blocked_queue)
        appt_count = len(appointments)
        opener = "Good morning from Toyota OS for San Rafael."
        body_parts = [
            f"You have {agenda_count} agenda item(s) on deck",
            f"{call_count} call task(s) due today",
            f"{appt_count} appointment(s)",
            f"{pending_count} queue item(s) waiting",
        ]
        if blocked_count:
            body_parts.append(f"{blocked_count} blocked approval item(s)")
        if hot_count:
            body_parts.append(f"{hot_count} lead(s) that deserve first attention")
        answer = opener + " " + ", ".join(body_parts) + "."
        suggested = [
            "Who is most likely to buy today?",
            "Who do I have to call today?",
            "What is waiting for approval?",
        ]
        items = (best_buyers[:3] if best_buyers else hot_leads[:3]) + appointments[:2]
        return build_response(
            "morning_briefing",
            answer,
            items=items,
            brief="San Rafael morning briefing is ready.",
            suggested_actions=suggested,
        )

    if any(phrase in normalized for phrase in change_prompts):
        if not morning_changes:
            return build_response(
                "morning_changes",
                "I do not see any lead activity logged today yet.",
                brief="There have not been any logged lead changes yet today.",
                suggested_actions=[
                    "Ask what is waiting for approval.",
                    "Ask who you should focus on first.",
                ],
            )
        lines = []
        for row in morning_changes[:6]:
            lead_name = row.get("full_name") or "Unknown lead"
            activity_type = row.get("activity_type") or "activity"
            outcome = row.get("outcome") or "updated"
            lines.append(f"{lead_name}: {activity_type} ({outcome}) at {fmt_time(row.get('created_at'))}")
        return build_response(
            "morning_changes",
            "Since this morning, here is the latest movement: " + "; ".join(lines[:5]) + ".",
            items=morning_changes,
            brief=f"{len(morning_changes)} logged activity item(s) happened today.",
            suggested_actions=[
                "Ask what is waiting for approval if you want the outbound blockers.",
                "Ask who do I have to call today for action items.",
            ],
        )

    if any(phrase in normalized for phrase in hot_lead_prompts):
        if not hot_leads:
            return build_response(
                "hot_leads",
                "I do not see any leads flagged as hot right now.",
                brief="No hot leads are currently surfaced.",
                suggested_actions=[
                    "Ask who you need to call today.",
                    "Refresh Mission Control to review pipeline health.",
                ],
            )
        items = []
        lines = []
        for row in hot_leads[:5]:
            label = row.get("full_name") or "Unknown lead"
            vehicle = row.get("vehicle_interest") or "vehicle not set"
            action = row.get("next_action") or "follow up"
            items.append(row)
            lines.append(f"{label} on {vehicle}, with next action: {action}")
        return build_response(
            "hot_leads",
            "Your best leads right now are " + "; ".join(lines[:4]) + ".",
            items=items,
            brief=f"{len(hot_leads)} hot lead(s) are currently surfaced.",
            suggested_actions=[
                "Ask who you should call first.",
                "Open Lead Detail to review the top record before outreach.",
            ],
        )

    if any(phrase in normalized for phrase in cold_prompts):
        if not cold_leads:
            return build_response(
                "cold_leads",
                "I do not see any cold or stalled leads right now.",
                brief="No open leads are past the 48-hour stale threshold.",
                suggested_actions=[
                    "Ask who you should focus on first.",
                    "Ask what changed since this morning.",
                ],
            )
        lines = []
        for row in cold_leads[:5]:
            lead_name = row.get("full_name") or "Unknown lead"
            vehicle = row.get("vehicle_interest") or "vehicle not set"
            hours = round(float(row.get("hours_since_touch") or 0))
            lines.append(f"{lead_name} on {vehicle}, untouched for about {hours} hours")
        return build_response(
            "cold_leads",
            "These leads have gone cold: " + "; ".join(lines[:5]) + ".",
            items=cold_leads,
            brief=f"{len(cold_leads)} lead(s) are stale beyond 48 hours.",
            suggested_actions=[
                "Ask me to draft a follow-up for your top leads.",
                "Open Lead Detail before sending outreach.",
            ],
        )

    if any(phrase in normalized for phrase in queue_prompts):
        if not pending_queue:
            return build_response(
                "queue_status",
                "Your approval queue is clear right now.",
                brief="No pending or approved-unsent drafts are waiting.",
                suggested_actions=[
                    "Ask who you need to call today.",
                    "Refresh the queue after new intake runs.",
                ],
            )
        lines = []
        for row in pending_queue[:5]:
            lead_name = row.get("full_name") or "Unknown lead"
            purpose = row.get("draft_purpose") or row.get("message_type") or "draft"
            status = row.get("approval_status") or "PENDING"
            lines.append(f"{lead_name} has a {purpose} item in {status}")
        return build_response(
            "queue_status",
            f"You have {len(pending_queue)} queue item(s) waiting. " + ". ".join(lines[:4]) + ".",
            items=pending_queue,
            brief=f"{len(pending_queue)} draft(s) need review or dispatch.",
            suggested_actions=[
                "Open Approval Queue to review them.",
                "Ask who should I focus on first for lead prioritization.",
            ],
        )

    if any(phrase in normalized for phrase in draft_prompts):
        drafts = build_follow_up_drafts(limit=3)
        ENGINE_STATE["drafts"] = drafts
        if not drafts:
            return build_response(
                "draft_followups",
                "I do not have strong follow-up candidates to draft right now.",
                brief="No draft candidates are surfaced right now.",
                suggested_actions=[
                    "Ask who you should focus on first.",
                    "Ask who has gone cold.",
                ],
            )
        return build_response(
            "draft_followups",
            "I prepared follow-up drafts for your top leads.",
            items=drafts,
            brief=f"{len(drafts)} draft follow-up message(s) are ready for review.",
            suggested_actions=[
                "Open Lead Detail if you want to turn one into an approval-queue draft.",
                "Ask who do I have to call today to prioritize the send order.",
            ],
            actions=[
                {
                    "type": "create_sms_draft",
                    "label": f"Queue draft {idx + 1} for {draft.get('full_name') or 'lead'}",
                    "lead_id": draft.get("lead_id"),
                    "message": draft.get("draft_message"),
                    "draft_purpose": "engine_follow_up_suggestion",
                }
                for idx, draft in enumerate(drafts)
            ],
        )

    if any(phrase in normalized for phrase in appointment_prompts):
        afternoon_only = "afternoon" in normalized
        morning_only = "morning" in normalized
        filtered = []
        for row in appointments:
            when = row.get("appointment_at")
            hour = None
            try:
                hour = datetime.fromisoformat(str(when).replace("Z", "+00:00")).astimezone().hour
            except Exception:
                hour = None
            if afternoon_only and hour is not None and hour < 12:
                continue
            if morning_only and hour is not None and hour >= 12:
                continue
            filtered.append(row)
        if not filtered:
            label = "this afternoon" if afternoon_only else "this morning" if morning_only else "today"
            return build_response(
                "appointments",
                f"You do not have any appointments scheduled {label}.",
                brief=f"No appointments are scheduled {label}.",
                suggested_actions=[
                    "Ask what your day looks like for tasks and schedule blocks.",
                    "Ask who you need to call today to fill the day.",
                ],
            )
        lines = []
        for row in filtered[:5]:
            lead_name = row.get("full_name") or "Unknown lead"
            vehicle = row.get("vehicle_interest") or "vehicle not set"
            lines.append(f"{lead_name} at {fmt_time(row.get('appointment_at'))} for {vehicle}")
        return build_response(
            "appointments",
            "You have " + "; ".join(lines[:5]) + ".",
            items=filtered,
            brief=f"{len(filtered)} appointment(s) are on the calendar.",
            suggested_actions=[
                "Ask what your day looks like to combine appointments with tasks.",
                "Open Daily Command to review the calendar feed.",
            ],
        )

    if any(phrase in normalized for phrase in agenda_prompts) or "today" in normalized or "day" in normalized:
        if not agenda_items:
            return build_response(
                "today_agenda",
                "Your agenda is clear right now. I do not see any schedule blocks, appointments, or due tasks for today.",
                brief="Your day is currently open.",
                suggested_actions=[
                    "Run or verify the daily planner if you expected a fuller day.",
                    "Ask who you have to call today to see follow-up work.",
                ],
            )
        lines = []
        items = []
        for row in agenda_items[:10]:
            start = fmt_time(row.get("start_time"))
            title = row.get("title") or row.get("item_type") or "Agenda item"
            detail = row.get("detail") or ""
            lines.append(f"{start}: {title}" + (f" - {detail}" if detail else ""))
            items.append(row)
        queue_hint = ""
        if pending_queue:
            queue_hint = f" You also have {len(pending_queue)} draft(s) waiting in the approval queue."
        return build_response(
            "today_agenda",
            f"You have {len(agenda_items)} agenda item(s) for today. " + " ".join(lines[:5]) + queue_hint,
            items=items,
            brief=f"{len(agenda_items)} agenda item(s) and {preview.get('event_count', 0)} calendar event(s) are on deck.",
            suggested_actions=[
                "Ask who you have to call today for the call sheet.",
                "Ask about pending approvals if you want to clear outbound work.",
            ],
        )

    return build_response(
        "fallback",
        (
            "I can help with your day plan, calls, hot leads, appointments, approval queue, and lightweight operator actions. "
            "Try asking what your day looks like, who is most likely to buy today, open a lead, show blocked approvals, or sync your calendar."
        ),
        brief="Ask about agenda, buyers, calls, queue status, or operator actions.",
        suggested_actions=[
            "What's on my agenda for today?",
            "Who is most likely to buy today?",
            "Who do I have to call today?",
            "What is waiting for approval?",
        ],
    )


def ics_escape(value: str) -> str:
    return (
        (value or "")
        .replace("\\", "\\\\")
        .replace(";", "\\;")
        .replace(",", "\\,")
        .replace("\r\n", "\\n")
        .replace("\n", "\\n")
    )


def format_ics_timestamp(value: str) -> str:
    dt = parse_dt(value)
    if not dt:
        dt = datetime.now(timezone.utc)
    if dt.tzinfo is None:
        dt = dt.replace(tzinfo=timezone.utc)
    return dt.astimezone(timezone.utc).strftime("%Y%m%dT%H%M%SZ")


def build_ics(preview: dict) -> str:
    lines = [
        "BEGIN:VCALENDAR",
        "VERSION:2.0",
        "PRODID:-//Toyota OS//Mission Control//EN",
        "CALSCALE:GREGORIAN",
        "METHOD:PUBLISH",
    ]
    stamp = datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%SZ")
    for event in preview.get("events", []):
        title = event.get("title") or "Toyota OS Event"
        description = event.get("description") or ""
        start_time = format_ics_timestamp(event.get("start_time"))
        end_time = format_ics_timestamp(event.get("end_time") or event.get("start_time"))
        uid = f"{event.get('source_type','event')}-{event.get('source_id','unknown')}@toyota-os"
        lines.extend(
            [
                "BEGIN:VEVENT",
                f"UID:{ics_escape(uid)}",
                f"DTSTAMP:{stamp}",
                f"DTSTART:{start_time}",
                f"DTEND:{end_time}",
                f"SUMMARY:{ics_escape(title)}",
                f"DESCRIPTION:{ics_escape(description)}",
                "END:VEVENT",
            ]
        )
    lines.append("END:VCALENDAR")
    return "\r\n".join(lines) + "\r\n"


def get_google_calendar_config():
    config = load_json_file(GOOGLE_CONFIG_PATH, {})
    if "calendar_id" not in config:
        config["calendar_id"] = DEFAULT_CALENDAR_ID
    return config


def save_google_calendar_config(config: dict):
    save_json_file(GOOGLE_CONFIG_PATH, config)


def get_google_tokens():
    return load_json_file(GOOGLE_TOKENS_PATH, {})


def save_google_tokens(tokens: dict):
    save_json_file(GOOGLE_TOKENS_PATH, tokens)


def clear_google_tokens():
    if GOOGLE_TOKENS_PATH.exists():
        GOOGLE_TOKENS_PATH.unlink()


def google_ready_for_auth():
    return bool(GOOGLE_CLIENT_ID and GOOGLE_CLIENT_SECRET)


def create_google_oauth_state():
    state = secrets.token_urlsafe(24)
    save_json_file(
        GOOGLE_STATE_PATH,
        {"state": state, "created_at": datetime.now(timezone.utc).isoformat()},
    )
    return state


def validate_google_oauth_state(value: str):
    payload = load_json_file(GOOGLE_STATE_PATH, {})
    return bool(value and payload.get("state") == value)


def build_google_auth_url():
    if not google_ready_for_auth():
        raise RuntimeError("Google OAuth is not configured. Set GOOGLE_CLIENT_ID and GOOGLE_CLIENT_SECRET.")
    state = create_google_oauth_state()
    params = {
        "client_id": GOOGLE_CLIENT_ID,
        "redirect_uri": GOOGLE_REDIRECT_URI,
        "response_type": "code",
        "scope": GOOGLE_CALENDAR_SCOPE,
        "access_type": "offline",
        "prompt": "consent",
        "include_granted_scopes": "true",
        "state": state,
    }
    return f"{GOOGLE_AUTH_URL}?{urlencode(params)}"


def exchange_google_code(code: str):
    data = urlencode(
        {
            "code": code,
            "client_id": GOOGLE_CLIENT_ID,
            "client_secret": GOOGLE_CLIENT_SECRET,
            "redirect_uri": GOOGLE_REDIRECT_URI,
            "grant_type": "authorization_code",
        }
    ).encode("utf-8")
    request = Request(
        GOOGLE_TOKEN_URL,
        data=data,
        headers={"Content-Type": "application/x-www-form-urlencoded"},
        method="POST",
    )
    with urlopen(request, timeout=20) as response:
        payload = json.loads(response.read().decode("utf-8"))
    payload["created_at"] = datetime.now(timezone.utc).isoformat()
    return payload


def refresh_google_token(tokens: dict):
    refresh_token = tokens.get("refresh_token")
    if not refresh_token:
        raise RuntimeError("Google refresh token is missing. Reconnect Google Calendar.")
    data = urlencode(
        {
            "client_id": GOOGLE_CLIENT_ID,
            "client_secret": GOOGLE_CLIENT_SECRET,
            "refresh_token": refresh_token,
            "grant_type": "refresh_token",
        }
    ).encode("utf-8")
    request = Request(
        GOOGLE_TOKEN_URL,
        data=data,
        headers={"Content-Type": "application/x-www-form-urlencoded"},
        method="POST",
    )
    with urlopen(request, timeout=20) as response:
        payload = json.loads(response.read().decode("utf-8"))
    merged = {**tokens, **payload, "created_at": datetime.now(timezone.utc).isoformat()}
    if "refresh_token" not in merged:
        merged["refresh_token"] = refresh_token
    save_google_tokens(merged)
    return merged


def get_valid_google_tokens():
    if not google_ready_for_auth():
        raise RuntimeError("Google OAuth is not configured.")
    tokens = get_google_tokens()
    if not tokens.get("access_token"):
        raise RuntimeError("Google Calendar is not connected.")
    expires_in = int(tokens.get("expires_in", 0) or 0)
    created_at = parse_dt(tokens.get("created_at"))
    if not created_at:
        return refresh_google_token(tokens)
    expires_at = created_at.timestamp() + max(expires_in - 120, 0)
    if datetime.now(timezone.utc).timestamp() >= expires_at:
        return refresh_google_token(tokens)
    return tokens


def google_api_request(method: str, path: str, payload=None, query=None, tokens=None):
    if tokens is None:
        tokens = get_valid_google_tokens()
    url = f"{GOOGLE_CALENDAR_API}{path}"
    if query:
        url = f"{url}?{urlencode(query, doseq=True)}"
    headers = {
        "Authorization": f"Bearer {tokens['access_token']}",
        "Accept": "application/json",
    }
    data = None
    if payload is not None:
        headers["Content-Type"] = "application/json"
        data = json.dumps(payload).encode("utf-8")
    request = Request(url, data=data, headers=headers, method=method)
    try:
        with urlopen(request, timeout=20) as response:
            body = response.read().decode("utf-8")
            return json.loads(body) if body else {}
    except HTTPError as exc:
        body = exc.read().decode("utf-8")
        if exc.code == 401 and tokens is not None:
            refreshed = refresh_google_token(tokens)
            return google_api_request(method, path, payload=payload, query=query, tokens=refreshed)
        message = body or exc.reason
        raise RuntimeError(f"Google Calendar API error {exc.code}: {message}") from exc


def list_google_calendars():
    payload = google_api_request("GET", "/users/me/calendarList")
    items = payload.get("items", [])
    return [
        {
            "id": item.get("id"),
            "summary": item.get("summary"),
            "primary": item.get("primary", False),
            "accessRole": item.get("accessRole"),
            "timeZone": item.get("timeZone"),
        }
        for item in items
    ]


def build_google_status():
    status = {
        "configured": google_ready_for_auth(),
        "connected": False,
        "calendar_id": get_google_calendar_config().get("calendar_id", DEFAULT_CALENDAR_ID),
        "redirect_uri": GOOGLE_REDIRECT_URI,
        "approval_mode": APPROVAL_MODE,
        "calendars": [],
    }
    if not status["configured"]:
        status["message"] = "Set GOOGLE_CLIENT_ID and GOOGLE_CLIENT_SECRET to connect Google Calendar."
        return status
    tokens = get_google_tokens()
    if not tokens.get("access_token"):
        status["message"] = "Google Calendar is not connected yet."
        return status
    try:
        get_valid_google_tokens()
        status["connected"] = True
        status["calendars"] = list_google_calendars()
        status["message"] = "Google Calendar is connected."
    except Exception as exc:
        status["message"] = str(exc)
    return status


def resend_configured():
    return bool(RESEND_API_KEY and RESEND_FROM_EMAIL)


def build_resend_status():
    return {
        "configured": resend_configured(),
        "from_email": RESEND_FROM_EMAIL or "",
        "reply_to": RESEND_REPLY_TO or "",
        "provider": "Resend",
        "message": (
            "Resend is ready for outbound email."
            if resend_configured()
            else "Set RESEND_API_KEY and RESEND_FROM_EMAIL to enable outbound email."
        ),
    }


def resend_request(path: str, payload: dict):
    if not resend_configured():
        raise RuntimeError("Resend is not configured. Set RESEND_API_KEY and RESEND_FROM_EMAIL.")
    request = Request(
        f"{RESEND_API_BASE}{path}",
        data=json.dumps(payload).encode("utf-8"),
        headers={
            "Authorization": f"Bearer {RESEND_API_KEY}",
            "Content-Type": "application/json",
        },
        method="POST",
    )
    try:
        with urlopen(request, timeout=20) as response:
            body = response.read().decode("utf-8")
            return json.loads(body) if body else {}
    except HTTPError as exc:
        body = exc.read().decode("utf-8")
        raise RuntimeError(f"Resend API error {exc.code}: {body or exc.reason}") from exc


def build_email_subject(item: dict) -> str:
    vehicle = item.get("vehicle_interest") or "your Toyota"
    name = item.get("full_name") or "there"
    purpose = item.get("draft_purpose") or "follow_up"
    if purpose == "new_lead_first_touch":
        return f"Toyota follow-up on {vehicle}"
    return f"Toyota update for {name}"


def send_email_via_resend(item: dict):
    recipient = (item.get("email") or "").strip()
    if not recipient:
        raise RuntimeError("Lead does not have an email address for Resend delivery.")
    subject = build_email_subject(item)
    text_body = item.get("final_message_body") or ""
    payload = {
        "from": RESEND_FROM_EMAIL,
        "to": [recipient],
        "subject": subject,
        "text": text_body,
    }
    if RESEND_REPLY_TO:
        payload["reply_to"] = [RESEND_REPLY_TO]
    response = resend_request("/emails", payload)
    return {
        "provider": "resend",
        "provider_message_id": response.get("id", ""),
        "subject": subject,
        "to": recipient,
    }


def build_google_event_id(event: dict) -> str:
    return sha1(f"{event.get('source_type')}:{event.get('source_id')}".encode("utf-8")).hexdigest()


def build_google_event(event: dict):
    return {
        "id": build_google_event_id(event),
        "summary": event.get("title") or "Toyota OS Event",
        "description": event.get("description") or "",
        "start": {
            "dateTime": event.get("start_time"),
            "timeZone": os.environ.get("TZ", "America/Los_Angeles"),
        },
        "end": {
            "dateTime": event.get("end_time") or event.get("start_time"),
            "timeZone": os.environ.get("TZ", "America/Los_Angeles"),
        },
        "extendedProperties": {
            "private": {
                "toyotaSourceType": str(event.get("source_type", "")),
                "toyotaSourceId": str(event.get("source_id", "")),
                "toyotaLeadId": str(event.get("lead_id", "")),
            }
        },
    }


def choose_default_google_calendar():
    config = get_google_calendar_config()
    if config.get("calendar_id") and config["calendar_id"] != DEFAULT_CALENDAR_ID:
        return config["calendar_id"]
    calendars = list_google_calendars()
    primary = next((item for item in calendars if item.get("primary")), None)
    config["calendar_id"] = (primary or {}).get("id", DEFAULT_CALENDAR_ID)
    config["calendar_summary"] = (primary or {}).get("summary", "Primary")
    save_google_calendar_config(config)
    return config["calendar_id"]


def sync_events_to_google_calendar(preview: dict):
    choose_default_google_calendar()
    config = get_google_calendar_config()
    calendar_id = config.get("calendar_id", DEFAULT_CALENDAR_ID)
    synced = []
    for event in preview.get("events", []):
        google_event = build_google_event(event)
        path = f"/calendars/{quote(calendar_id, safe='')}/events/{quote(google_event['id'], safe='')}"
        try:
            try:
                google_api_request("GET", path)
                google_api_request("PUT", path, payload=google_event)
                action = "updated"
            except RuntimeError as exc:
                if "404" not in str(exc):
                    raise
                insert_path = f"/calendars/{quote(calendar_id, safe='')}/events"
                google_api_request("POST", insert_path, payload=google_event)
                action = "created"
            synced.append({"id": google_event["id"], "summary": google_event["summary"], "action": action})
        except RuntimeError as exc:
            synced.append({"id": google_event["id"], "summary": google_event["summary"], "action": "failed", "error": str(exc)})
    return {
        "status": "synced",
        "calendar_id": calendar_id,
        "event_count": preview["event_count"],
        "results": synced,
    }


def disconnect_google_calendar():
    clear_google_tokens()
    if GOOGLE_STATE_PATH.exists():
        GOOGLE_STATE_PATH.unlink()
    return {"status": "disconnected"}


def export_calendar_file():
    preview = get_calendar_preview()
    ensure_exports_dir()
    CALENDAR_EXPORT_PATH.write_text(build_ics(preview), encoding="utf-8")
    return {
        "status": "exported",
        "path": str(CALENDAR_EXPORT_PATH),
        "event_count": preview["event_count"],
    }


def sync_google_calendar():
    preview = get_calendar_preview()
    ensure_exports_dir()
    payload_path = EXPORTS_DIR / "google_calendar_sync_payload.json"
    payload_path.write_text(json.dumps(preview, indent=2), encoding="utf-8")

    result = sync_events_to_google_calendar(preview)
    result["payload_path"] = str(payload_path)
    return result


def get_adapter_state():
    return {
        "crm": "DriveCentric",
        "status": "planned",
        "notes": [
            "DriveCentric is now the priority CRM integration target for Session 9.",
            "Toyota OS should normalize DriveCentric lead payloads into canonical leads, tasks, activities, and approval-queue drafts.",
            "Exact field contracts can be tightened once a real DriveCentric export or webhook sample is captured."
        ],
        "sample_mapping": {
            "customer.firstName": "first_name",
            "customer.lastName": "last_name",
            "customer.cellPhone": "phone",
            "customer.email": "email",
            "lead.source": "source",
            "vehicle.yearMakeModel": "vehicle_interest",
            "lead.id": "source_record_id",
            "notes.latestComment": "notes_raw"
        }
    }


def update_queue_item(queue_id: str, action: str, body: dict):
    safe_id = sql_string(queue_id)
    current = get_queue_item(queue_id)
    if not current:
        raise ValueError("Queue item not found")

    if action == "approve":
        sql = f"""
        WITH updated AS (
        UPDATE approval_queue
        SET approval_status = 'APPROVED',
            approved_at = COALESCE(approved_at, NOW()),
            safety_check_status = CASE WHEN safety_check_status = 'PASSED' THEN safety_check_status ELSE 'NOT_RUN' END,
            updated_at = NOW()
        WHERE id = '{safe_id}'::uuid
        RETURNING id, approval_status, approved_at
        )
        SELECT row_to_json(updated)::text FROM updated;
        """
    elif action == "replay":
        sql = f"""
        SELECT row_to_json(t)::text
        FROM (
          SELECT id, approval_status, approved_at
          FROM approval_queue
          WHERE id = '{safe_id}'::uuid
          LIMIT 1
        ) t;
        """
    elif action == "hold":
        if current.get("sent_at"):
            raise ValueError("Cannot hold a message that has already been sent")
        sql = f"""
        WITH updated AS (
        UPDATE approval_queue
        SET approval_status = 'PENDING',
            review_notes = 'Held from UI',
            safety_check_status = 'NOT_RUN',
            safety_block_reason = NULL,
            updated_at = NOW()
        WHERE id = '{safe_id}'::uuid
        RETURNING id, approval_status, review_notes
        )
        SELECT row_to_json(updated)::text FROM updated;
        """
    elif action == "edit":
        if current.get("sent_at"):
            raise ValueError("Cannot edit a message that has already been sent")
        message = sql_string(body.get("message", ""))
        sql = f"""
        WITH updated AS (
        UPDATE approval_queue
        SET edited_message_body = '{message}',
            safety_check_status = 'NOT_RUN',
            safety_block_reason = NULL,
            updated_at = NOW()
        WHERE id = '{safe_id}'::uuid
        RETURNING id, approval_status, COALESCE(edited_message_body, original_message_body) AS message_body
        )
        SELECT row_to_json(updated)::text FROM updated;
        """
    else:
        raise ValueError("Unsupported queue action")
    result = fetch_json(sql)
    if action in {"approve", "replay"} and result and result.get("id"):
        if current.get("sent_at"):
            result["downstream"] = {"status": "already_sent", "approval_queue_id": result["id"]}
            return result
        if APPROVAL_MODE == "n8n":
            try:
                result["downstream"] = send_to_safety_control(result["id"])
            except Exception as exc:
                if APPROVAL_FALLBACK_MODE == "local":
                    result["downstream"] = dispatch_approved_queue_item(result["id"], webhook_error=str(exc))
                else:
                    log_workflow_error(
                        "ui_queue_actions",
                        "Failed to trigger toyota_message_safety_control",
                        {
                            "approval_queue_id": result["id"],
                            "action": action,
                            "error": str(exc),
                        },
                    )
                    result["downstream"] = {
                        "mode": "n8n",
                        "status": "trigger_failed",
                        "approval_queue_id": result["id"],
                        "error": str(exc),
                    }
        else:
            result["downstream"] = dispatch_approved_queue_item(result["id"], webhook_error="ui_local_mode")
    return result


def build_drivecentric_payload(body: dict):
    customer = body.get("customer", {})
    lead = body.get("lead", {})
    vehicle = body.get("vehicle", {})
    notes = body.get("notes", {})
    first_name = customer.get("firstName", "").strip()
    last_name = customer.get("lastName", "").strip()
    full_name = " ".join(part for part in [first_name, last_name] if part).strip()
    return {
        "full_name": full_name,
        "first_name": first_name,
        "last_name": last_name,
        "phone": customer.get("cellPhone") or customer.get("phone") or "",
        "email": customer.get("email", ""),
        "source": lead.get("source", "DriveCentric"),
        "source_system": "DriveCentric",
        "source_record_id": lead.get("id", ""),
        "vehicle_interest": vehicle.get("yearMakeModel", ""),
        "notes_raw": notes.get("latestComment", ""),
        "raw_payload": body,
    }


def build_manual_email_payload(body: dict):
    full_name = body.get("full_name", "").strip()
    email = body.get("email", "").strip()
    subject = body.get("subject", "").strip() or "Toyota follow-up"
    message = body.get("message", "").strip()
    return {
        "full_name": full_name,
        "email": email,
        "final_message_body": message,
        "draft_purpose": body.get("draft_purpose", "manual_email"),
        "vehicle_interest": body.get("vehicle_interest", ""),
        "message_type": "email",
        "subject": subject,
    }


def send_to_toyota_intake(payload: dict):
    request = Request(
        INTAKE_URL,
        data=json.dumps(payload).encode("utf-8"),
        headers={"Content-Type": "application/json"},
        method="POST",
    )
    with urlopen(request, timeout=15) as response:
        body = response.read().decode("utf-8")
        return {
            "status": response.status,
            "body": json.loads(body) if body else {},
            "target": INTAKE_URL,
        }


def send_manual_resend_email(body: dict):
    item = build_manual_email_payload(body)
    delivery = send_email_via_resend(item)
    return {"status": "sent", "delivery": delivery}


def send_to_safety_control(approval_queue_id: str):
    request = Request(
        SAFETY_CONTROL_URL,
        data=json.dumps({"approval_queue_id": approval_queue_id}).encode("utf-8"),
        headers={"Content-Type": "application/json"},
        method="POST",
    )
    with urlopen(request, timeout=30) as response:
        body = response.read().decode("utf-8")
        return {
            "status": response.status,
            "body": json.loads(body) if body else {},
            "target": SAFETY_CONTROL_URL,
        }


def dispatch_via_safety_control(queue_id: str):
    try:
        result = dispatch_approved_queue_item(queue_id, dispatch_run_id="n8n_safety_control")
    except Exception as exc:
        log_workflow_error(
            "toyota_message_safety_control",
            "Internal dispatch failed",
            {
                "approval_queue_id": queue_id,
                "error": str(exc),
            },
        )
        return {
            "mode": "n8n-safety-control",
            "status": "error",
            "approval_queue_id": queue_id,
            "error": str(exc),
        }
    return result


def parse_dt(value: str | None):
    if not value:
        return None
    return datetime.fromisoformat(value.replace("Z", "+00:00"))


def compute_message_hash(lead_id: str, queue_id: str, body: str) -> str:
    bucket = datetime.now(timezone.utc).strftime("%Y-%m-%dT%H")
    return sha256(f"{lead_id}|{queue_id}|{body}|{bucket}".encode("utf-8")).hexdigest()


def get_dispatch_context(queue_id: str):
    safe_id = sql_string(queue_id)
    sql = f"""
    SELECT row_to_json(t)::text
    FROM (
      SELECT
        q.id AS approval_queue_id,
        q.lead_id,
        q.source_workflow,
        q.message_type,
        q.draft_purpose,
        q.approval_status,
        q.active_reply,
        q.scheduled_send_after,
        q.safety_check_status,
        q.safety_block_reason,
        q.message_hash,
        q.sent_at,
        COALESCE(q.edited_message_body, q.original_message_body) AS final_message_body,
        l.full_name,
        l.phone,
        l.email,
        l.vehicle_interest,
        l.status,
        l.do_not_contact,
        l.contact_opt_in,
        l.last_outbound_at,
        l.last_message_hash
      FROM approval_queue q
      JOIN leads l ON l.id = q.lead_id
      WHERE q.id = '{safe_id}'::uuid
      LIMIT 1
    ) t;
    """
    return fetch_json(sql)


def log_workflow_error(workflow_name: str, error_message: str, payload: dict):
    safe_workflow = sql_string(workflow_name)
    safe_error = sql_string(error_message)
    safe_payload = sql_string(json.dumps(payload))
    run_sql(
        f"""
        INSERT INTO workflow_errors (workflow_name, error_message, payload)
        VALUES ('{safe_workflow}', '{safe_error}', '{safe_payload}'::jsonb);
        """
    )


def dispatch_approved_queue_item(
    queue_id: str,
    webhook_error: str | None = None,
    dispatch_run_id: str = "ui_server_local_dispatch",
):
    item = get_dispatch_context(queue_id)
    if not item:
        raise RuntimeError("Approval queue row not found for dispatch")

    dispatch_mode = "n8n-safety-control" if dispatch_run_id == "n8n_safety_control" else "local-dispatch"

    if item.get("approval_status") != "APPROVED":
        return {
            "mode": dispatch_mode,
            "status": "skipped",
            "reason": "queue_not_approved",
            "approval_queue_id": queue_id,
            "webhook_error": webhook_error,
        }

    if item.get("sent_at"):
        return {
            "mode": dispatch_mode,
            "status": "already_sent",
            "approval_queue_id": queue_id,
            "webhook_error": webhook_error,
        }

    final_message_body = item.get("final_message_body") or ""
    provider_delivery = None
    message_hash = compute_message_hash(item["lead_id"], item["approval_queue_id"], final_message_body)
    now = datetime.now(timezone.utc)
    last_outbound_at = parse_dt(item.get("last_outbound_at"))
    scheduled_send_after = parse_dt(item.get("scheduled_send_after"))
    active_reply = bool(item.get("active_reply"))
    block_reason = None

    if scheduled_send_after and now < scheduled_send_after:
        block_reason = f"Scheduled send gate: do not send before {scheduled_send_after.isoformat()}"
    elif item.get("do_not_contact"):
        block_reason = "Lead marked do_not_contact"
    elif item.get("contact_opt_in") is False:
        block_reason = "Lead has not opted in for contact"
    elif (item.get("message_type") or "").lower() == "email" and not resend_configured():
        block_reason = "Resend is not configured for outbound email"
    elif item.get("last_message_hash") and item["last_message_hash"] == message_hash:
        block_reason = "Duplicate message detected for current send window"
    elif last_outbound_at:
        delta_minutes = (now - last_outbound_at).total_seconds() / 60
        if active_reply and delta_minutes < 20:
            block_reason = f"Active reply cooldown: only {round(delta_minutes)} minutes since last outbound"
        elif not active_reply and delta_minutes < 24 * 60:
            block_reason = f"Follow-up cooldown: only {round(delta_minutes / 60)} hours since last outbound"

    safe_queue_id = sql_string(item["approval_queue_id"])
    safe_lead_id = sql_string(item["lead_id"])
    safe_body = sql_string(final_message_body)
    safe_hash = sql_string(message_hash)

    if block_reason:
        safe_reason = sql_string(block_reason)
        run_sql(
            f"""
            UPDATE approval_queue
            SET safety_check_status = 'BLOCKED',
                safety_block_reason = '{safe_reason}',
                blocked_at = NOW(),
                updated_at = NOW()
            WHERE id = '{safe_queue_id}'::uuid;

            INSERT INTO lead_activities (lead_id, activity_type, channel, direction, content, outcome, workflow_run_id)
            VALUES (
                '{safe_lead_id}'::uuid,
                'message_blocked',
                '{sql_string(item.get("message_type") or "sms")}',
                'OUTBOUND',
                '{safe_body}',
                '{safe_reason}',
                '{sql_string(dispatch_run_id)}'
            );
            """
        )
        log_workflow_error(
            "toyota_message_safety_control",
            block_reason,
            {
                "approval_queue_id": item["approval_queue_id"],
                "lead_id": item["lead_id"],
                "webhook_error": webhook_error,
            },
        )
        return {
            "mode": dispatch_mode,
            "status": "blocked",
            "approval_queue_id": item["approval_queue_id"],
            "reason": block_reason,
            "webhook_error": webhook_error,
        }

    if (item.get("message_type") or "").lower() == "email":
        provider_delivery = send_email_via_resend(item)

    run_sql(
        f"""
        UPDATE leads
        SET last_outbound_at = NOW(),
            last_message_hash = '{safe_hash}',
            message_sent = {sql_bool(True)},
            updated_at = NOW()
        WHERE id = '{safe_lead_id}'::uuid;

        UPDATE approval_queue
        SET safety_check_status = 'PASSED',
            safety_block_reason = NULL,
            message_hash = '{safe_hash}',
            sent_at = NOW(),
            updated_at = NOW()
        WHERE id = '{safe_queue_id}'::uuid;

        INSERT INTO lead_activities (lead_id, activity_type, channel, direction, content, outcome, workflow_run_id)
        VALUES (
            '{safe_lead_id}'::uuid,
            'message_sent',
            '{sql_string(item.get("message_type") or "sms")}',
            'OUTBOUND',
            '{safe_body}',
            '{sql_string(json.dumps(provider_delivery) if provider_delivery else "SENT_PLACEHOLDER")}',
            '{sql_string(dispatch_run_id)}'
        );
        """
    )
    return {
        "mode": dispatch_mode,
        "status": "sent",
        "approval_queue_id": item["approval_queue_id"],
        "message_hash": message_hash,
        "delivery": provider_delivery,
        "webhook_error": webhook_error,
    }


class ToyotaUIHandler(SimpleHTTPRequestHandler):
    def __init__(self, *args, **kwargs):
        super().__init__(*args, directory=str(ROOT), **kwargs)

    def end_json(self, payload, status=HTTPStatus.OK):
        blob = json.dumps(payload).encode("utf-8")
        self.send_response(status)
        self.send_header("Content-Type", "application/json; charset=utf-8")
        self.send_header("Content-Length", str(len(blob)))
        self.end_headers()
        self.wfile.write(blob)

    def end_file(self, path: Path, content_type: str):
        blob = path.read_bytes()
        self.send_response(HTTPStatus.OK)
        self.send_header("Content-Type", content_type)
        self.send_header("Content-Length", str(len(blob)))
        self.end_headers()
        self.wfile.write(blob)

    def end_html(self, html: str, status=HTTPStatus.OK):
        blob = html.encode("utf-8")
        self.send_response(status)
        self.send_header("Content-Type", "text/html; charset=utf-8")
        self.send_header("Content-Length", str(len(blob)))
        self.end_headers()
        self.wfile.write(blob)

    def end_redirect(self, location: str):
        self.send_response(HTTPStatus.FOUND)
        self.send_header("Location", location)
        self.end_headers()

    def read_json_body(self):
        length = int(self.headers.get("Content-Length", "0"))
        if length == 0:
            return {}
        return json.loads(self.rfile.read(length).decode("utf-8"))

    def do_GET(self):
        parsed = urlparse(self.path)
        if parsed.path == "/auth/google-calendar/start":
            try:
                return self.end_redirect(build_google_auth_url())
            except Exception as exc:
                message = (
                    "<html><body style=\"font-family:Arial,sans-serif;padding:24px;line-height:1.5\">"
                    "<h2>Google Calendar Setup Needed</h2>"
                    f"<p>{str(exc)}</p>"
                    "<p>Add <code>GOOGLE_CLIENT_ID</code> and <code>GOOGLE_CLIENT_SECRET</code> to "
                    "<code>C:\\toyota-os\\.env</code>, then restart the UI server and try again.</p>"
                    f"<p>Authorized redirect URI: <code>{GOOGLE_REDIRECT_URI}</code></p>"
                    "<p>You also need the Google Calendar API enabled in the same Google Cloud project.</p>"
                    "</body></html>"
                )
                return self.end_html(message, status=HTTPStatus.BAD_REQUEST)
        if parsed.path == "/oauth/google-calendar/callback":
            params = parse_qs(parsed.query)
            if "error" in params:
                error_value = params["error"][0]
                return self.end_html(
                    f"<html><body><script>window.location='/#daily-command';</script><p>Google Calendar connection failed: {error_value}</p></body></html>",
                    status=HTTPStatus.BAD_REQUEST,
                )
            code = (params.get("code") or [""])[0]
            state = (params.get("state") or [""])[0]
            if not validate_google_oauth_state(state):
                return self.end_html(
                    "<html><body><p>Invalid Google OAuth state. Please retry the connection flow.</p></body></html>",
                    status=HTTPStatus.BAD_REQUEST,
                )
            tokens = exchange_google_code(code)
            save_google_tokens(tokens)
            choose_default_google_calendar()
            return self.end_html(
                "<html><body><script>window.location='/#daily-command';</script><p>Google Calendar connected. You can close this tab.</p></body></html>"
            )
        if parsed.path == "/api/mission-control":
            return self.end_json(get_mission_control())
        if parsed.path == "/api/leads":
            return self.end_json(get_leads())
        if parsed.path.startswith("/api/leads/"):
            lead_id = parsed.path.split("/api/leads/", 1)[1]
            return self.end_json(get_lead_detail(lead_id))
        if parsed.path == "/api/queue":
            return self.end_json(get_queue())
        if parsed.path == "/api/ops/queue-review":
            return self.end_json(get_queue_review())
        if parsed.path == "/api/ops/workflow-errors":
            params = parse_qs(parsed.query)
            limit = (params.get("limit") or ["100"])[0]
            return self.end_json(get_workflow_errors(limit))
        if parsed.path == "/api/schedule":
            return self.end_json(get_schedule())
        if parsed.path == "/api/integrations/status":
            return self.end_json(build_integrations_status())
        if parsed.path == "/api/calendar/preview":
            return self.end_json(get_calendar_preview())
        if parsed.path == "/api/engine/examples":
            return self.end_json(
                {
                    "examples": [
                        "what's on my agenda for today?",
                        "who do i have to call today?",
                    "what does my day look like?",
                    "who should i focus on first?",
                    "what is waiting for approval?",
                    "do i have any appointments this afternoon?",
                    "what changed since this morning?",
                    "who has gone cold?",
                    "draft a follow-up for my top leads",
                    "open Mia Carter",
                    "show only blocked approvals",
                    "turn draft 1 into an approval-queue message",
                    "approve draft 1",
                    "hold draft 1",
                    "edit draft 1 to sound softer",
                    "replay blocked item 1",
                    "sync my calendar now",
                    "who is most likely to buy today?",
                    "give me my San Rafael morning briefing",
                    "text my top 3 once approved",
                    "show me everyone I have not touched in Marin this week",
                    "what changed since my last check-in?",
                    "who no-showed me this week?",
                    "build me a 2-hour power block",
                    "build me an 8-hour workday",
                    "build me a 90-minute appointment-set block",
                    "build me a 4-hour call block for Marin internet leads",
                    "I'm taking an hour break for lunch, tell me where to pick up when I get back",
                    "I'm back",
                    ]
                }
            )
        if parsed.path == "/api/calendar/google-status":
            return self.end_json(build_google_status())
        if parsed.path == "/api/calendar/google-calendars":
            return self.end_json(list_google_calendars())
        if parsed.path == "/api/email/status":
            return self.end_json(build_resend_status())
        if parsed.path == "/api/catalog/vehicles":
            return self.end_json(get_vehicle_catalog())
        if parsed.path == "/api/calendar/export.ics":
            if not CALENDAR_EXPORT_PATH.exists():
                export_calendar_file()
            return self.end_file(CALENDAR_EXPORT_PATH, "text/calendar; charset=utf-8")
        if parsed.path == "/api/adapters/drivecentric":
            return self.end_json(get_adapter_state())
        if parsed.path == "/":
            self.path = "/index.html"
        return super().do_GET()

    def do_POST(self):
        parsed = urlparse(self.path)
        try:
            body = self.read_json_body()
            if parsed.path.startswith("/api/queue/"):
                queue_id, action = parsed.path.split("/api/queue/", 1)[1].split("/", 1)
                return self.end_json(update_queue_item(queue_id, action, body))
            if parsed.path.startswith("/api/ops/queue-repair/"):
                queue_id, action = parsed.path.split("/api/ops/queue-repair/", 1)[1].split("/", 1)
                return self.end_json(repair_queue_item(queue_id, action))
            if parsed.path == "/api/internal/dispatch-approved":
                queue_id = (body.get("approval_queue_id") or "").strip()
                if not queue_id:
                    raise ValueError("approval_queue_id is required")
                return self.end_json(dispatch_via_safety_control(queue_id))
            if parsed.path.startswith("/api/leads/") and parsed.path.endswith("/email-draft"):
                lead_id = parsed.path.split("/api/leads/", 1)[1].rsplit("/email-draft", 1)[0]
                return self.end_json(create_email_draft(lead_id, body))
            if parsed.path.startswith("/api/leads/") and parsed.path.endswith("/backend-profile"):
                lead_id = parsed.path.split("/api/leads/", 1)[1].rsplit("/backend-profile", 1)[0]
                return self.end_json(update_backend_profile(lead_id, body))
            if parsed.path.startswith("/api/leads/") and parsed.path.endswith("/routeone-status"):
                lead_id = parsed.path.split("/api/leads/", 1)[1].rsplit("/routeone-status", 1)[0]
                return self.end_json(update_routeone_status(lead_id, body))
            if parsed.path.startswith("/api/leads/") and parsed.path.endswith("/deal-jacket"):
                lead_id = parsed.path.split("/api/leads/", 1)[1].rsplit("/deal-jacket", 1)[0]
                return self.end_json(update_deal_jacket(lead_id, body))
            if parsed.path.startswith("/api/leads/") and parsed.path.endswith("/vehicle-intelligence"):
                lead_id = parsed.path.split("/api/leads/", 1)[1].rsplit("/vehicle-intelligence", 1)[0]
                return self.end_json(update_vehicle_intelligence(lead_id))
            if parsed.path.startswith("/api/leads/") and parsed.path.endswith("/translate-latest-draft"):
                lead_id = parsed.path.split("/api/leads/", 1)[1].rsplit("/translate-latest-draft", 1)[0]
                return self.end_json(translate_latest_draft(lead_id, body))
            if parsed.path.startswith("/api/leads/") and parsed.path.endswith("/translate-latest-inbound"):
                lead_id = parsed.path.split("/api/leads/", 1)[1].rsplit("/translate-latest-inbound", 1)[0]
                return self.end_json(translate_latest_customer_message(lead_id, body))
            if parsed.path.startswith("/api/leads/") and parsed.path.endswith("/call-intelligence"):
                lead_id = parsed.path.split("/api/leads/", 1)[1].rsplit("/call-intelligence", 1)[0]
                return self.end_json(update_call_intelligence(lead_id, body))
            if parsed.path.startswith("/api/leads/") and parsed.path.endswith("/call-script-draft"):
                lead_id = parsed.path.split("/api/leads/", 1)[1].rsplit("/call-script-draft", 1)[0]
                return self.end_json(create_call_script_draft(lead_id, body))
            if parsed.path.startswith("/api/leads/") and parsed.path.endswith("/call-outcome"):
                lead_id = parsed.path.split("/api/leads/", 1)[1].rsplit("/call-outcome", 1)[0]
                return self.end_json(update_call_outcome(lead_id, body))
            if parsed.path.startswith("/api/leads/") and parsed.path.endswith("/vehicle-profile"):
                lead_id = parsed.path.split("/api/leads/", 1)[1].rsplit("/vehicle-profile", 1)[0]
                return self.end_json(update_vehicle_profile(lead_id, body))
            if parsed.path.startswith("/api/leads/") and parsed.path.endswith("/payment-profile"):
                lead_id = parsed.path.split("/api/leads/", 1)[1].rsplit("/payment-profile", 1)[0]
                return self.end_json(update_payment_profile(lead_id, body))
            if parsed.path.startswith("/api/leads/") and parsed.path.endswith("/language-profile"):
                lead_id = parsed.path.split("/api/leads/", 1)[1].rsplit("/language-profile", 1)[0]
                return self.end_json(update_language_profile(lead_id, body))
            if parsed.path.startswith("/api/leads/") and parsed.path.endswith("/deal-economics"):
                lead_id = parsed.path.split("/api/leads/", 1)[1].rsplit("/deal-economics", 1)[0]
                return self.end_json(update_deal_economics(lead_id, body))
            if parsed.path == "/api/payment/quote":
                return self.end_json({"status": "ok", "quote": calculate_payment_quote(body)})
            if parsed.path == "/api/payment/quick-quotes":
                return self.end_json(calculate_payment_matrix(body))
            if parsed.path == "/api/translate":
                return self.end_json(translate_text(body))
            if parsed.path == "/api/calendar/export":
                return self.end_json(export_calendar_file())
            if parsed.path == "/api/calendar/google-sync":
                return self.end_json(sync_google_calendar())
            if parsed.path == "/api/engine/query":
                return self.end_json(answer_engine_query(body.get("prompt", "")))
            if parsed.path == "/api/engine/action":
                return self.end_json(execute_engine_action(body))
            if parsed.path == "/api/calendar/google-select":
                calendar_id = body.get("calendar_id", "").strip()
                if not calendar_id:
                    raise ValueError("calendar_id is required")
                calendars = list_google_calendars()
                match = next((item for item in calendars if item.get("id") == calendar_id), None)
                if not match:
                    raise ValueError("Selected calendar was not found")
                config = get_google_calendar_config()
                config["calendar_id"] = calendar_id
                config["calendar_summary"] = match.get("summary", calendar_id)
                save_google_calendar_config(config)
                return self.end_json({"status": "selected", "calendar_id": calendar_id, "calendar_summary": config["calendar_summary"]})
            if parsed.path == "/api/calendar/google-disconnect":
                return self.end_json(disconnect_google_calendar())
            if parsed.path == "/api/email/send-test":
                return self.end_json(send_manual_resend_email(body))
            if parsed.path == "/api/adapters/drivecentric/preview":
                return self.end_json({"mapped": build_drivecentric_payload(body)})
            if parsed.path == "/api/adapters/drivecentric/intake":
                mapped = build_drivecentric_payload(body)
                delivery = send_to_toyota_intake(mapped)
                return self.end_json({"mapped": mapped, "delivery": delivery})
        except Exception as exc:
            return self.end_json({"error": str(exc)}, status=HTTPStatus.BAD_REQUEST)
        return self.end_json({"error": "Not found"}, status=HTTPStatus.NOT_FOUND)


if __name__ == "__main__":
    ensure_finance_schema()
    server = ThreadingHTTPServer((HOST, PORT), ToyotaUIHandler)
    local_ipv4 = detect_local_ipv4()
    print(f"Toyota OS UI server running at http://127.0.0.1:{PORT}")
    if HOST == "0.0.0.0":
        print(f"Toyota OS phone/LAN URL: http://{local_ipv4}:{PORT}")
    elif HOST not in {"127.0.0.1", "localhost"}:
        print(f"Toyota OS network URL: http://{HOST}:{PORT}")
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        pass
    finally:
        server.server_close()
