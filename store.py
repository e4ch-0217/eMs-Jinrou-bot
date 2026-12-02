"""ポイントの保存(SQLite)。サーバーごと・ユーザーごとに残高を持ちます。"""
from __future__ import annotations

import os
import sqlite3
import threading

from points import START_POINTS

DB_PATH = os.getenv("DB_PATH", "jinro.db")


class Store:
    def __init__(self, path: str = DB_PATH):
        self._lock = threading.Lock()
        self.conn = sqlite3.connect(path, check_same_thread=False)
        self.conn.execute(
            "CREATE TABLE IF NOT EXISTS balances ("
            " guild_id INTEGER NOT NULL, user_id INTEGER NOT NULL, balance INTEGER NOT NULL,"
            " PRIMARY KEY (guild_id, user_id))")
        self.conn.execute(
            "CREATE TABLE IF NOT EXISTS seasons ("
            " id INTEGER PRIMARY KEY AUTOINCREMENT, guild_id INTEGER NOT NULL,"
            " created_at TEXT NOT NULL, ranking TEXT NOT NULL)")
        self.conn.execute(
            "CREATE TABLE IF NOT EXISTS used_topic_keys ("
            " guild_id INTEGER NOT NULL, topic_key TEXT NOT NULL,"
            " PRIMARY KEY (guild_id, topic_key))")
        self.conn.execute(
            "CREATE TABLE IF NOT EXISTS plays ("
            " guild_id INTEGER NOT NULL, user_id INTEGER NOT NULL,"
            " PRIMARY KEY (guild_id, user_id))")           # 今シーズンに1試合以上参加した人
        self.conn.execute(
            "CREATE TABLE IF NOT EXISTS season_state ("
            " guild_id INTEGER PRIMARY KEY, name TEXT NOT NULL)")   # 今シーズンの名前
        self.conn.execute(
            "CREATE TABLE IF NOT EXISTS rank_excluded ("
            " guild_id INTEGER NOT NULL, user_id INTEGER NOT NULL,"
            " PRIMARY KEY (guild_id, user_id))")           # ランキングに入れない人(リセットしても残る)
        cols = [r[1] for r in self.conn.execute("PRAGMA table_info(seasons)").fetchall()]
        if "name" not in cols:                           # 以前のシーズンには名前がない
            self.conn.execute("ALTER TABLE seasons ADD COLUMN name TEXT")
        self.conn.commit()

    def used_topics(self, guild_id: int) -> set[str]:
        """ワードウルフで、このサーバーで一度出たお題の名前。"""
        with self._lock:
            rows = self.conn.execute(
                "SELECT topic_key FROM used_topic_keys WHERE guild_id=?", (guild_id,)).fetchall()
        return {r[0] for r in rows}

    def mark_topic_used(self, guild_id: int, topic_key: str) -> None:
        with self._lock:
            self.conn.execute(
                "INSERT OR IGNORE INTO used_topic_keys (guild_id, topic_key) VALUES (?, ?)", (guild_id, topic_key))
            self.conn.commit()

    def reset_topics(self, guild_id: int) -> None:
        with self._lock:
            self.conn.execute("DELETE FROM used_topic_keys WHERE guild_id=?", (guild_id,))
            self.conn.commit()

    def reset_season(self, guild_id: int, record: bool, new_name: str | None = None) -> int:
        """全員の残高を初期値に戻す。record が True なら、リセット前のランキングと名前を seasons に残す。
        new_name は新しいシーズンの名前。今シーズンの参加記録は消す。戻り値は人数。"""
        import datetime
        import json
        with self._lock:
            rows = self.conn.execute(
                "SELECT user_id, balance FROM balances WHERE guild_id=? ORDER BY balance DESC",
                (guild_id,)).fetchall()
            if record:
                old = self.conn.execute(
                    "SELECT name FROM season_state WHERE guild_id=?", (guild_id,)).fetchone()
                ranking = json.dumps([{"user_id": u, "balance": b} for u, b in rows], ensure_ascii=False)
                now = datetime.datetime.now().isoformat(timespec="seconds")
                self.conn.execute(
                    "INSERT INTO seasons (guild_id, created_at, ranking, name) VALUES (?, ?, ?, ?)",
                    (guild_id, now, ranking, old[0] if old else None))
            self.conn.execute(
                "UPDATE balances SET balance=? WHERE guild_id=?", (START_POINTS, guild_id))
            self.conn.execute("DELETE FROM plays WHERE guild_id=?", (guild_id,))
            if new_name is not None:
                self.conn.execute(
                    "INSERT OR REPLACE INTO season_state (guild_id, name) VALUES (?, ?)", (guild_id, new_name))
            self.conn.commit()
        return len(rows)

    def season_name(self, guild_id: int) -> str | None:
        with self._lock:
            row = self.conn.execute(
                "SELECT name FROM season_state WHERE guild_id=?", (guild_id,)).fetchone()
        return row[0] if row else None

    def mark_played(self, guild_id: int, user_id: int) -> None:
        """今シーズンに1試合以上参加した人として、記録する。テスト用の人は記録しない。"""
        if user_id < 0:
            return
        with self._lock:
            self.conn.execute(
                "INSERT OR IGNORE INTO plays (guild_id, user_id) VALUES (?, ?)", (guild_id, user_id))
            self.conn.commit()

    def excluded_ids(self, guild_id: int) -> list[int]:
        """ランキングから外している人のID。"""
        with self._lock:
            rows = self.conn.execute(
                "SELECT user_id FROM rank_excluded WHERE guild_id=? ORDER BY user_id", (guild_id,)).fetchall()
        return [r[0] for r in rows]

    def toggle_excluded(self, guild_id: int, user_id: int) -> bool:
        """ランキングに入れない人を切り替える。戻り値は、切り替えたあとに外れているかどうか。"""
        with self._lock:
            row = self.conn.execute(
                "SELECT 1 FROM rank_excluded WHERE guild_id=? AND user_id=?", (guild_id, user_id)).fetchone()
            if row:
                self.conn.execute("DELETE FROM rank_excluded WHERE guild_id=? AND user_id=?", (guild_id, user_id))
                now = False
            else:
                self.conn.execute("INSERT INTO rank_excluded (guild_id, user_id) VALUES (?, ?)", (guild_id, user_id))
                now = True
            self.conn.commit()
        return now

    def ranking(self, guild_id: int, limit: int) -> list[tuple[int, int]]:
        """今シーズンの上位。参加した人だけ。(user_id, 残高) のリスト。"""
        with self._lock:
            rows = self.conn.execute(
                "SELECT b.user_id, b.balance FROM balances b"
                " JOIN plays p ON p.guild_id=b.guild_id AND p.user_id=b.user_id"
                " WHERE b.guild_id=? AND NOT EXISTS (SELECT 1 FROM rank_excluded x WHERE x.guild_id=b.guild_id AND x.user_id=b.user_id) ORDER BY b.balance DESC LIMIT ?", (guild_id, limit)).fetchall()
        return [(u, b) for u, b in rows]

    def standing(self, guild_id: int, user_id: int) -> tuple[int, int | None]:
        """自分の残高と順位。参加していなければ順位は None。(残高, 順位)"""
        bal = self.balance(guild_id, user_id)
        with self._lock:
            played = self.conn.execute(
                "SELECT 1 FROM plays WHERE guild_id=? AND user_id=?", (guild_id, user_id)).fetchone()
            excluded = self.conn.execute(
                "SELECT 1 FROM rank_excluded WHERE guild_id=? AND user_id=?", (guild_id, user_id)).fetchone()
            if not played or excluded:
                return bal, None
            higher = self.conn.execute(
                "SELECT COUNT(*) FROM balances b JOIN plays p ON p.guild_id=b.guild_id AND p.user_id=b.user_id"
                " WHERE b.guild_id=? AND b.balance > ? AND NOT EXISTS (SELECT 1 FROM rank_excluded x WHERE x.guild_id=b.guild_id AND x.user_id=b.user_id)", (guild_id, bal)).fetchone()[0]
        return bal, higher + 1

    def past_seasons(self, guild_id: int) -> list[tuple[int, str | None, str]]:
        """過去のシーズン(新しい順)。(id, 名前, 終わった日時)。"""
        with self._lock:
            rows = self.conn.execute(
                "SELECT id, name, created_at FROM seasons WHERE guild_id=? ORDER BY id DESC",
                (guild_id,)).fetchall()
        return [(i, n, c) for i, n, c in rows]

    def past_ranking(self, guild_id: int, season_id: int) -> list[tuple[int, int]] | None:
        """過去のシーズンの順位(残高の順)。(user_id, 残高) のリスト。見つからなければ None。"""
        import json
        with self._lock:
            row = self.conn.execute(
                "SELECT ranking FROM seasons WHERE guild_id=? AND id=?", (guild_id, season_id)).fetchone()
        if row is None:
            return None
        return [(d["user_id"], d["balance"]) for d in json.loads(row[0])]

    def balance(self, guild_id: int, user_id: int) -> int:
        if user_id < 0:                          # テスト用の人は、ポイントを保存しない
            return START_POINTS
        with self._lock:
            row = self.conn.execute(
                "SELECT balance FROM balances WHERE guild_id=? AND user_id=?", (guild_id, user_id)).fetchone()
            if row is not None:
                return row[0]
            self.conn.execute(
                "INSERT INTO balances (guild_id, user_id, balance) VALUES (?, ?, ?)",
                (guild_id, user_id, START_POINTS))
            self.conn.commit()
            return START_POINTS

    def add(self, guild_id: int, user_id: int, delta: int) -> int:
        """残高を増減して、新しい残高を返す。"""
        if user_id < 0:
            return START_POINTS
        new = self.balance(guild_id, user_id) + delta
        with self._lock:
            self.conn.execute(
                "UPDATE balances SET balance=? WHERE guild_id=? AND user_id=?", (new, guild_id, user_id))
            self.conn.commit()
        return new
