from motor.motor_asyncio import AsyncIOMotorClient
from datetime import datetime
import os
from dotenv import load_dotenv
load_dotenv()

MONGO_URI = os.getenv("MONGO_URL")

client = AsyncIOMotorClient(MONGO_URI)
db = client["telegram_bot"]

users_collection = db["users"]
images_collection = db["images"]
stats_collection = db["statistics"]


async def save_user(user_id: int, username: str, full_name: str):
    await users_collection.update_one(
        {"user_id": user_id},
        {"$set": {
            "user_id": user_id,
            "username": username,
            "full_name": full_name,
            "last_active": datetime.now()
        },
        "$setOnInsert": {
            "joined_at": datetime.now(),
            "total_photos": 0
        }},
        upsert=True
    )


async def save_photo(user_id: int, file_id: str, width: int, height: int, size_kb: int):
    await images_collection.insert_one({
        "user_id": user_id,
        "file_id": file_id,
        "width": width,
        "height": height,
        "size_kb": size_kb,
        "uploaded_at": datetime.now()
    })
    await users_collection.update_one(
        {"user_id": user_id},
        {"$inc": {"total_photos": 1}}
    )


async def save_effect(user_id: int, effect_name: str):
    await stats_collection.update_one(
        {"user_id": user_id},
        {"$inc": {f"effects.{effect_name}": 1, "total_effects": 1},
         "$set": {"last_effect": effect_name, "last_used": datetime.now()}},
        upsert=True
    )


async def get_stats(user_id: int):
    user = await users_collection.find_one({"user_id": user_id})
    stats = await stats_collection.find_one({"user_id": user_id})
    total_users = await users_collection.count_documents({})
    return user, stats, total_users