"""
chat_history.py - Saves the Ask the Bot conversations, so the left pane can list them.

Each browser gets a random id, kept in a cookie (soros_bot_uid, for one year). Its chats are
saved in chat_history/<id>.json, so they survive a page refresh and a restart of the app.
The cookie works on Streamlit Community Cloud too, where the app runs inside a frame and the
page address is not reliable. Older links with ?u=<id> still open that id's chats.

Note: on Streamlit Community Cloud the files are deleted when the app restarts or redeploys.
"""
import json
import os
import re
import uuid
from datetime import datetime, timedelta

import streamlit as st

HISTORY_DIR = "chat_history"
COOKIE = "soros_bot_uid"
COOKIE_DAYS = 365
_VALID_ID = re.compile(r"[0-9a-f]{32}")


def _valid(value):
    return bool(value) and bool(_VALID_ID.fullmatch(value))


def user_id():
    """This browser's id. Found once per session: from an old ?u= link, else the cookie, else new."""
    uid = st.session_state.get("chat_uid")
    if not uid:
        from_link = st.query_params.get("u")
        from_cookie = st.context.cookies.get(COOKIE)
        uid = next((v for v in (from_link, from_cookie) if _valid(v)), None) or uuid.uuid4().hex
        st.session_state.chat_uid = uid
    if "u" in st.query_params:
        del st.query_params["u"]  # the id lives in the cookie now, not in the address
    # Written on every run, not only when missing: if this hidden element appeared on one run and not
    # the next, the page would shift and Streamlit would rebuild it (tabs would jump back to the first).
    # Writing it again also keeps the cookie from expiring.
    with st.container(key="uid_cookie"):
        _write_cookie(uid)
    return uid


def _write_cookie(uid):
    """Store the id in this browser (a tiny hidden script; Streamlit has no cookie-setting API)."""
    st.html(
        "<script>document.cookie = '" + COOKIE + "=" + uid + "; max-age=" + str(COOKIE_DAYS * 86400)
        + "; path=/; SameSite=Lax' + (location.protocol === 'https:' ? '; Secure' : '');</script>",
        unsafe_allow_javascript=True,
    )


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
