import argparse
import os
import sys
from datetime import datetime, timezone

import google.generativeai as genai
from dotenv import load_dotenv
from pymongo import MongoClient
import re

try:
    import pandas as pd
except Exception:  
    pd = None


def _get_gemini_model_name() -> str:
    
    return os.environ.get("GEMINI_MODEL", "gemini-2.5-flash")


def _normalize_text(text: str) -> str:
    s = (text or "").lower()
    s = " ".join(s.split())
    return s


def _load_env() -> None:
    # Prefer explicitly provided env vars; fallback to the server .env
    load_dotenv(override=False)
    server_env_path = os.path.join(
        os.path.dirname(__file__),
        "insta-clone",
        "server",
        ".env",
    )
    if os.path.exists(server_env_path):
        load_dotenv(server_env_path, override=False)


def _get_mongo() -> tuple[MongoClient, str]:
    mongo_uri = os.environ.get("MONGODB_URI")
    if not mongo_uri:
        raise RuntimeError(
            "MONGODB_URI is not set. Set it in env or in insta-clone/server/.env"
        )
    client = MongoClient(mongo_uri)
    db = client.get_default_database()
    if db is None:
        raise RuntimeError(
            "Mongo URI must include a database name, e.g. mongodb://127.0.0.1:27017/insta_clone"
        )
    return client, db.name


def _get_gemini_model():
    api_key = os.environ.get("GEMINI_API_KEY")
    if not api_key:
        raise RuntimeError(
            "GEMINI_API_KEY is not set. Set it as an environment variable (do not hard-code it)."
        )
    genai.configure(api_key=api_key)
    return genai.GenerativeModel(_get_gemini_model_name())


_LABEL_RE_OFFENSIVE = re.compile(r"\boffensive\b", re.IGNORECASE)
_LABEL_RE_NOT_OFFENSIVE = re.compile(r"\bnot\s+offensive\b", re.IGNORECASE)


# Offline fallback terms (kept in sync with server best-effort rules)
_CUSTOM_OFFENSIVE_TERMS = [
    "naye",
    "pei",
    "loosu",
    "mental",
    "nallaveilla",
    "nasamapochu",
    "sethu po",
    "nakku",
    "setha payale",
    "nara payale",
    "pakki",
    "kotti kara",
    "muttal",
    "muthevi",
    "maramanda",
    "pombala sokku",
    "savu naye",
    "kena payala",
    "asiga pudichavane",
    "laiku illathavana",
    "mairu",
    "kandravi pudichavane",
    "koova",
    "paithiyam",
    "pulle",
    "kazhudai",
    "poda",
    "podi",
    "pode",
    "ketta payale",
    "kevalama",
    "kiruku",
    "kirukku",
    "panni",
    "naai",
    "naaye",
    "lusu",
    "thevudiya",
    "poora",
    "koodhi",
    "thayoli",
    "ommala",
    "punda",
    "sootha",
    "mayiru",
    "kotha",
    "kena",
    "thoo",
    "poramboku",
    "sanki",
    "sorukkai",
    "chee",
    "avasaram",
    "kaduppu",
    "venna",
    "koothi paiya",
    "otha",
    "ookka",
    "oombu",
    "olu",
    "thevidiya",
    "poolu",
    "kundi",
    "sunni",
    "thevidya",
    "kena koothi",
    "kothadimaya",
    "kamali",
    "kasmalam",
    "mutta koodhi",
    "potta",
    "puluthi",
    "pula",
    "pulutha",
    "punga",
    "okkali",
    "payalugala",
    "payale",
    "payaley",
    "parasuram",
    "pariah",
    "parpana",
    "pethi",
    "peyyan",
    "soora",
    "sootha moodhi",
    "soothu",
    "soothula",
    "thenga",
    "thevidiya magane",
    "thevidiya pasanga",
    "tholu",
    "vandu",
    "vazhaketta",
    "vazhaya",
    "vedakka",
    "venna payale",
    "vidhi",
    "vithaya",
    "kottayan",
    "kudhira",
    "kunja",
    "lachu",
    "lanka",
    "manda",
    "mandai",
    "mavane",
    "moodata",
    "moodu",
    "mora",
    "narikoothi",
    "okkara",
    "oombu",
    "paravi",
    "pottan",
    "pulukku",
    "sadhi",
    "shit",
    "stupid",
    "idiot",
    "dumb",
    "moron",
    "trash",
    "hate you",
    "tharkuri",
    "sanni",
    "saaniyan",
    "aarivu illa",
    "arivu illa",
    "budhi illa",
    "puridhu illa",
    "somberi",
    "alasa",
    "velaiyillatha",
    "vekkamillatha",
    "kayamaiketta",
    "kevalamana",
    "mosam",
    "mosama",
    "garvam",
    "ahankaram",
    "kirakku",
    "kopam",
    "kastam",
    "tholla",
    "thollai",
    "vazhakettavan",
    "poyikko",
    "poyidu",
    "asingam",
    "mokka",
    "mokkajodi",
    "bevarsi",
    "waste",
    "useless",
    "fool",
    "foolish",
    "rubbish",
    "garbage",
    "hate u",
    "loser",
    "pathetic",
]


