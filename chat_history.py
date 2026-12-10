"""
chat_history.py - Saves the Ask the Bot conversations, so the left pane can list them.

Each browser gets a random id, kept in the page address (?u=...). Its chats are saved in
chat_history/<id>.json, so they survive a page refresh and a restart of the app.
Anyone with the full address can open those chats, so don't share the address.
"""
import json
import os
import re
import uuid
from datetime import datetime, timedelta

import streamlit as st

HISTORY_DIR = "chat_history"
_VALID_ID = re.compile(r"[0-9a-f]{32}")


def user_id():
    """This browser's id: from the address if present, else a new one, which is put in the address."""
    uid = st.query_params.get("u")
    if not (uid and _VALID_ID.fullmatch(uid)):
        uid = st.session_state.get("chat_uid") or uuid.uuid4().hex
    st.session_state.chat_uid = uid
    if st.query_params.get("u") != uid:
        st.query_params["u"] = uid
    return uid


def _path(uid):
    return os.path.join(HISTORY_DIR, f"{uid}.json")


def load(uid):
    """All saved chats for this id: {chat_id: {id, title, created, updated, messages}}."""
    try:
        with open(_path(uid), encoding="utf-8") as f:
            return json.load(f)
    except (FileNotFoundError, json.JSONDecodeError):
        return {}


def save(uid, chats):
    """Write all chats for this id (via a temporary file, so a crash can't leave half a file)."""
    os.makedirs(HISTORY_DIR, exist_ok=True)
    tmp = _path(uid) + ".tmp"
    with open(tmp, "w", encoding="utf-8") as f:
        json.dump(chats, f, ensure_ascii=False)
    os.replace(tmp, _path(uid))


def new_chat_id():
    return uuid.uuid4().hex[:12]


def now():
    return datetime.now().isoformat(timespec="seconds")


def title_from(question):
    """A chat's title: its first question, shortened."""
    q = " ".join(question.split())
    return q if len(q) <= 48 else q[:45].rstrip() + "..."


def group_name(updated):
    """Which heading a chat is listed under in the left pane."""
    day = datetime.fromisoformat(updated).date()
    today = datetime.now().date()
    if day == today:
        return "Today"
    if day == today - timedelta(days=1):
        return "Yesterday"
    if day > today - timedelta(days=7):
        return "Previous 7 days"
    if day > today - timedelta(days=30):
        return "Previous 30 days"
    return "Older"


def to_markdown(chat):
    """The chat as a Markdown file, for the Download button."""
    lines = [f"# {chat['title']}", "", f"_Soros Trader Bot · {chat['created'][:10]}_", ""]
    for m in chat["messages"]:
        lines += [f"**{'You' if m['role'] == 'user' else 'Soros Bot'}:**", "", m["content"], ""]
        if m.get("sources"):
            lines += ["Sources: " + "; ".join(s["question"] for s in m["sources"]), ""]
    return "\n".join(lines)
