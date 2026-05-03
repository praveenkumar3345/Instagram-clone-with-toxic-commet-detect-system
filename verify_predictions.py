import os

from dotenv import load_dotenv
from pymongo import MongoClient


def _load_env() -> None:
    
    load_dotenv(override=False)

    
    server_env = os.path.join(
        os.path.dirname(__file__),
        "insta-clone",
        "server",
        ".env",
    )
    if os.path.exists(server_env):
        load_dotenv(server_env, override=False)


_load_env()

uri = os.environ.get("MONGODB_URI")
if not uri:
    raise SystemExit(
        "MONGODB_URI is not set. Set it in your environment or in insta-clone/server/.env"
    )

client = MongoClient(uri)
db = client.get_default_database()

print("DB:", db.name)
print("comment_predictions:", db["comment_predictions"].count_documents({}))
print(
    "comment_moderation_notifications:",
    db["comment_moderation_notifications"].count_documents({}),
)

print(
    "Sample prediction:",
    db["comment_predictions"].find_one(
        {},
        {
            "_id": 0,
            "post_id": 1,
            "comment_id": 1,
            "comment_username": 1,
            "comment_text": 1,
            "predicted_label": 1,
            "recommended_action": 1,
        },
    ),
)

print(
    "Sample notif:",
    db["comment_moderation_notifications"].find_one(
        {},
        {
            "_id": 0,
            "userId": 1,
            "fromUsername": 1,
            "postId": 1,
            "commentId": 1,
            "predictedLabel": 1,
            "recommendedAction": 1,
            "message": 1,
            "read": 1,
        },
    ),
)