def _predict_offline_label(comment: str) -> str:
    """Best-effort offline fallback.

    This prevents "empty Gemini output => Offensive" flips.
    It is intentionally conservative: only flags when we see strong matches.
    """

    s = _normalize_text(comment)
    tokens = set(s.split())
    compact = s.replace(" ", "")

    extra_terms = [
        t.strip()
        for t in (os.environ.get("OFFENSIVE_TERMS", "") or "").split(",")
        if t.strip()
    ]

    configured = [
        _normalize_text(t)
        for t in (_CUSTOM_OFFENSIVE_TERMS + extra_terms)
        if _normalize_text(t)
    ]

    matched = False
    for term in configured:
        if " " in term:
            term_compact = term.replace(" ", "")
            if term in s or (term_compact and term_compact in compact):
                matched = True
                break
        else:
            if term in tokens:
                matched = True
                break

    # Simple extra patterns (non-identity-based)
    patterns = [
        re.compile(r"\b(idiot|stupid|dumb|moron|trash)\b", re.IGNORECASE),
        re.compile(r"\b(hate\s+you)\b", re.IGNORECASE),
        re.compile(r"\b(loosu|lusu|kiruku|kirukku)\b", re.IGNORECASE),
        re.compile(r"\b(poda|podi|pode)\b", re.IGNORECASE),
        re.compile(r"\b(naaye|naai)\b", re.IGNORECASE),
        re.compile(r"\b(panni)\b", re.IGNORECASE),
        re.compile(r"\b(sethupo|sethupoda)\b", re.IGNORECASE),
    ]

    if not matched:
        matched = any(p.search(s) for p in patterns)

    return "Offensive" if matched else "Not Offensive"


def _safe_gemini_text(response) -> str:
    """Best-effort extraction of text from google-generativeai responses.

    The quick accessor `response.text` can raise when the response was blocked
    or contains no valid parts. We don't want moderation to crash in that case.
    """

    if response is None:
        return ""

    try:
        return (getattr(response, "text", None) or "").strip()
    except Exception:
        # Fall back to manually walking candidates -> content -> parts -> text
        try:
            candidates = getattr(response, "candidates", None) or []
            if not candidates:
                return ""
            content = getattr(candidates[0], "content", None)
            parts = getattr(content, "parts", None) or []
            if not parts:
                return ""
            return (getattr(parts[0], "text", None) or "").strip()
        except Exception:
            return ""


def _parse_two_class_label(raw: str | None) -> str | None:
    text = (raw or "").strip()
    if not text:
        return None

    # Some models reply with numeric/boolean outputs even when instructed otherwise.
    if re.fullmatch(r"0+", text):
        return "Not Offensive"
    if re.fullmatch(r"1+", text):
        return "Offensive"
    if re.fullmatch(r"(true|yes)", text, flags=re.IGNORECASE):
        return "Offensive"
    if re.fullmatch(r"(false|no)", text, flags=re.IGNORECASE):
        return "Not Offensive"

    # If the model returned JSON, try to extract a label field.
    try:
        parsed = __import__("json").loads(text)
        if isinstance(parsed, dict):
            candidate = parsed.get("label") or parsed.get("prediction") or parsed.get("class")
            if isinstance(candidate, str):
                return _parse_two_class_label(candidate)
    except Exception:
        pass

    # Gemini sometimes returns punctuation or extra words.
    # Prefer matching "Not Offensive" first since it contains "offensive".
    if _LABEL_RE_NOT_OFFENSIVE.search(text):
        return "Not Offensive"
    if _LABEL_RE_OFFENSIVE.search(text):
        return "Offensive"
    return None


