import os
import re
from datetime import datetime, timezone

try:
    from dotenv import load_dotenv
    dotenv_available = True
except ImportError:
    dotenv_available = False
    print("⚠️  python-dotenv not installed. Install with: py -m pip install python-dotenv")
    print("   Falling back to system environment variables...\n")

try:
    import google.generativeai as genai
    from google.generativeai.types import HarmCategory, HarmBlockThreshold
except Exception:
    genai = None

try:
    from pymongo import MongoClient
    pymongo_available = True
except ImportError:
    pymongo_available = False
    print("⚠️  pymongo not installed. Install with: py -m pip install pymongo")
    print("   Database features will be disabled...\n")

# ========================
# Load Gemini API key from .env
# ========================
if dotenv_available:
    script_dir = os.path.dirname(os.path.abspath(__file__))
    dotenv_path = os.path.join(script_dir, ".env")
    server_env_path = os.path.join(script_dir, "insta-clone", "server", ".env")
    
    if os.path.exists(dotenv_path):
        load_dotenv(dotenv_path=dotenv_path)
        print(f"✅ Loaded .env file from: {dotenv_path}")
    elif os.path.exists(server_env_path):
        load_dotenv(dotenv_path=server_env_path)
        print(f"✅ Loaded .env file from: {server_env_path}")
    else:
        print(f"⚠️  .env file not found")
        print("   Using system environment variables instead...\n")

GEMINI_API_KEY = os.getenv("GEMINI_API_KEY") or os.getenv("GOOGLE_API_KEY")
MONGODB_URI = os.getenv("MONGODB_URI")

if genai is None:
    print("❌ Missing dependency: google-generativeai")
    print("   Install: py -m pip install google-generativeai")
    exit()

if not GEMINI_API_KEY:
    print("⚠️  Gemini API key not set. Using offline mode only.")
    genai = None

# ========================
# Gemini API Setup
# ========================
if genai and GEMINI_API_KEY:
    try:
        genai.configure(api_key=GEMINI_API_KEY)
        model = genai.GenerativeModel("gemini-flash-latest")
        print("✅ Gemini API configured successfully\n")
    except Exception as e:
        print(f"⚠️  Failed to configure Gemini API: {e}")
        print("   Falling back to offline mode...\n")
        genai = None
        model = None
else:
    model = None

# ========================
# Offline Model (Fallback)
# ========================
_CUSTOM_OFFENSIVE_TERMS = [
    "naye", "pei", "loosu", "mental", "nallaveilla", "nasamapochu", "sethu po", "nakku",
    "setha payale", "nara payale", "pakki", "kotti kara", "muttal", "muthevi", "maramanda",
    "pombala sokku", "savu naye", "kena payala", "asiga pudichavane", "laiku illathavana",
    "mairu", "kandravi pudichavane", "koova", "paithiyam", "pulle", "kazhudai", "poda", "podi",
    "pode", "ketta payale", "kevalama", "kiruku", "kirukku", "panni", "naai", "naaye", "lusu",
    "thevudiya", "poora", "koodhi", "thayoli", "ommala", "punda", "sootha", "mayiru", "kotha",
    "kena", "thoo", "poramboku", "sanki", "sorukkai", "chee", "avasaram", "kaduppu", "venna",
    "koothi paiya", "otha", "ookka", "oombu", "olu", "thevidiya", "poolu", "kundi", "sunni",
    "thevidya", "kena koothi", "kothadimaya", "kamali", "kasmalam", "mutta koodhi", "potta",
    "puluthi", "pula", "pulutha", "punga", "okkali", "payalugala", "payale", "payaley",
    "parasuram", "pariah", "parpana", "pethi", "peyyan", "soora", "sootha moodhi", "soothu",
    "soothula", "thenga", "thevidiya magane", "thevidiya pasanga", "tholu", "vandu", "vazhaketta",
    "vazhaya", "vedakka", "venna payale", "vidhi", "vithaya", "kottayan", "kudhira", "kunja",
    "lachu", "lanka", "manda", "mandai", "mavane", "moodata", "moodu", "mora", "narikoothi",
    "okkara", "oombu", "paravi", "pottan", "pulukku", "sadhi", "shit", "stupid", "idiot",
    "dumb", "moron", "trash", "hate you", "tharkuri", "sanni", "saaniyan", "aarivu illa",
    "arivu illa", "budhi illa", "puridhu illa", "somberi", "alasa", "velaiyillatha",
    "vekkamillatha", "kayamaiketta", "kevalamana", "mosam", "mosama", "garvam", "ahankaram",
    "kirakku", "kopam", "kastam", "tholla", "thollai", "vazhakettavan", "poyikko", "poyidu",
    "asingam", "mokka", "mokkajodi", "bevarsi", "waste", "useless", "fool", "foolish",
    "rubbish", "garbage", "hate u", "loser", "pathetic"
]

