"""
قاعدة بيانات بوت حماية الجروبات
"""
import sqlite3

DB_PATH = "protection.db"


def init_db():
    conn = sqlite3.connect(DB_PATH)
    c = conn.cursor()
    c.execute("""
        CREATE TABLE IF NOT EXISTS known_groups (
            group_id INTEGER PRIMARY KEY,
            title TEXT
        )
    """)
    c.execute("""
        CREATE TABLE IF NOT EXISTS muted_users (
            user_id INTEGER,
            group_id INTEGER,  -- NULL يعني كتم عام (كل الجروبات)
            PRIMARY KEY (user_id, group_id)
        )
    """)
    c.execute("""
        CREATE TABLE IF NOT EXISTS banned_users (
            user_id INTEGER PRIMARY KEY
        )
    """)
    c.execute("""
        CREATE TABLE IF NOT EXISTS developers (
            user_id INTEGER PRIMARY KEY,
            level TEXT  -- 'primary' أو 'secondary'
        )
    """)
    c.execute("""
        CREATE TABLE IF NOT EXISTS settings (
            key TEXT PRIMARY KEY,
            value TEXT
        )
    """)
    c.execute("""
        CREATE TABLE IF NOT EXISTS canned_replies (
            keyword TEXT PRIMARY KEY,
            response TEXT
        )
    """)
    conn.commit()
    conn.close()


# ---------- المطورين ----------
def set_primary_developer(user_id):
    conn = sqlite3.connect(DB_PATH)
    c = conn.cursor()
    c.execute("DELETE FROM developers WHERE level='primary'")
    c.execute("INSERT OR REPLACE INTO developers (user_id, level) VALUES (?, 'primary')", (user_id,))
    conn.commit()
    conn.close()


def add_secondary_developer(user_id):
    conn = sqlite3.connect(DB_PATH)
    c = conn.cursor()
    c.execute("INSERT OR REPLACE INTO developers (user_id, level) VALUES (?, 'secondary')", (user_id,))
    conn.commit()
    conn.close()


def remove_developer(user_id):
    conn = sqlite3.connect(DB_PATH)
    c = conn.cursor()
    c.execute("DELETE FROM developers WHERE user_id=? AND level='secondary'", (user_id,))
    conn.commit()
    conn.close()


def clear_secondary_developers():
    conn = sqlite3.connect(DB_PATH)
    c = conn.cursor()
    c.execute("DELETE FROM developers WHERE level='secondary'")
    conn.commit()
    conn.close()


def get_primary_developer():
    conn = sqlite3.connect(DB_PATH)
    c = conn.cursor()
    c.execute("SELECT user_id FROM developers WHERE level='primary'")
    row = c.fetchone()
    conn.close()
    return row[0] if row else None


def is_developer(user_id):
    """رجع True لو الشخص مطور أساسي أو ثانوي"""
    conn = sqlite3.connect(DB_PATH)
    c = conn.cursor()
    c.execute("SELECT 1 FROM developers WHERE user_id=?", (user_id,))
    row = c.fetchone()
    conn.close()
    return row is not None


def is_primary_developer(user_id):
    return get_primary_developer() == user_id


def get_all_developers():
    conn = sqlite3.connect(DB_PATH)
    c = conn.cursor()
    c.execute("SELECT user_id, level FROM developers")
    rows = c.fetchall()
    conn.close()
    return rows


# ---------- الإعدادات (تفعيل/تعطيل البوت، الترحيب، بيانات المطور) ----------
def set_setting(key, value):
    conn = sqlite3.connect(DB_PATH)
    c = conn.cursor()
    c.execute("INSERT INTO settings (key, value) VALUES (?, ?) "
              "ON CONFLICT(key) DO UPDATE SET value=excluded.value", (key, value))
    conn.commit()
    conn.close()


def get_setting(key, default=None):
    conn = sqlite3.connect(DB_PATH)
    c = conn.cursor()
    c.execute("SELECT value FROM settings WHERE key=?", (key,))
    row = c.fetchone()
    conn.close()
    return row[0] if row else default


# ---------- الردود الجاهزة ----------
def add_canned_reply(keyword, response):
    conn = sqlite3.connect(DB_PATH)
    c = conn.cursor()
    c.execute("INSERT INTO canned_replies (keyword, response) VALUES (?, ?) "
              "ON CONFLICT(keyword) DO UPDATE SET response=excluded.response", (keyword, response))
    conn.commit()
    conn.close()