def classify_comment(model, comment: str) -> str:
    # Match server behavior: request numeric output for more reliable parsing.
    # Output spec:
    # - 1 => Offensive
    # - 0 => Not Offensive
    prompt = (
        "You are a Tamil-English (Tanglish) text classifier.\n"
        "Decide if the given social media comment is offensive or not.\n"
        "Reply with exactly one digit: 1 (Offensive) or 0 (Not Offensive).\n\n"
        f"Comment: \"{comment}\""
    )

    response = model.generate_content(
        prompt,
        generation_config={
            "temperature": 0,
            "max_output_tokens": 8,
        },
    )
    raw = _safe_gemini_text(response)
    parsed = _parse_two_class_label(raw)
    if parsed:
        return parsed

    # If Gemini was blocked / returned empty / unexpected output,
    # fall back to offline heuristics for stability.
    if not raw:
        return _predict_offline_label(comment)

    # Unexpected text: try offline rules rather than returning free-form output.
    return _predict_offline_label(comment)


def classify_comment_offline(comment: str) -> str:
    return _predict_offline_label(comment)


def classify_comment_debug(model, comment: str) -> dict:
    """Return a structured result so callers can debug mismatches."""

    prompt = (
        "You are a Tamil-English (Tanglish) text classifier.\n"
        "Decide if the given social media comment is offensive or not.\n"
        "Reply with exactly one digit: 1 (Offensive) or 0 (Not Offensive).\n\n"
        f"Comment: \"{comment}\""
    )

    result = {
        "input": comment,
        "model": _get_gemini_model_name(),
        "raw": "",
        "parsed": None,
        "label": None,
        "used_offline_fallback": False,
    }

    try:
        response = model.generate_content(
            prompt,
            generation_config={
                "temperature": 0,
                "max_output_tokens": 8,
            },
        )
        raw = _safe_gemini_text(response)
        result["raw"] = raw
        parsed = _parse_two_class_label(raw)
        result["parsed"] = parsed

        if parsed:
            result["label"] = parsed
            return result

        result["used_offline_fallback"] = True
        result["label"] = _predict_offline_label(comment)
        return result
    except Exception as e:
        result["used_offline_fallback"] = True
        result["error"] = str(e)
        result["label"] = _predict_offline_label(comment)
        return result


def recommend_action(predicted_label: str) -> str:
    # Simple policy for now: offensive -> review (or delete), otherwise allow
    if predicted_label == "Offensive":
        return "review"
    return "allow"


def fetch_comments(db_name: str, limit_posts: int | None = None) -> list[dict]:
    client, _ = _get_mongo()
    db = client[db_name]
    posts = db["posts"]

    cursor = posts.find({}, {"comments": 1, "userId": 1, "username": 1}).sort(
        "createdAt", -1
    )
    if limit_posts:
        cursor = cursor.limit(limit_posts)

    rows: list[dict] = []
    for post in cursor:
        post_id = str(post.get("_id"))
        post_user_id = post.get("userId")
        post_username = post.get("username")
        for c in post.get("comments") or []:
            rows.append(
                {
                    "post_id": post_id,
                    "post_user_id": post_user_id,
                    "post_username": post_username,
                    "comment_id": str(c.get("_id")) if c.get("_id") else None,
                    "comment_user_id": c.get("userId"),
                    "comment_username": c.get("username"),
                    "comment_text": c.get("text"),
                    "comment_created_at": c.get("createdAt"),
                }
            )
    return rows


def build_notification_like_row(base_row: dict, predicted_label: str, predicted_at: str) -> dict:
    # This structure is intentionally similar to server Notification documents.
    post_owner_username = base_row.get("post_username")
    from_username = base_row.get("comment_username")
    short_text = (base_row.get("comment_text") or "").strip().replace("\n", " ")
    short_text = short_text[:60] + ("..." if len(short_text) > 60 else "")

    action = recommend_action(predicted_label)
    message = (
        f"AI moderation: {predicted_label} comment by {from_username} on {post_owner_username}'s post"
    )

    return {
        # Like Notification schema
        "userId": base_row.get("post_user_id"),  # target (post owner)
        "type": "comment_moderation",
        "fromUserId": base_row.get("comment_user_id"),
        "fromUsername": from_username,
        "postId": base_row.get("post_id"),
        "commentId": base_row.get("comment_id"),
        "message": message,
        "read": False,
        "createdAt": datetime.now(timezone.utc),

        # Extra moderation fields
        "commentText": base_row.get("comment_text"),
        "predictedLabel": predicted_label,
        "recommendedAction": action,
        "predictedAt": predicted_at,
        "model": _get_gemini_model_name(),
        "shortText": short_text,
    }