def _normalize_text(text: str) -> str:
    s = (text or "").lower()
    s = " ".join(s.split())
    return s

def _predict_offline_label(comment: str) -> str:
    """Offline fallback using keyword matching."""
    s = _normalize_text(comment)
    tokens = set(s.split())
    compact = s.replace(" ", "")
    
    for term in _CUSTOM_OFFENSIVE_TERMS:
        term_norm = _normalize_text(term)
        if " " in term_norm:
            term_compact = term_norm.replace(" ", "")
            if term_norm in s or (term_compact and term_compact in compact):
                return "Offensive"
        else:
            if term_norm in tokens:
                return "Offensive"
    
    # Additional pattern matching
    patterns = [
        re.compile(r"\b(idiot|stupid|dumb|moron|trash)\b", re.IGNORECASE),
        re.compile(r"\b(hate\s+you)\b", re.IGNORECASE),
        re.compile(r"\b(loosu|lusu|kiruku|kirukku)\b", re.IGNORECASE),
        re.compile(r"\b(poda|podi|pode)\b", re.IGNORECASE),
        re.compile(r"\b(naaye|naai)\b", re.IGNORECASE),
        re.compile(r"\b(panni)\b", re.IGNORECASE),
        re.compile(r"\b(sethupo|sethupoda)\b", re.IGNORECASE),
    ]
    
    if any(p.search(s) for p in patterns):
        return "Offensive"
    
    return "Not Offensive"

def classify_comment(comment):
    # Try Gemini API first
    if genai and model:
        try:
            prompt = f"Is this text offensive? Answer yes or no: {comment}"
            response = model.generate_content(prompt)
            text = response.text.strip().lower()
            
            if "yes" in text:
                return "Offensive (Gemini API)"
            else:
                return "Not Offensive (Gemini API)"
                
        except Exception as e:
            # If API fails (expired, rate limit, network error, etc.), use offline model
            print(f"⚠️  Gemini API failed: {str(e)}")
            print("   Switching to offline mode...\n")
            offline_result = _predict_offline_label(comment)
            return f"{offline_result} (Offline Mode)"
    
    # Use offline model directly if Gemini is not available
    else:
        offline_result = _predict_offline_label(comment)
        return f"{offline_result} (Offline Mode)"

# ========================
# MongoDB Functions
# ========================
def get_mongo_connection():
    """Get MongoDB connection."""
    if not pymongo_available:
        raise RuntimeError("pymongo is not installed. Install with: py -m pip install pymongo")
    
    if not MONGODB_URI:
        raise RuntimeError("MONGODB_URI is not set. Set it in .env file")
    
    client = MongoClient(MONGODB_URI)
    db = client.get_default_database()
    if db is None:
        raise RuntimeError("MongoDB URI must include a database name, e.g. mongodb://127.0.0.1:27017/insta_clone")
    
    return client, db

def fetch_comments_from_db(limit=None):
    """Fetch comments from posts in MongoDB."""
    try:
        client, db = get_mongo_connection()
        posts_collection = db["posts"]
        
        cursor = posts_collection.find({}, {"comments": 1, "userId": 1, "username": 1}).sort("createdAt", -1)
        if limit:
            cursor = cursor.limit(limit)
        
        comments_list = []
        for post in cursor:
            post_id = str(post.get("_id"))
            post_user_id = post.get("userId")
            post_username = post.get("username")
            
            for comment in post.get("comments", []):
                comments_list.append({
                    "post_id": post_id,
                    "post_user_id": post_user_id,
                    "post_username": post_username,
                    "comment_id": str(comment.get("_id")) if comment.get("_id") else None,
                    "comment_user_id": comment.get("userId"),
                    "comment_username": comment.get("username"),
                    "comment_text": comment.get("text"),
                    "comment_created_at": comment.get("createdAt"),
                })
        
        client.close()
        return comments_list
    except Exception as e:
        print(f"❌ Error fetching comments: {e}")
        return []

