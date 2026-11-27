import json
from functools import lru_cache
from pathlib import Path

from django.conf import settings
from pymongo import MongoClient


SEED = json.loads(Path(__file__).with_name("catalog.json").read_text(encoding="utf-8"))
AREAS = SEED["areas"]
CUISINES = SEED["cuisines"]


@lru_cache(maxsize=1)
def mongo_client(uri):
    return MongoClient(uri, timeoutMS=4000, maxPoolSize=10)


def collection():
    return mongo_client(settings.MONGODB_URI)[settings.MONGODB_DATABASE]["restaurants"]


def list_restaurants():
    if not settings.MONGODB_URI:
        return SEED["restaurants"]
    return list(collection().find({}, {"_id": False}).sort("position", 1))


def get_restaurant(restaurant_id):
    if not settings.MONGODB_URI:
        return next((item for item in SEED["restaurants"] if item["id"] == restaurant_id), None)
    return collection().find_one({"_id": restaurant_id}, {"_id": False})
