"""Пайдаланушылар мен хабарлама статистикасын JSON файлда сақтау."""

from __future__ import annotations

import json
import threading
from datetime import datetime, timedelta, timezone
from pathlib import Path

ALMATY_TZ = timezone(timedelta(hours=5))

# Railway-де тұрақты диск /data-ға жалғанса, деректер сонда сақталады.
# Диск болмаса, бұрынғыдай "data" қалтасы қолданылады.
_VOLUME_DIR = Path("/data")
DATA_DIR = _VOLUME_DIR if _VOLUME_DIR.is_dir() else Path("data")
DATA_FILE = DATA_DIR / "stats.json"

_lock = threading.Lock()


def today() -> str:
    return datetime.now(ALMATY_TZ).strftime("%d.%m.%Y")


def _empty() -> dict:
    return {
        "users": {},
        "daily_messages": {},
        "bot_enabled": True,
        "log": [],
        "message_ids": {},
    }


def _load() -> dict:
    if not DATA_FILE.exists():
        return _empty()
    try:
        with DATA_FILE.open(encoding="utf-8") as f:
            data = json.load(f)
    except Exception:
        return _empty()
    if not isinstance(data, dict):
        return _empty()
    data.setdefault("users", {})
    data.setdefault("daily_messages", {})
    data.setdefault("bot_enabled", True)
    data.setdefault("log", [])
    data.setdefault("message_ids", {})
    return data


def _save(data: dict) -> None:
    DATA_DIR.mkdir(parents=True, exist_ok=True)
    tmp = DATA_FILE.with_suffix(".tmp")
    with tmp.open("w", encoding="utf-8") as f:
        json.dump(data, f, ensure_ascii=False, indent=2)
    tmp.replace(DATA_FILE)


def track_message(user_id: int, full_name: str, username: str | None = None) -> bool:
    """Пайдаланушыны тіркеп, хабарлама санағыштарын арттырады. Жаңа адам болса True қайтарады."""
    with _lock:
        data = _load()
        key = str(user_id)
        user = data["users"].get(key)
        is_new = user is None
        if user is None:
            user = {
                "name": full_name,
                "username": username or "",
                "first_seen": today(),
                "messages": 0,
            }
            data["users"][key] = user
        else:
            if full_name:
                user["name"] = full_name
            if username:
                user["username"] = username
        user["messages"] = int(user.get("messages", 0)) + 1

        day = today()
        daily = data["daily_messages"]
        daily[day] = int(daily.get(day, 0)) + 1
        _save(data)
        return is_new


def get_stats() -> dict:
    with _lock:
        data = _load()
    day = today()
    users = list(data["users"].values())
    return {
        "total_users": len(users),
        "today_users": sum(1 for u in users if u.get("first_seen") == day),
        "total_messages": sum(int(u.get("messages", 0)) for u in users),
        "today_messages": int(data["daily_messages"].get(day, 0)),
    }


def get_custom_name(user_id: int) -> str:
    """Пайдаланушы өзін түзетіп атаған атты қайтарады (болмаса бос жол)."""
    with _lock:
        data = _load()
    user = data["users"].get(str(user_id))
    if not user:
        return ""
    return user.get("custom_name", "")


def set_custom_name(user_id: int, name: str) -> None:
    with _lock:
        data = _load()
        user = data["users"].get(str(user_id))
        if user is None:
            return
        user["custom_name"] = name
        _save(data)


def get_users() -> list[dict]:
    with _lock:
        data = _load()
    users = []
    for key, user in data["users"].items():
        users.append(
            {
                "id": int(key),
                "name": user.get("name", "—"),
                "custom_name": user.get("custom_name", ""),
                "username": user.get("username", ""),
                "first_seen": user.get("first_seen", "—"),
                "messages": int(user.get("messages", 0)),
            }
        )
    users.sort(key=lambda u: -u["messages"])
    return users


def get_user_ids() -> list[int]:
    return [user["id"] for user in get_users()]


def is_bot_enabled() -> bool:
    """BOT on/off күйін қайтарады (әдепкі — қосулы)."""
    with _lock:
        data = _load()
    return bool(data.get("bot_enabled", True))


def set_bot_enabled(enabled: bool) -> None:
    with _lock:
        data = _load()
        data["bot_enabled"] = enabled
        _save(data)


def add_log_entry(user_id: int, name: str, question: str, answer: str) -> None:
    """Соңғы сұрақ-жауаптарды журналға жазады."""
    with _lock:
        data = _load()
        log = data.setdefault("log", [])
        log.append(
            {
                "time": datetime.now(ALMATY_TZ).strftime("%d.%m %H:%M"),
                "user_id": user_id,
                "name": name,
                "question": question[:200],
                "answer": answer[:300],
            }
        )
        data["log"] = log[-30:]
        _save(data)


def get_log() -> list[dict]:
    with _lock:
        data = _load()
    return list(data.get("log", []))[-15:]


def add_message_id(chat_id: int, message_id: int) -> None:
    """Чаттағы хабарлама нөмірін сақтайды (кейін тарихты тазалағанда өшіру үшін)."""
    with _lock:
        data = _load()
        all_ids = data.setdefault("message_ids", {})
        ids = all_ids.get(str(chat_id), [])
        ids.append(message_id)
        all_ids[str(chat_id)] = ids[-500:]
        _save(data)


def pop_message_ids(chat_id: int) -> list[int]:
    """Чаттың сақталған хабарлама нөмірлерін қайтарып, тізімнен алып тастайды."""
    with _lock:
        data = _load()
        ids = data.setdefault("message_ids", {}).pop(str(chat_id), [])
        _save(data)
        return list(ids)


def count_message_ids(chat_id: int) -> int:
    with _lock:
        data = _load()
    return len(data.get("message_ids", {}).get(str(chat_id), []))
