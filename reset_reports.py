"""Reset report counters to 0/10.

Usage examples:
    python reset_reports.py --username rockstar
    python reset_reports.py --user-id user10
    python reset_reports.py --oid 65f1f0d9f8f0a9f6f0a1b2c3
    python reset_reports.py --all
"""
import argparse
import os

from bson import ObjectId
from bson.errors import InvalidId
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

PROTECTED_USER_IDS = ["user5"]
PROTECTED_USERNAMES = ["john_dae", "john-dae"]


def _reset_single_user(user_doc):
    user_id = user_doc.get("userId")
    username = user_doc.get("username")

    counter_result = db.user_moderation_counters.update_many(
        {
            "$or": [
                {"userId": user_id},
                {"username": username},
            ]
        },
        {
            "$set": {
                "reportCount": 0,
                "lastReportedAt": None,
            }
        },
    )

    user_result = db.users.update_one(
        {"_id": user_doc["_id"]},
        {
            "$set": {
                "reportsAgainstCount": 0,
                "reportsAgainstLastReportedAt": None,
            }
        },
    )

    # If the user was auto-banned at 10/10, clear their ban record on full reset.
    ban_result = db.banned_users.delete_many(
        {
            "$or": [
                {"userId": user_id},
                {"username": username},
            ]
        }
    )

    print("=" * 60)
    print(f"Reset completed for userId={user_id}, username={username}")
    print(f"✓ user_moderation_counters updated: {counter_result.modified_count}")
    print(f"✓ users updated: {user_result.modified_count}")
    print(f"✓ banned_users removed: {ban_result.deleted_count}")


def _reset_all_except_protected():
    print("Resetting report counts for demo accounts...")
    print("=" * 60)

    counter_result = db.user_moderation_counters.update_many(
        {
            "$nor": [
                {"userId": {"$in": PROTECTED_USER_IDS}},
                {"username": {"$in": PROTECTED_USERNAMES}},
            ]
        },
        {
            "$set": {
                "reportCount": 0,
                "lastReportedAt": None,
            }
        },
    )

    user_result = db.users.update_many(
        {
            "$nor": [
                {"userId": {"$in": PROTECTED_USER_IDS}},
                {"username": {"$in": PROTECTED_USERNAMES}},
            ]
        },
        {
            "$set": {
                "reportsAgainstCount": 0,
                "reportsAgainstLastReportedAt": None,
            }
        },
    )

    ban_result = db.banned_users.delete_many(
        {
            "$nor": [
                {"userId": {"$in": PROTECTED_USER_IDS}},
                {"username": {"$in": PROTECTED_USERNAMES}},
            ]
        }
    )

    print(f"✓ Reset {counter_result.modified_count} moderation counter docs to 0")
    print(f"✓ Reset {user_result.modified_count} user profiles to 0/10")
    print(f"✓ Cleared {ban_result.deleted_count} ban records")
    print("✓ Kept john_dae (john-dae / user5) report count unchanged")


def _parse_args():
    parser = argparse.ArgumentParser(description="Reset report counters")
    parser.add_argument("--username", help="Target username to reset")
    parser.add_argument("--user-id", dest="user_id", help="Target userId to reset")
    parser.add_argument("--oid", help="Target MongoDB ObjectId from users collection")
    parser.add_argument(
        "--all",
        action="store_true",
        help="Reset all users except protected demo account(s)",
    )
    return parser.parse_args()


def _find_target_user(username=None, user_id=None, oid=None):
    if oid:
        try:
            return db.users.find_one({"_id": ObjectId(oid)})
        except InvalidId:
            raise SystemExit(f"Invalid ObjectId: {oid}")

    clauses = []
    if username:
        clauses.append({"username": username})
    if user_id:
        clauses.append({"userId": user_id})

    if not clauses:
        return None
    if len(clauses) == 1:
        return db.users.find_one(clauses[0])
    return db.users.find_one({"$or": clauses})


def main():
    args = _parse_args()

    if args.all:
        _reset_all_except_protected()
        print("=" * 60)
        print("Done! Report counts have been reset.")
        return

    target = _find_target_user(
        username=args.username,
        user_id=args.user_id,
        oid=args.oid,
    )
    if not target:
        raise SystemExit(
            "No matching user found. Use --username, --user-id, or --oid (or use --all)."
        )

    _reset_single_user(target)
    print("=" * 60)
    print("Done! Target user has been reset to 0/10.")


if __name__ == "__main__":
    main()
