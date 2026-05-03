"""Update all comments in posts to have correct report counts"""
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

print("Updating comment report counts in posts...")
print("=" * 60)

# Get all posts with comments
posts = db.posts.find({"comments": {"$exists": True, "$ne": []}})

updated_posts = 0
updated_comments = 0

for post in posts:
    post_modified = False
    
    for comment in post.get("comments", []):
        # Get the user's actual report count from user_moderation_counters
        user_id = comment.get("userId")
        if not user_id:
            continue
            
        counter = db.user_moderation_counters.find_one({"userId": user_id})
        actual_report_count = counter.get("reportCount", 0) if counter else 0
        
        # Get post owner's moderation mode
        owner = db.users.find_one({"userId": post.get("userId")})
        moderation_mode = owner.get("commentModerationMode", "off") if owner else "off"
        moderation_enabled = moderation_mode and moderation_mode != "off"
        
        # Check if user is banned
        banned = db.banned_users.find_one({"userId": user_id})
        is_banned = banned and banned.get("bannedUntil") and banned["bannedUntil"] > db.command('serverStatus')["localTime"] if banned else False
        
        should_show = moderation_enabled or is_banned
        
        # Update the comment's report structure
        old_count = comment.get("reports", {}).get("count")
        new_count = actual_report_count if should_show else 0
        
        if old_count != new_count or comment.get("reports", {}).get("showCount") != should_show:
            comment["reports"] = {
                "count": new_count,
                "showCount": should_show,
                "moderationEnabled": moderation_enabled
            }
            post_modified = True
            updated_comments += 1
    
    if post_modified:
        db.posts.update_one(
            {"_id": post["_id"]},
            {"$set": {"comments": post["comments"]}}
        )
        updated_posts += 1

print(f"✓ Updated {updated_comments} comments in {updated_posts} posts")
print("=" * 60)
print("Done! All comment report counts have been synchronized.")
