# Helper (not a test): insert/remove throwaway payment rows for the admin-refunds UI check.
import os
import sys
from dotenv import load_dotenv
from pymongo import MongoClient

load_dotenv("/app/backend/.env")
mdb = MongoClient(os.environ["MONGO_URL"])[os.environ["DB_NAME"]]
admin = mdb.users.find_one({"email": os.environ["ADMIN_EMAIL"]})
ids = ["cs_TEST_it12ui_part", "cs_TEST_it12ui_full"]
if sys.argv[1] == "add":
    base = {"user_id": admin["user_id"], "item_id": "pack-portraits", "title": "TEST_it12ui", "amount_total": 2.99, "created_at": "2026-12-01T10:00:00+00:00"}
    mdb.payment_transactions.insert_one({**base, "session_id": ids[0], "payment_status": "partially_refunded", "refunded_amount": 1.0})
    mdb.payment_transactions.insert_one({**base, "session_id": ids[1], "payment_status": "refunded", "refunded_amount": 2.99})
else:
    print(mdb.payment_transactions.delete_many({"session_id": {"$in": ids}}).deleted_count)
