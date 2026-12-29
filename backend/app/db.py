"""MongoDB Atlas repository with clean in-memory fallback for zero-key local dev & tests."""

from __future__ import annotations

import logging
import threading
import uuid
from datetime import datetime, timedelta, timezone
from typing import Any

from app.config import settings

logger = logging.getLogger(__name__)


class DuplicateUserError(RuntimeError):
    """Raised when two concurrent signups try to claim the same email."""


class DatabaseUnavailableError(RuntimeError):
    """Raised in production when MongoDB is configured but unreachable."""


def utcnow() -> datetime:
    return datetime.now(timezone.utc)


def _serialize(doc: dict[str, Any] | None) -> dict[str, Any] | None:
    if doc is None:
        return None
    out = dict(doc)
    if "_id" in out:
        out["id"] = str(out.pop("_id"))
    for k, v in list(out.items()):
        if isinstance(v, datetime):
            out[k] = v.astimezone(timezone.utc).isoformat()
        elif isinstance(v, list):
            out[k] = [
                {
                    ik: (iv.astimezone(timezone.utc).isoformat() if isinstance(iv, datetime) else iv)
                    for ik, iv in item.items()
                }
                if isinstance(item, dict)
                else item
                for item in v
            ]
    return out


def _as_dt(value: Any) -> datetime:
    if isinstance(value, datetime):
        return value if value.tzinfo else value.replace(tzinfo=timezone.utc)
    if isinstance(value, str):
        parsed = datetime.fromisoformat(value.replace("Z", "+00:00"))
        return parsed if parsed.tzinfo else parsed.replace(tzinfo=timezone.utc)
    return utcnow()


