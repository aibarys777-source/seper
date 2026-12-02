import os
import sqlite3
from datetime import datetime
from functools import wraps
from pathlib import Path

from flask import (
    Flask,
    abort,
    flash,
    g,
    redirect,
    render_template_string,
    request,
    session,
    url_for,
)
from werkzeug.security import check_password_hash, generate_password_hash

BASE_DIR = Path(__file__).resolve().parent
DB_PATH = Path(os.environ.get("DB_PATH", BASE_DIR / "messagelens.db"))

app = Flask(__name__)
app.secret_key = os.environ.get(
    "SECRET_KEY", "messagelens-case41-secret-key-2026"
)

DEMO_PASSWORD = "MessageLens-Demo-2026"

BASE_HTML = """<!DOCTYPE html>
<html lang="ru">
<head>
  <meta charset="UTF-8">
  <meta name="viewport" content="width=device-width, initial-scale=1.0">
  <title>{{ title or "MessageLens" }}</title>
  <style>
    * { box-sizing: border-box; }
    body {
      margin: 0;
      font-family: system-ui, -apple-system, BlinkMacSystemFont, "Segoe UI", Roboto, sans-serif;
      background: #0f172a;
      color: #e2e8f0;
      line-height: 1.5;
    }
    header {
      background: #1e293b;
      border-bottom: 1px solid #334155;
      padding: 14px 24px;
      display: flex;
      flex-wrap: wrap;
      justify-content: space-between;
      align-items: center;
      gap: 12px;
    }
    .brand { font-weight: 700; font-size: 18px; color: #38bdf8; text-decoration: none; }
    nav { display: flex; flex-wrap: wrap; gap: 10px; align-items: center; }
    nav a, .btn {
      color: #e2e8f0;
      background: #334155;
      text-decoration: none;
      padding: 6px 12px;
      border-radius: 6px;
      border: none;
      font-size: 14px;
      cursor: pointer;
    }
    nav a:hover, .btn:hover { background: #475569; }
    .btn-primary { background: #0284c7; color: #fff; }
    .btn-primary:hover { background: #0369a1; }
    .btn-danger { background: #dc2626; color: #fff; }
    .btn-danger:hover { background: #b91c1c; }
    main { max-width: 960px; margin: 28px auto; padding: 0 20px; }
    .card {
      background: #1e293b;
      border: 1px solid #334155;
      border-radius: 10px;
      padding: 20px;
      margin-bottom: 18px;
    }
    .msg-item {
      border-bottom: 1px solid #334155;
      padding: 12px 0;
    }
    .msg-item:last-child { border-bottom: none; }
    .badge {
      display: inline-block;
      padding: 2px 8px;
      border-radius: 999px;
      font-size: 12px;
      background: #0f172a;
      color: #38bdf8;
      border: 1px solid #334155;
    }
    .badge-warn { color: #fbbf24; border-color: #92400e; }
    input[type="text"], input[type="password"], textarea {
      width: 100%;
      padding: 10px 12px;
      margin: 6px 0 14px;
      border-radius: 6px;
      border: 1px solid #475569;
      background: #0f172a;
      color: #f8fafc;
      font-size: 14px;
    }
    .alert {
      padding: 10px 14px;
      border-radius: 8px;
      margin-bottom: 16px;
      background: #0f172a;
      border: 1px solid #38bdf8;
    }
    table { width: 100%; border-collapse: collapse; font-size: 14px; }
    th, td { text-align: left; padding: 10px; border-bottom: 1px solid #334155; }
    th { color: #94a3b8; }
  </style>
</head>
<body>
  <header>
    <a class="brand" href="/">MessageLens · Case 41</a>
    {% if current_user %}
      <nav>
        <span class="badge">{{ current_user["username"] }} ({{ current_user["role"] }})</span>
        <a href="/member/">Member</a>
        <a href="/other/">Other</a>
        <a href="/manager/">Manager</a>
        <a href="/auditor/">Auditor</a>
        <a href="/audit/">Audit Log</a>
        <a href="/logout/">Выйти</a>
      </nav>
    {% endif %}
  </header>
  <main>
    {% for msg in get_flashed_messages() %}
      <div class="alert">{{ msg }}</div>
    {% endfor %}
    {{ body_html | safe }}
  </main>
</body>
</html>"""