def delete_canned_reply(keyword):
    conn = sqlite3.connect(DB_PATH)
    c = conn.cursor()
    c.execute("DELETE FROM canned_replies WHERE keyword=?", (keyword,))
    conn.commit()
    conn.close()


def get_canned_reply(keyword):
    conn = sqlite3.connect(DB_PATH)
    c = conn.cursor()
    c.execute("SELECT response FROM canned_replies WHERE keyword=?", (keyword,))
    row = c.fetchone()
    conn.close()
    return row[0] if row else None


def get_all_canned_replies():
    conn = sqlite3.connect(DB_PATH)
    c = conn.cursor()
    c.execute("SELECT keyword, response FROM canned_replies")
    rows = c.fetchall()
    conn.close()
    return rows


# ---------- إحصائيات ----------
def get_stats():
    conn = sqlite3.connect(DB_PATH)
    c = conn.cursor()
    c.execute("SELECT COUNT(*) FROM known_groups")
    groups = c.fetchone()[0]
    c.execute("SELECT COUNT(DISTINCT user_id) FROM muted_users")
    muted = c.fetchone()[0]
    c.execute("SELECT COUNT(*) FROM banned_users")
    banned = c.fetchone()[0]
    conn.close()
    return {"groups": groups, "muted": muted, "banned": banned}
def add_known_group(group_id, title):
    conn = sqlite3.connect(DB_PATH)
    c = conn.cursor()
    c.execute("INSERT OR REPLACE INTO known_groups (group_id, title) VALUES (?, ?)", (group_id, title))
    conn.commit()
    conn.close()


def remove_known_group(group_id):
    conn = sqlite3.connect(DB_PATH)
    c = conn.cursor()
    c.execute("DELETE FROM known_groups WHERE group_id=?", (group_id,))
    conn.commit()
    conn.close()


def get_all_known_groups():
    conn = sqlite3.connect(DB_PATH)
    c = conn.cursor()
    c.execute("SELECT group_id FROM known_groups")
    rows = [r[0] for r in c.fetchall()]
    conn.close()
    return rows


# ---------- الكتم ----------
def mute_user(user_id, group_id=None):
    conn = sqlite3.connect(DB_PATH)
    c = conn.cursor()
    c.execute("INSERT OR IGNORE INTO muted_users (user_id, group_id) VALUES (?, ?)", (user_id, group_id))
    conn.commit()
    conn.close()


def unmute_user(user_id, group_id=None):
    conn = sqlite3.connect(DB_PATH)
    c = conn.cursor()
    if group_id is None:
        c.execute("DELETE FROM muted_users WHERE user_id=? AND group_id IS NULL", (user_id,))
    else:
        c.execute("DELETE FROM muted_users WHERE user_id=? AND group_id=?", (user_id, group_id))
    conn.commit()
    conn.close()


def is_muted(user_id, group_id):
    """رجع True لو الشخص متكتم إما عام أو في الجروب ده تحديدًا"""
    conn = sqlite3.connect(DB_PATH)
    c = conn.cursor()
    c.execute(
        "SELECT 1 FROM muted_users WHERE user_id=? AND (group_id IS NULL OR group_id=?)",
        (user_id, group_id)
    )
    row = c.fetchone()
    conn.close()
    return row is not None


# ---------- الحظر ----------
def ban_user_global(user_id):
    conn = sqlite3.connect(DB_PATH)
    c = conn.cursor()
    c.execute("INSERT OR IGNORE INTO banned_users (user_id) VALUES (?)", (user_id,))
    conn.commit()
    conn.close()


def unban_user_global(user_id):
    conn = sqlite3.connect(DB_PATH)
    c = conn.cursor()
    c.execute("DELETE FROM banned_users WHERE user_id=?", (user_id,))
    conn.commit()
    conn.close()


def is_banned(user_id):
    conn = sqlite3.connect(DB_PATH)
    c = conn.cursor()
    c.execute("SELECT 1 FROM banned_users WHERE user_id=?", (user_id,))
    row = c.fetchone()
    conn.close()
    return row is not None