class Database:
    """Unified persistence layer supporting MongoDB Atlas and in-memory fallback."""

    COLLECTIONS = (
        "users",
        "client_profiles",
        "classifications",
        "chat_sessions",
        "household_plans",
        "quiz_attempts",
        "quiz_cache",
        "posters",
        "password_resets",
    )

    def __init__(self) -> None:
        self._lock = threading.Lock()
        self._client = None
        self._db = None
        self._mode = "memory"
        self._mem: dict[str, list[dict[str, Any]]] = {name: [] for name in self.COLLECTIONS}
        self._connect()

    def _connect(self) -> None:
        if not settings.mongo_configured:
            logger.info("MONGODB_URI not set — running with in-memory fallback store.")
            return
        try:
            from pymongo import ASCENDING, DESCENDING, MongoClient

            # Use certifi's CA bundle for TLS (Render/Atlas needs it on Python 3.12+)
            try:
                import certifi

                tls_kwargs = {"tlsCAFile": certifi.where(), "tls": True}
            except Exception:
                tls_kwargs = {}
            client = MongoClient(
                settings.mongodb_uri,
                serverSelectionTimeoutMS=4000,
                connectTimeoutMS=4000,
                retryWrites=True,
                retryReads=True,
                maxPoolSize=50,
                socketKeepAlive=True,
                **tls_kwargs,
            )
            client.admin.command("ping")
            db = client[settings.mongodb_db_name]
            db["client_profiles"].create_index([("client_id", ASCENDING)], unique=True)
            db["users"].create_index([("email", ASCENDING)], unique=True)
            for col in ("classifications", "household_plans", "quiz_attempts", "posters"):
                db[col].create_index([("client_id", ASCENDING), ("created_at", DESCENDING)])
            db["classifications"].create_index(
                [("client_id", ASCENDING), ("primary_category", ASCENDING), ("created_at", DESCENDING)]
            )
            db["chat_sessions"].create_index([("client_id", ASCENDING), ("updated_at", DESCENDING)])
            db["password_resets"].create_index([("token_hash", ASCENDING)], unique=True)
            db["password_resets"].create_index([("expires_at", ASCENDING)], expireAfterSeconds=0)
            db["quiz_cache"].create_index([("created_at", ASCENDING)], expireAfterSeconds=60 * 60 * 24 * 7)
            self._client = client
            self._db = db
            self._mode = "mongodb"
            logger.info("Connected to MongoDB Atlas database '%s'.", settings.mongodb_db_name)
        except Exception as exc:
            self._client = None
            self._db = None
            if settings.is_production and settings.mongo_configured:
                # Never silently serve an empty in-memory store in production:
                # that would lose accounts and user data on restart.
                logger.error(
                    "MongoDB connection failed in production (%s) — database is UNAVAILABLE.",
                    exc,
                )
                self._mode = "unavailable"
            else:
                logger.warning(
                    "MongoDB connection failed (%s) — falling back to memory store.", exc
                )
                self._mode = "memory"

    def _ensure_available(self) -> None:
        if self._mode == "unavailable":
            raise DatabaseUnavailableError(
                "The database is temporarily unavailable. Please try again in a moment."
            )

    def reconnect(self) -> bool:
        """Try to re-establish a lost MongoDB Atlas connection."""
        if not settings.mongo_configured:
            return False
        try:
            if self._client is not None:
                self._client.close()
        except Exception:
            pass
        self._client = None
        self._db = None
        self._mode = "unavailable" if settings.is_production else "memory"
        self._connect()
        return self._mode == "mongodb"

    def _mongo_retry(self, op: Any) -> Any:
        """Run a MongoDB operation with one reconnect attempt on connection errors."""
        try:
            return op()
        except Exception:
            if self._mode == "mongodb":
                if self.reconnect():
                    return op()
            raise

    @property
    def mode(self) -> str:
        return self._mode

    def _touch_profile(self, client_id: str, language: str = "en") -> None:
        self._ensure_available()
        now = utcnow()
        if self._mode == "mongodb" and self._db is not None:
            try:
                self._db["client_profiles"].update_one(
                    {"client_id": client_id},
                    {
                        "$set": {"last_active_at": now, "preferred_language": language},
                        "$setOnInsert": {"created_at": now},
                    },
                    upsert=True,
                )
            except Exception as exc:
                logger.debug("Profile update skipped: %s", exc)
            return
        with self._lock:
            for p in self._mem["client_profiles"]:
                if p["client_id"] == client_id:
                    p["last_active_at"] = now
                    p["preferred_language"] = language
                    return
            self._mem["client_profiles"].append(
                {
                    "_id": uuid.uuid4().hex,
                    "client_id": client_id,
                    "preferred_language": language,
                    "created_at": now,
                    "last_active_at": now,
                }
            )

    # --- Generic Insert / Query helpers ---

    def _insert(self, collection: str, doc: dict[str, Any]) -> str:
        self._ensure_available()
        doc = dict(doc)
        doc.setdefault("created_at", utcnow())
        if self._mode == "mongodb" and self._db is not None:
            result = self._mongo_retry(lambda: self._db[collection].insert_one(doc))
            return str(result.inserted_id)
        doc_id = uuid.uuid4().hex
        doc["_id"] = doc_id
        with self._lock:
            self._mem[collection].append(doc)
        return doc_id

    def _to_mongo_id(self, raw_id: str) -> Any:
        if self._mode == "mongodb":
            from bson import ObjectId

            try:
                return ObjectId(raw_id)
            except Exception:
                return raw_id
        return raw_id

    # --- Classifications (History & Summary) ---

    def save_classification(self, record: dict[str, Any]) -> str:
        self._touch_profile(record.get("client_id", "default-client"), record.get("language", "en"))
        return self._insert("classifications", record)

    def get_classification(self, record_id: str, client_id: str | None = None) -> dict[str, Any] | None:
        self._ensure_available()
        if self._mode == "mongodb" and self._db is not None:
            query: dict[str, Any] = {"_id": self._to_mongo_id(record_id)}
            if client_id:
                query["client_id"] = client_id
            return _serialize(self._db["classifications"].find_one(query))
        with self._lock:
            for item in self._mem["classifications"]:
                if item["_id"] == record_id and (not client_id or item.get("client_id") == client_id):
                    return _serialize(item)
        return None

    def list_classifications(
        self,
        client_id: str,
        category: str | None = None,
        search: str | None = None,
        limit: int = 50,
    ) -> list[dict[str, Any]]:
        self._ensure_available()
        if self._mode == "mongodb" and self._db is not None:
            query: dict[str, Any] = {"client_id": client_id}
            if category:
                query["primary_category"] = category
            cursor = self._db["classifications"].find(query).sort("created_at", -1).limit(limit)
            docs = [_serialize(d) for d in cursor]
        else:
            with self._lock:
                rows = [
                    d
                    for d in self._mem["classifications"]
                    if d.get("client_id") == client_id
                    and (not category or d.get("primary_category") == category)
                ]
            rows.sort(key=lambda r: _as_dt(r.get("created_at")), reverse=True)
            docs = [_serialize(d) for d in rows[:limit]]

        docs = [d for d in docs if d is not None]
        if search:
            needle = search.strip().lower()
            docs = [
                d
                for d in docs
                if needle in (d.get("item_name", "") + " " + d.get("input_summary", "")).lower()
            ]
        return docs

    def delete_classification(self, record_id: str, client_id: str) -> bool:
        self._ensure_available()
        if self._mode == "mongodb" and self._db is not None:
            res = self._db["classifications"].delete_one(
                {"_id": self._to_mongo_id(record_id), "client_id": client_id}
            )
            return res.deleted_count > 0
        with self._lock:
            before = len(self._mem["classifications"])
            self._mem["classifications"] = [
                d
                for d in self._mem["classifications"]
                if not (d["_id"] == record_id and d.get("client_id") == client_id)
            ]
            return len(self._mem["classifications"]) < before

    def get_summary_stats(self, client_id: str, period: str = "weekly") -> dict[str, Any]:
        days = 1 if period == "daily" else 7
        cutoff = utcnow() - timedelta(days=days)
        records = self.list_classifications(client_id=client_id, limit=500)
        recent = [r for r in recent_filter(records, cutoff)]
        counts = {
            "biodegradable": 0,
            "recyclable": 0,
            "hazardous": 0,
            "electronic": 0,
            "residual": 0,
        }
        daily_buckets: dict[str, int] = {}
        for r in recent:
            cat = r.get("primary_category", "residual")
            if cat in counts:
                counts[cat] += 1
            day_key = _as_dt(r.get("created_at")).strftime("%Y-%m-%d")
            daily_buckets[day_key] = daily_buckets.get(day_key, 0) + 1

        total = len(recent)
        diverted = counts["biodegradable"] + counts["recyclable"]
        diversion_rate = round((diverted / total) * 100, 1) if total > 0 else 0.0
        timeline = [
            {"date": k, "count": daily_buckets[k]} for k in sorted(daily_buckets.keys())
        ]
        return {
            "period": period,
            "total_items": total,
            "category_counts": counts,
            "diverted_count": diverted,
            "diversion_rate": diversion_rate,
            "timeline": timeline,
        }

    # --- Chat Sessions ---

    def create_chat_session(
        self,
        client_id: str,
        title: str,
        language: str,
        linked_classification_id: str | None = None,
    ) -> str:
        now = utcnow()
        self._touch_profile(client_id, language)
        return self._insert(
            "chat_sessions",
            {
                "client_id": client_id,
                "title": title[:80],
                "language": language,
                "linked_classification_id": linked_classification_id,
                "messages": [],
                "created_at": now,
                "updated_at": now,
            },
        )

    def get_chat_session(self, session_id: str, client_id: str | None = None) -> dict[str, Any] | None:
        self._ensure_available()
        if self._mode == "mongodb" and self._db is not None:
            query: dict[str, Any] = {"_id": self._to_mongo_id(session_id)}
            if client_id:
                query["client_id"] = client_id
            return _serialize(self._db["chat_sessions"].find_one(query))
        with self._lock:
            for s in self._mem["chat_sessions"]:
                if s["_id"] == session_id and (not client_id or s.get("client_id") == client_id):
                    return _serialize(s)
        return None

    def append_chat_message(
        self,
        session_id: str,
        role: str,
        content: str,
        input_mode: str = "text",
        rag_sources: list[dict[str, Any]] | None = None,
    ) -> None:
        self._ensure_available()
        msg = {
            "role": role,
            "content": content,
            "input_mode": input_mode,
            "rag_sources": rag_sources or [],
            "created_at": utcnow(),
        }
        now = utcnow()
        if self._mode == "mongodb" and self._db is not None:
            self._db["chat_sessions"].update_one(
                {"_id": self._to_mongo_id(session_id)},
                {"$push": {"messages": msg}, "$set": {"updated_at": now}},
            )
            return
        with self._lock:
            for s in self._mem["chat_sessions"]:
                if s["_id"] == session_id:
                    s["messages"].append(msg)
                    s["updated_at"] = now
                    return

    def list_chat_sessions(self, client_id: str, limit: int = 30) -> list[dict[str, Any]]:
        self._ensure_available()
        if self._mode == "mongodb" and self._db is not None:
            cursor = (
                self._db["chat_sessions"]
                .find({"client_id": client_id})
                .sort("updated_at", -1)
                .limit(limit)
            )
            out = [_serialize(s) for s in cursor]
        else:
            with self._lock:
                rows = [s for s in self._mem["chat_sessions"] if s.get("client_id") == client_id]
            rows.sort(key=lambda r: _as_dt(r.get("updated_at")), reverse=True)
            out = [_serialize(s) for s in rows[:limit]]
        return [s for s in out if s is not None]

    def delete_chat_session(self, session_id: str, client_id: str) -> bool:
        self._ensure_available()
        if self._mode == "mongodb" and self._db is not None:
            res = self._db["chat_sessions"].delete_one(
                {"_id": self._to_mongo_id(session_id), "client_id": client_id}
            )
            return res.deleted_count > 0
        with self._lock:
            before = len(self._mem["chat_sessions"])
            self._mem["chat_sessions"] = [
                s
                for s in self._mem["chat_sessions"]
                if not (s["_id"] == session_id and s.get("client_id") == client_id)
            ]
            return len(self._mem["chat_sessions"]) < before

    # --- Users (Signup / Login Authentication) ---

    def create_user(
        self, name: str, email: str, password_hash: str, preferred_language: str = "en"
    ) -> str:
        self._ensure_available()
        normalized = email.strip().lower()
        if self._mode == "mongodb" and self._db is not None:
            from pymongo.errors import DuplicateKeyError

            try:
                result = self._db["users"].insert_one(
                    {
                        "name": name,
                        "email": normalized,
                        "password_hash": password_hash,
                        "preferred_language": preferred_language,
                        "created_at": utcnow(),
                    }
                )
                return str(result.inserted_id)
            except DuplicateKeyError as exc:
                raise DuplicateUserError(normalized) from exc
        # Memory fallback: check-and-insert atomically under the lock so two
        # simultaneous signups cannot both create the same account.
        with self._lock:
            if any(u.get("email") == normalized for u in self._mem["users"]):
                raise DuplicateUserError(normalized)
            doc = {
                "_id": uuid.uuid4().hex,
                "name": name,
                "email": normalized,
                "password_hash": password_hash,
                "preferred_language": preferred_language,
                "created_at": utcnow(),
            }
            self._mem["users"].append(doc)
            return doc["_id"]

    def get_user_by_email(self, email: str) -> dict[str, Any] | None:
        self._ensure_available()
        normalized = email.strip().lower()
        if self._mode == "mongodb" and self._db is not None:
            return _serialize(
                self._mongo_retry(lambda: self._db["users"].find_one({"email": normalized}))
            )
        with self._lock:
            for u in self._mem["users"]:
                if u.get("email") == normalized:
                    return _serialize(u)
        return None

    def get_user_by_id(self, user_id: str) -> dict[str, Any] | None:
        self._ensure_available()
        if self._mode == "mongodb" and self._db is not None:
            return _serialize(
                self._mongo_retry(
                    lambda: self._db["users"].find_one({"_id": self._to_mongo_id(user_id)})
                )
            )
        with self._lock:
            for u in self._mem["users"]:
                if u.get("_id") == user_id:
                    return _serialize(u)
        return None

    def update_user_password(self, user_id: str, password_hash: str) -> bool:
        """Set a new password hash and revoke existing tokens (token_version += 1)."""
        self._ensure_available()
        if self._mode == "mongodb" and self._db is not None:
            res = self._db["users"].update_one(
                {"_id": self._to_mongo_id(user_id)},
                {"$set": {"password_hash": password_hash}, "$inc": {"token_version": 1}},
            )
            return res.modified_count > 0
        with self._lock:
            for u in self._mem["users"]:
                if u.get("_id") == user_id:
                    u["password_hash"] = password_hash
                    u["token_version"] = int(u.get("token_version", 0)) + 1
                    return True
        return False

    def bump_token_version(self, user_id: str) -> int:
        """Invalidate every JWT issued for this account."""
        self._ensure_available()
        if self._mode == "mongodb" and self._db is not None:
            self._db["users"].update_one(
                {"_id": self._to_mongo_id(user_id)}, {"$inc": {"token_version": 1}}
            )
            doc = self._db["users"].find_one(
                {"_id": self._to_mongo_id(user_id)}, {"token_version": 1}
            )
            return int((doc or {}).get("token_version", 0))
        with self._lock:
            for u in self._mem["users"]:
                if u.get("_id") == user_id:
                    u["token_version"] = int(u.get("token_version", 0)) + 1
                    return u["token_version"]
        return 0

    def set_password_hash(self, user_id: str, password_hash: str) -> bool:
        """Replace only the password hash (hash upgrade on login); keeps sessions valid."""
        self._ensure_available()
        if self._mode == "mongodb" and self._db is not None:
            res = self._db["users"].update_one(
                {"_id": self._to_mongo_id(user_id)}, {"$set": {"password_hash": password_hash}}
            )
            return res.modified_count > 0
        with self._lock:
            for u in self._mem["users"]:
                if u.get("_id") == user_id:
                    u["password_hash"] = password_hash
                    return True
        return False

    # --- Password recovery tokens (stored hashed, single-use, TTL index) ---

    def create_password_reset(self, user_id: str, email: str, token_hash: str, expires_at: datetime) -> str:
        return self._insert(
            "password_resets",
            {
                "user_id": user_id,
                "email": email,
                "token_hash": token_hash,
                "expires_at": expires_at,
                "used": False,
            },
        )

    def consume_password_reset(self, token_hash: str) -> dict[str, Any] | None:
        """Return and delete a valid, unexpired reset token (single use)."""
        self._ensure_available()
        now = utcnow()
        if self._mode == "mongodb" and self._db is not None:
            doc = self._db["password_resets"].find_one_and_delete(
                {"token_hash": token_hash, "used": False, "expires_at": {"$gt": now}}
            )
            return _serialize(doc)
        with self._lock:
            for idx, row in enumerate(self._mem["password_resets"]):
                if (
                    row.get("token_hash") == token_hash
                    and not row.get("used")
                    and _as_dt(row.get("expires_at")) > now
                ):
                    self._mem["password_resets"].pop(idx)
                    return _serialize(row)
        return None

    def delete_password_resets_for_user(self, user_id: str) -> None:
        self._ensure_available()
        if self._mode == "mongodb" and self._db is not None:
            self._db["password_resets"].delete_many({"user_id": user_id})
            return
        with self._lock:
            self._mem["password_resets"] = [
                r for r in self._mem["password_resets"] if r.get("user_id") != user_id
            ]

    def count_users(self) -> int:
        self._ensure_available()
        if self._mode == "mongodb" and self._db is not None:
            return int(self._db["users"].count_documents({}))
        with self._lock:
            return len(self._mem["users"])

    # --- Household Plans, Posters & Quizzes ---

    def save_plan(self, record: dict[str, Any]) -> str:
        return self._insert("household_plans", record)

    def list_plans(self, client_id: str, limit: int = 10) -> list[dict[str, Any]]:
        return self._list_by_client("household_plans", client_id, limit)

    def save_poster(self, record: dict[str, Any]) -> str:
        return self._insert("posters", record)

    def list_posters(self, client_id: str, limit: int = 10) -> list[dict[str, Any]]:
        return self._list_by_client("posters", client_id, limit)

    def save_quiz_bundle(self, bundle: dict[str, Any]) -> str:
        return self._insert("quiz_cache", bundle)

    def get_quiz_bundle(self, quiz_id: str) -> dict[str, Any] | None:
        self._ensure_available()
        if self._mode == "mongodb" and self._db is not None:
            return _serialize(self._db["quiz_cache"].find_one({"_id": self._to_mongo_id(quiz_id)}))
        with self._lock:
            for q in self._mem["quiz_cache"]:
                if q["_id"] == quiz_id:
                    return _serialize(q)
        return None

    def save_quiz_attempt(self, attempt: dict[str, Any]) -> str:
        return self._insert("quiz_attempts", attempt)

    def list_quiz_attempts(self, client_id: str, limit: int = 20) -> list[dict[str, Any]]:
        return self._list_by_client("quiz_attempts", client_id, limit)

    def _list_by_client(self, collection: str, client_id: str, limit: int) -> list[dict[str, Any]]:
        self._ensure_available()
        if self._mode == "mongodb" and self._db is not None:
            cursor = (
                self._db[collection].find({"client_id": client_id}).sort("created_at", -1).limit(limit)
            )
            return [d for d in (_serialize(x) for x in cursor) if d is not None]
        with self._lock:
            rows = [d for d in self._mem[collection] if d.get("client_id") == client_id]
        rows.sort(key=lambda r: _as_dt(r.get("created_at")), reverse=True)
        return [d for d in (_serialize(x) for x in rows[:limit]) if d is not None]


def recent_filter(records: list[dict[str, Any]], cutoff: datetime) -> list[dict[str, Any]]:
    return [r for r in records if _as_dt(r.get("created_at")) >= cutoff]


db = Database()