LOGIN_BODY = """
<div class="card" style="max-width: 440px; margin: 24px auto;">
  <h2>Вход в MessageLens</h2>
  <form method="post">
    <label for="username">Логин</label>
    <input type="text" id="username" name="username" required autofocus>

    <label for="password">Пароль</label>
    <input type="password" id="password" name="password" required>

    <button type="submit" class="btn btn-primary" style="width: 100%;">Войти</button>
  </form>
  <p style="margin-top: 16px; font-size: 13px; color: #94a3b8;">
    Демо-аккаунты: <code>member</code>, <code>other</code>, <code>manager</code>, <code>auditor</code><br>
    Пароль: <code>MessageLens-Demo-2026</code>
  </p>
</div>
"""

MEMBER_BODY = """
<div class="card">
  <h2>Раздел участника (Member)</h2>
  <p style="color: #94a3b8;">Создание сообщений и просмотр доступных записей.</p>
  <form method="post">
    <label for="title">Заголовок</label>
    <input type="text" id="title" name="title" required>

    <label for="body">Текст сообщения</label>
    <textarea id="body" name="body" rows="3" required></textarea>

    <label style="display: flex; align-items: center; gap: 8px; margin-bottom: 14px;">
      <input type="checkbox" name="is_confidential">
      <span>Конфиденциальное сообщение</span>
    </label>

    <button type="submit" class="btn btn-primary">Отправить</button>
  </form>
</div>

<div class="card">
  <h3>Доступные сообщения</h3>
  {% for item in items %}
    <div class="msg-item">
      <strong>{{ item["title"] }}</strong>
      {% if item["is_confidential"] %}<span class="badge badge-warn">Confidential</span>{% endif %}
      <div style="color: #94a3b8; font-size: 13px;">Автор: {{ item["author"] }} · {{ item["created_at"] }}</div>
      <p style="margin: 6px 0 0;">{{ item["body"] }}</p>
    </div>
  {% else %}
    <p style="color: #94a3b8;">Сообщений пока нет.</p>
  {% endfor %}
</div>
"""

OTHER_BODY = """
<div class="card">
  <h2>Раздел внешней/ограниченной роли (Other)</h2>
  <p style="color: #94a3b8;">Отображаются только публичные сообщения без пометки конфиденциальности.</p>
  {% for item in items %}
    <div class="msg-item">
      <strong>{{ item["title"] }}</strong>
      <div style="color: #94a3b8; font-size: 13px;">Автор: {{ item["author"] }} · {{ item["created_at"] }}</div>
      <p style="margin: 6px 0 0;">{{ item["body"] }}</p>
    </div>
  {% else %}
    <p style="color: #94a3b8;">Публичных сообщений пока нет.</p>
  {% endfor %}
</div>
"""

MANAGER_BODY = """
<div class="card">
  <h2>Панель руководителя (Manager)</h2>
  <p style="color: #94a3b8;">Управление сообщениями и просмотр ролей пользователей.</p>
  {% for item in items %}
    <div class="msg-item" style="display: flex; justify-content: space-between; align-items: flex-start; gap: 12px;">
      <div>
        <strong>{{ item["title"] }}</strong>
        {% if item["is_confidential"] %}<span class="badge badge-warn">Confidential</span>{% endif %}
        <div style="color: #94a3b8; font-size: 13px;">Автор: {{ item["author"] }} · {{ item["created_at"] }}</div>
        <p style="margin: 6px 0 0;">{{ item["body"] }}</p>
      </div>
      <form method="post">
        <input type="hidden" name="delete_id" value="{{ item['id'] }}">
        <button type="submit" class="btn btn-danger">Удалить</button>
      </form>
    </div>
  {% else %}
    <p style="color: #94a3b8;">Сообщений нет.</p>
  {% endfor %}
</div>

<div class="card">
  <h3>Пользователи и роли</h3>
  <table>
    <thead>
      <tr><th>Пользователь</th><th>Роль</th></tr>
    </thead>
    <tbody>
      {% for u in users %}
        <tr><td>{{ u["username"] }}</td><td><span class="badge">{{ u["role"] }}</span></td></tr>
      {% endfor %}
    </tbody>
  </table>
</div>
"""

