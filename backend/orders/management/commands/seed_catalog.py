from django.conf import settings
from django.core.management.base import BaseCommand, CommandError
from pymongo import UpdateOne

from backend.orders.catalog import SEED, collection


class Command(BaseCommand):
    help = "Insert sample restaurants in MongoDB while preserving existing menu edits."

    def handle(self, *args, **options):
        if not settings.MONGODB_URI:
            raise CommandError("Set MONGODB_URI before seeding the restaurant catalog.")
        operations = [
            UpdateOne(
                {"_id": restaurant["id"]},
                {"$setOnInsert": {**restaurant, "position": position}},
                upsert=True,
            )
            for position, restaurant in enumerate(SEED["restaurants"])
        ]
        result = collection().bulk_write(operations)
        self.stdout.write(self.style.SUCCESS(f"Inserted {result.upserted_count} restaurants."))