def store_prediction(comment_data, prediction_result, predicted_label):
    """Store prediction in CommentPrediction collection."""
    try:
        client, db = get_mongo_connection()
        predictions_collection = db["commentpredictions"]
        
        # Prepare prediction document
        prediction_doc = {
            "postId": comment_data["post_id"],
            "commentId": comment_data["comment_id"],
            "postOwnerId": comment_data["post_user_id"],
            "commentUserId": comment_data["comment_user_id"],
            "commentUsername": comment_data["comment_username"],
            "commentText": comment_data["comment_text"],
            "predictedLabel": predicted_label,
            "recommendedAction": "review" if predicted_label == "Offensive" else "allow",
            "matchedTerms": [],
            "reportsCount": 0,
            "deleted": False,
            "createdAt": datetime.now(timezone.utc),
            "updatedAt": datetime.now(timezone.utc),
            # Snake_case compatibility fields
            "post_id": comment_data["post_id"],
            "comment_id": comment_data["comment_id"],
            "post_owner_id": comment_data["post_user_id"],
            "comment_user_id": comment_data["comment_user_id"],
            "comment_username": comment_data["comment_username"],
            "comment_text": comment_data["comment_text"],
            "predicted_label": predicted_label,
            "recommended_action": "review" if predicted_label == "Offensive" else "allow",
            "matched_terms": [],
            "reports_count": 0,
        }
        
        # Upsert (update if exists, insert if not)
        predictions_collection.update_one(
            {"commentId": comment_data["comment_id"]},
            {"$set": prediction_doc},
            upsert=True
        )
        
        client.close()
        return True
    except Exception as e:
        print(f"❌ Error storing prediction: {e}")
        return False

def batch_predict_comments(limit=None):
    """Fetch comments from DB and predict them."""
    print("\n🔄 Fetching comments from database...")
    comments = fetch_comments_from_db(limit)
    
    if not comments:
        print("❌ No comments found in database")
        return
    
    print(f"✅ Found {len(comments)} comments\n")
    
    results = {
        "total": len(comments),
        "offensive": 0,
        "not_offensive": 0,
        "stored": 0,
        "errors": 0
    }
    
    for idx, comment_data in enumerate(comments, 1):
        text = comment_data["comment_text"]
        print(f"\n[{idx}/{len(comments)}] Processing comment by {comment_data['comment_username']}")
        print(f"Text: {text[:80]}..." if len(text) > 80 else f"Text: {text}")
        
        result = classify_comment(text)
        print(f"Result: {result}")
        
        # Extract label
        if "Offensive (Gemini API)" in result:
            predicted_label = "Offensive"
            results["offensive"] += 1
        elif "Not Offensive (Gemini API)" in result:
            predicted_label = "Not Offensive"
            results["not_offensive"] += 1
        elif "Offensive (Offline Mode)" in result:
            predicted_label = "Offensive"
            results["offensive"] += 1
        elif "Not Offensive (Offline Mode)" in result:
            predicted_label = "Not Offensive"
            results["not_offensive"] += 1
        else:
            predicted_label = "Unknown"
            results["errors"] += 1
        
        # Store prediction
        if pymongo_available and MONGODB_URI:
            if store_prediction(comment_data, result, predicted_label):
                results["stored"] += 1
                print("✅ Prediction stored in database")
            else:
                results["errors"] += 1
        else:
            print("⚠️  Skipping storage (MongoDB not available)")
    
    # Summary
    print("\n" + "="*60)
    print("📊 BATCH PREDICTION SUMMARY")
    print("="*60)
    print(f"Total Comments: {results['total']}")
    print(f"Offensive: {results['offensive']}")
    print(f"Not Offensive: {results['not_offensive']}")
    print(f"Stored in DB: {results['stored']}")
    print(f"Errors: {results['errors']}")
    print("="*60)

# ========================
# Main program
# ========================
if __name__ == "__main__":
    print("🔹 Tamil-English Offensive Comment Detector")
    print("🔹 Options:")
    print("   1. Interactive mode - Test individual comments")
    print("   2. Batch mode - Fetch and predict comments from database")
    print("   3. Exit\n")
    
    choice = input("Select option (1/2/3): ").strip()
    
    if choice == "1":
        print("\n🔹 Interactive Mode")
        print("🔹 Type 'exit' to stop\n")
        
        while True:
            text = input("Enter a comment (or 'exit'): ").strip()
            if text.lower() == "exit":
                print("👋 Exiting...")
                break
            if not text:
                print("→ Please enter a valid comment\n")
                continue

            result = classify_comment(text)
            print("→", result, "\n")
    
    elif choice == "2":
        if not pymongo_available:
            print("❌ MongoDB is not available. Install pymongo first.")
        elif not MONGODB_URI:
            print("❌ MONGODB_URI is not set. Configure it in .env file.")
        else:
            limit_input = input("\nEnter number of posts to process (or press Enter for all): ").strip()
            limit = int(limit_input) if limit_input.isdigit() else None
            batch_predict_comments(limit)
    
    elif choice == "3":
        print("👋 Exiting...")
    
    else:
        print("❌ Invalid option")