AUDITOR_BODY = """
<div class="card">
  <h2>{{ heading }}</h2>
  <p style="color: #94a3b8;">{{ subtitle }}</p>
  <table>
    <thead>
      <tr>
        {% if show_id %}<th>ID</th>{% endif %}
        <th>Время</th>
        <th>Пользователь</th>
        <th>Роль</th>
        <th>Действие</th>
        <th>Детали</th>
      </tr>
    </thead>
    <tbody>
      {% for log in logs %}
        <tr>
          {% if show_id %}<td>{{ log["id"] }}</td>{% endif %}
          <td>{{ log["created_at"] }}</td>
          <td>{{ log["actor"] or "system" }}</td>
          <td><span class="badge">{{ log["role_snapshot"] or "-" }}</span></td>
          <td>{{ log["action"] }}</td>
          <td>{{ log["details"] }}</td>
        </tr>
      {% else %}
        <tr><td colspan="{{ 6 if show_id else 5 }}" style="color: #94a3b8;">Записей пока нет.</td></tr>
      {% endfor %}
    </tbody>
  </table>
</div>
"""

ERROR_BODY = """
<div class="card" style="max-width: 520px; margin: 32px auto; text-align: center;">
  <h2 style="color: {{ color }};">{{ code }} — {{ heading }}</h2>
  <p style="color: #94a3b8;">{{ description }}</p>
  <a href="/" class="btn btn-primary">Вернуться на главную</a>
</div>
"""


def get_db():
    if "db" not in g:
        DB_PATH.parent.mkdir(parents=True, exist_ok=True)
        conn = sqlite3.connect(DB_PATH)
        conn.row_factory = sqlite3.Row
        g.db = conn
    return g.db


@app.teardown_appcontext
def close_db(error=None):
    db = g.pop("db", None)
    if db is not None:
        db.close()


def init_db():
    DB_PATH.parent.mkdir(parents=True, exist_ok=True)
    conn = sqlite3.connect(DB_PATH)
    conn.row_factory = sqlite3.Row
    cur = conn.cursor()

    cur.executescript(
        """
        CREATE TABLE IF NOT EXISTS users (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            username TEXT UNIQUE NOT NULL,
            password_hash TEXT NOT NULL,
            role TEXT NOT NULL DEFAULT 'member'
        );

        CREATE TABLE IF NOT EXISTS messages (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            author_id INTEGER NOT NULL,
            title TEXT NOT NULL,
            body TEXT NOT NULL,
            is_confidential INTEGER NOT NULL DEFAULT 0,
            created_at TEXT NOT NULL,
            FOREIGN KEY (author_id) REFERENCES users (id)
        );

        CREATE TABLE IF NOT EXISTS audit_logs (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            actor_id INTEGER,
            role_snapshot TEXT NOT NULL DEFAULT 'anonymous',
            action TEXT NOT NULL,
            details TEXT NOT NULL DEFAULT '',
            created_at TEXT NOT NULL,
            FOREIGN KEY (actor_id) REFERENCES users (id)
        );
        """
    )

    now_str = datetime.now().strftime("%d.%m.%Y %H:%M:%S")
    pw_hash = generate_password_hash(DEMO_PASSWORD)

    demo_accounts = [
        ("member", "member"),
        ("other", "other"),
        ("manager", "manager"),
        ("auditor", "auditor"),
    ]
    for username, role in demo_accounts:
        cur.execute(
            """
            INSERT INTO users (username, password_hash, role)
            VALUES (?, ?, ?)
            ON CONFLICT(username) DO UPDATE SET
                password_hash = excluded.password_hash,
                role = excluded.role
            """,
            (username, pw_hash, role),
        )

    user_ids = {
        row["username"]: row["id"]
        for row in cur.execute("SELECT id, username FROM users").fetchall()
    }

    msg_count = cur.execute("SELECT COUNT(*) AS cnt FROM messages").fetchone()["cnt"]
    if msg_count == 0:
        cur.executemany(
            """
            INSERT INTO messages (author_id, title, body, is_confidential, created_at)
            VALUES (?, ?, ?, ?, ?)
            """,
            [
                (
                    user_ids["member"],
                    "Статус задачи по кейсу 41",
                    "Приложение MessageLens запущено и готово к проверке прав ролей.",
                    0,
                    now_str,
                ),
                (
                    user_ids["manager"],
                    "Внутренняя заметка руководителя",
                    "Конфиденциальное сообщение для авторизованных сотрудников.",
                    1,
                    now_str,
                ),
                (
                    user_ids["other"],
                    "Внешний комментарий",
                    "Публичное сообщение для проверки ограниченного доступа роли other.",
                    0,
                    now_str,
                ),
            ],
        )

    log_count = cur.execute("SELECT COUNT(*) AS cnt FROM audit_logs").fetchone()["cnt"]
    if log_count == 0:
        cur.execute(
            """
            INSERT INTO audit_logs (actor_id, role_snapshot, action, details, created_at)
            VALUES (?, ?, ?, ?, ?)
            """,
            (
                user_ids["manager"],
                "manager",
                "seed_demo",
                "Инициализированы демо-аккаунты и тестовые данные.",
                now_str,
            ),
        )

    conn.commit()
    conn.close()