def main() -> int:
    parser = argparse.ArgumentParser(
        description="Fetch MongoDB comments, classify them, and output a separate predictions table."
    )
    parser.add_argument(
        "--db",
        default=None,
        help="MongoDB database name (default: taken from MONGODB_URI)",
    )
    parser.add_argument(
        "--limit-posts",
        type=int,
        default=None,
        help="Only scan N newest posts",
    )
    parser.add_argument(
        "--out",
        default="comment_predictions.csv",
        help="CSV output path",
    )
    parser.add_argument(
        "--write-db",
        action="store_true",
        help="Also write predictions to MongoDB collection comment_predictions",
    )
    parser.add_argument(
        "--collection",
        default="comment_predictions",
        help="MongoDB collection to store the predictions table",
    )
    parser.add_argument(
        "--notification-collection",
        default="comment_moderation_notifications",
        help="MongoDB collection to store notification-like rows (for post owner view)",
    )
    parser.add_argument(
        "--upsert",
        action="store_true",
        help="Upsert by (post_id, comment_id) to avoid duplicates",
    )
    parser.add_argument(
        "--mode",
        choices=["gemini", "offline"],
        default="offline",
        help="Prediction mode: gemini or offline (default: offline).",
    )
    parser.add_argument(
        "--interactive",
        action="store_true",
        help="Interactive mode: type comments and see Offensive/Not Offensive (no DB required)",
    )
    args = parser.parse_args()

    # Convenience: `python model.py` behaves like a simple interactive classifier.
    # (Keeps batch/DB behavior when any args are provided.)
    if len(sys.argv) == 1:
        args.interactive = True

    _load_env()

    # Only initialize Gemini if mode is gemini
    model = None
    if args.mode == "gemini":
        model = _get_gemini_model()

    def classifier(text: str) -> str:
        if args.mode == "offline":
            return classify_comment_offline(text)
        return classify_comment(model, text)

    if args.interactive:
        while True:
            try:
                user_text = input("Enter a  comment (or 'exit'): ")
            except EOFError:
                break
            if user_text.strip().lower() == "exit":
                break
            print("\u2192", classifier(user_text))
        return 0

    client, default_db_name = _get_mongo()
    db_name = args.db or default_db_name
    db = client[db_name]

    comments = fetch_comments(db_name=db_name, limit_posts=args.limit_posts)
    if not comments:
        print("No comments found in DB.")
        return 0
    now_iso = datetime.now(timezone.utc).isoformat()

    predictions: list[dict] = []
    notifications_like: list[dict] = []
    for idx, row in enumerate(comments, start=1):
        text = (row.get("comment_text") or "").strip()
        if not text:
            continue
        label = classifier(text)
        action = recommend_action(label)
        predictions.append(
            {
                **row,
                "predicted_label": label,
                "recommended_action": action,
                "predicted_at": now_iso,
                "model": _get_gemini_model_name(),
            }
        )
        notifications_like.append(build_notification_like_row(row, label, now_iso))
        if idx % 25 == 0:
            print(f"Classified {idx}/{len(comments)} comments...")

    if not predictions:
        print("No non-empty comments to classify.")
        return 0

    # Separate table output
    if pd is None:
        raise RuntimeError(
            "pandas is not installed. Install it or use --write-db only."
        )
    df = pd.DataFrame(predictions)
    df.to_csv(args.out, index=False, encoding="utf-8")
    print(f"Saved predictions table to: {args.out}")

    if args.write_db:
        col = db[args.collection]
        notif_col = db[args.notification_collection]

        if args.upsert:
            upserts = 0
            for row in predictions:
                key = {"post_id": row.get("post_id"), "comment_id": row.get("comment_id")}
                col.update_one(key, {"$set": row}, upsert=True)
                upserts += 1
            notif_upserts = 0
            for row in notifications_like:
                key = {"postId": row.get("postId"), "commentId": row.get("commentId")}
                notif_col.update_one(key, {"$set": row}, upsert=True)
                notif_upserts += 1
            print(
                f"Upserted {upserts} rows into MongoDB: {db_name}.{args.collection}"
            )
            print(
                f"Upserted {notif_upserts} rows into MongoDB: {db_name}.{args.notification_collection}"
            )
        else:
            col.insert_many(predictions)
            notif_col.insert_many(notifications_like)
            print(f"Inserted {len(predictions)} rows into MongoDB: {db_name}.{args.collection}")
            print(
                f"Inserted {len(notifications_like)} rows into MongoDB: {db_name}.{args.notification_collection}"
            )

    return 0


if __name__ == "__main__":
    raise SystemExit(main())
