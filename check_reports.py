"""Check current report counts in database"""
import os
from dotenv import load_dotenv
from pymongo import MongoClient

# Load environment
load_dotenv(override=False)
server_env_path = os.path.join(
    os.path.dirname(__file__),
    "insta-clone",
    "server",
    ".env",
)
if os.path.exists(server_env_path):
    load_dotenv(server_env_path, override=False)

# Get MongoDB connection
mongo_uri = os.environ.get("MONGODB_URI")
if not mongo_uri:
    raise SystemExit("MONGODB_URI is not set")

client = MongoClient(mongo_uri)
db = client.get_default_database()

print("Checking report counts...")
print("=" * 60)

# Check collection names
print("Collections in database:")
for collection_name in db.list_collection_names():
    if "moderation" in collection_name.lower() or "report" in collection_name.lower():
        print(f"  - {collection_name}")

print("\n" + "=" * 60)

# Check user_moderation_counters
counters = list(db.user_moderation_counters.find())
print(f"\nuser_moderation_counters ({len(counters)} documents):")
for counter in counters:
    print(f"  userId: {counter.get('userId')}, username: {counter.get('username')}, reportCount: {counter.get('reportCount')}")

print("\n" + "=" * 60)