init_db()


def current_user():
    uid = session.get("user_id")
    if not uid:
        return None
    row = (
        get_db()
        .execute("SELECT id, username, role FROM users WHERE id = ?", (uid,))
        .fetchone()
    )
    return row


def log_action(user, action, details=""):
    now_str = datetime.now().strftime("%d.%m.%Y %H:%M:%S")
    actor_id = user["id"] if user else None
    role_snapshot = user["role"] if user else "anonymous"
    db = get_db()
    db.execute(
        """
        INSERT INTO audit_logs (actor_id, role_snapshot, action, details, created_at)
        VALUES (?, ?, ?, ?, ?)
        """,
        (actor_id, role_snapshot, action, details, now_str),
    )
    db.commit()


def render_page(body_html, title="MessageLens"):
    return render_template_string(
        BASE_HTML,
        title=title,
        body_html=body_html,
        current_user=current_user(),
    )


def login_required(fn):
    @wraps(fn)
    def wrapper(*args, **kwargs):
        if not current_user():
            return redirect(url_for("login"))
        return fn(*args, **kwargs)

    return wrapper


def forbidden_page():
    html = render_template_string(
        ERROR_BODY,
        code="403",
        heading="Доступ запрещён",
        color="#f87171",
        description="У вашей роли недостаточно прав для просмотра этого раздела.",
    )
    return render_page(html, title="403 Доступ запрещён"), 403


@app.errorhandler(404)
def not_found(error):
    html = render_template_string(
        ERROR_BODY,
        code="404",
        heading="Страница не найдена",
        color="#fbbf24",
        description="Запрошенный адрес не существует.",
    )
    return render_page(html, title="404 Страница не найдена"), 404


@app.route("/login/", methods=["GET", "POST"])
def login():
    user = current_user()
    if user:
        return redirect(url_for("dashboard"))

    if request.method == "POST":
        username = request.form.get("username", "").strip()
        password = request.form.get("password", "")
        row = (
            get_db()
            .execute(
                "SELECT id, username, password_hash, role FROM users WHERE username = ?",
                (username,),
            )
            .fetchone()
        )
        if row and check_password_hash(row["password_hash"], password):
            session["user_id"] = row["id"]
            log_action(row, "login", f"Вход пользователя {row['username']}")
            return redirect(url_for("dashboard"))
        flash("Неверный логин или пароль.")

    return render_page(LOGIN_BODY, title="Вход — MessageLens")


@app.route("/logout/")
@login_required
def logout():
    user = current_user()
    log_action(user, "logout", f"Выход пользователя {user['username']}")
    session.pop("user_id", None)
    return redirect(url_for("login"))


@app.route("/")
@login_required
def dashboard():
    role = current_user()["role"]
    if role == "manager":
        return redirect(url_for("manager_home"))
    if role == "auditor":
        return redirect(url_for("auditor_home"))
    if role == "other":
        return redirect(url_for("other_home"))
    return redirect(url_for("member_home"))


@app.route("/member/", methods=["GET", "POST"])
@login_required
def member_home():
    user = current_user()
    if user["role"] not in ("member", "manager", "auditor"):
        log_action(user, "access_denied", "Попытка открыть /member/")
        return forbidden_page()

    db = get_db()
    if request.method == "POST":
        title = request.form.get("title", "").strip()
        body = request.form.get("body", "").strip()
        is_confidential = 1 if request.form.get("is_confidential") == "on" else 0
        if title and body:
            now_str = datetime.now().strftime("%d.%m.%Y %H:%M:%S")
            cur = db.execute(
                """
                INSERT INTO messages (author_id, title, body, is_confidential, created_at)
                VALUES (?, ?, ?, ?, ?)
                """,
                (user["id"], title, body, is_confidential, now_str),
            )
            db.commit()
            log_action(user, "create_message", f"Создано сообщение #{cur.lastrowid}: {title}")
            flash("Сообщение добавлено.")
            return redirect(url_for("member_home"))
        flash("Заполните заголовок и текст сообщения.")

    items = db.execute(
        """
        SELECT m.id, m.title, m.body, m.is_confidential, m.created_at, u.username AS author
        FROM messages m
        JOIN users u ON u.id = m.author_id
        WHERE m.is_confidential = 0 OR m.author_id = ?
        ORDER BY m.id DESC
        """,
        (user["id"],),
    ).fetchall()

    body = render_template_string(MEMBER_BODY, items=items)
    return render_page(body, title="Member — MessageLens")


@app.route("/other/")
@login_required
def other_home():
    user = current_user()
    if user["role"] not in ("other", "manager", "auditor"):
        log_action(user, "access_denied", "Попытка открыть /other/")
        return forbidden_page()

    items = (
        get_db()
        .execute(
            """
            SELECT m.id, m.title, m.body, m.is_confidential, m.created_at, u.username AS author
            FROM messages m
            JOIN users u ON u.id = m.author_id
            WHERE m.is_confidential = 0
            ORDER BY m.id DESC
            """
        )
        .fetchall()
    )
    body = render_template_string(OTHER_BODY, items=items)
    return render_page(body, title="Other — MessageLens")


@app.route("/manager/", methods=["GET", "POST"])
@login_required
def manager_home():
    user = current_user()
    if user["role"] != "manager":
        log_action(user, "access_denied", "Попытка открыть /manager/")
        return forbidden_page()

    db = get_db()
    if request.method == "POST":
        delete_id = request.form.get("delete_id")
        if delete_id:
            row = db.execute("SELECT id, title FROM messages WHERE id = ?", (delete_id,)).fetchone()
            if row:
                db.execute("DELETE FROM messages WHERE id = ?", (delete_id,))
                db.commit()
                log_action(user, "delete_message", f"Удалено сообщение #{delete_id}: {row['title']}")
                flash(f"Сообщение «{row['title']}» удалено.")
            return redirect(url_for("manager_home"))

    items = db.execute(
        """
        SELECT m.id, m.title, m.body, m.is_confidential, m.created_at, u.username AS author
        FROM messages m
        JOIN users u ON u.id = m.author_id
        ORDER BY m.id DESC
        """
    ).fetchall()
    users = db.execute("SELECT username, role FROM users ORDER BY id ASC").fetchall()

    body = render_template_string(MANAGER_BODY, items=items, users=users)
    return render_page(body, title="Manager — MessageLens")


@app.route("/auditor/")
@login_required
def auditor_home():
    user = current_user()
    if user["role"] not in ("auditor", "manager"):
        log_action(user, "access_denied", "Попытка открыть /auditor/")
        return forbidden_page()

    logs = (
        get_db()
        .execute(
            """
            SELECT a.id, a.role_snapshot, a.action, a.details, a.created_at, u.username AS actor
            FROM audit_logs a
            LEFT JOIN users u ON u.id = a.actor_id
            ORDER BY a.id DESC
            LIMIT 100
            """
        )
        .fetchall()
    )
    body = render_template_string(
        AUDITOR_BODY,
        heading="Панель аудитора (Auditor)",
        subtitle="Просмотр журнала действий и активности пользователей.",
        logs=logs,
        show_id=False,
    )
    return render_page(body, title="Auditor — MessageLens")


@app.route("/audit/")
@login_required
def audit_logs():
    user = current_user()
    if user["role"] not in ("auditor", "manager"):
        log_action(user, "access_denied", "Попытка открыть /audit/")
        return forbidden_page()

    logs = (
        get_db()
        .execute(
            """
            SELECT a.id, a.role_snapshot, a.action, a.details, a.created_at, u.username AS actor
            FROM audit_logs a
            LEFT JOIN users u ON u.id = a.actor_id
            ORDER BY a.id DESC
            LIMIT 200
            """
        )
        .fetchall()
    )
    body = render_template_string(
        AUDITOR_BODY,
        heading="Полный аудит-лог (/audit/)",
        subtitle="Расширенный журнал событий системы.",
        logs=logs,
        show_id=True,
    )
    return render_page(body, title="Audit Log — MessageLens")


if __name__ == "__main__":
    app.run(host="0.0.0.0", port=int(os.environ.get("PORT", 5000)), debug=True)
