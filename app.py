from __future__ import annotations

import hashlib
import json
import uuid
from datetime import date
from pathlib import Path

from flask import Flask, redirect, render_template, request, session, url_for


BASE_DIR = Path(__file__).resolve().parent
DATA_FILE = BASE_DIR / "data" / "newspulse.json"

app = Flask(__name__)
app.secret_key = "newspulse-demo-secret"


SEED_ARTICLES = [
    {"id": "a1", "title": "Cities redesign heat shelters as summer arrives early", "section": "India", "author": "Ananya Rao", "read": 6, "priority": "Lead", "saved": True, "summary": "Urban teams test shaded transit stops, cooling centers, and water kiosks before peak heat weeks."},
    {"id": "a2", "title": "Markets close higher after technology and banking rally", "section": "Business", "author": "Dev Menon", "read": 4, "priority": "Brief", "saved": False, "summary": "Analysts expect volatility to continue as earnings season enters its final stretch."},
    {"id": "a3", "title": "Space researchers release new lunar mineral map", "section": "Science", "author": "Nila Iyer", "read": 5, "priority": "Feature", "saved": False, "summary": "The high-resolution dataset could shape future rover landing decisions."},
    {"id": "a4", "title": "Independent films find new life through campus screenings", "section": "Culture", "author": "R. Krishnan", "read": 7, "priority": "Opinion", "saved": True, "summary": "Student collectives are building audiences for regional cinema outside multiplex chains."},
    {"id": "a5", "title": "Data privacy bill debate returns to committee", "section": "Politics", "author": "Maya Thomas", "read": 8, "priority": "Lead", "saved": False, "summary": "Lawmakers are expected to revisit consent, portability, and enforcement powers."},
    {"id": "a6", "title": "New training cycle begins for national athletics camp", "section": "Sports", "author": "Kabir Shah", "read": 3, "priority": "Brief", "saved": False, "summary": "Coaches say recovery data will drive the first six weeks of preparation."},
]


def default_store() -> dict:
    return {"users": {}, "articles": {}}


def load_store() -> dict:
    if not DATA_FILE.exists():
        return default_store()
    store = json.loads(DATA_FILE.read_text(encoding="utf-8"))
    store.setdefault("users", {})
    store.setdefault("articles", {})
    return store


def save_store(store: dict) -> None:
    DATA_FILE.parent.mkdir(exist_ok=True)
    DATA_FILE.write_text(json.dumps(store, indent=2), encoding="utf-8")


def password_hash(password: str) -> str:
    return hashlib.sha256(password.encode("utf-8")).hexdigest()


def current_user() -> dict | None:
    user_id = session.get("user_id")
    if not user_id:
        return None
    return load_store()["users"].get(user_id)


def articles_for(user_id: str) -> list[dict]:
    store = load_store()
    if user_id not in store["articles"]:
        store["articles"][user_id] = json.loads(json.dumps(SEED_ARTICLES))
        save_store(store)
    return store["articles"][user_id]


def save_articles(user_id: str, articles: list[dict]) -> None:
    store = load_store()
    store["articles"][user_id] = articles
    save_store(store)


@app.route("/", methods=["GET", "POST"])
def login():
    if current_user():
        return redirect(url_for("dashboard"))

    message = ""
    mode = request.form.get("mode", "login")

    if request.method == "POST":
        store = load_store()
        email = request.form.get("email", "").strip().lower()
        password = request.form.get("password", "")
        name = request.form.get("name", "").strip()

        if not email or not password:
            message = "Email and password are required."
        elif mode == "register":
            if not name:
                message = "Name is required."
            elif any(user["email"] == email for user in store["users"].values()):
                message = "That account already exists."
            else:
                user_id = uuid.uuid4().hex
                store["users"][user_id] = {"id": user_id, "name": name, "email": email, "password_hash": password_hash(password)}
                store["articles"][user_id] = json.loads(json.dumps(SEED_ARTICLES))
                save_store(store)
                session["user_id"] = user_id
                return redirect(url_for("dashboard"))
        else:
            user = next((candidate for candidate in store["users"].values() if candidate["email"] == email), None)
            if not user or user["password_hash"] != password_hash(password):
                message = "Account not found. Create one first."
            else:
                session["user_id"] = user["id"]
                return redirect(url_for("dashboard"))

    return render_template("login.html", message=message, mode=mode)


@app.route("/dashboard")
def dashboard():
    user = current_user()
    if not user:
        return redirect(url_for("login"))

    articles = articles_for(user["id"])
    section = request.args.get("section", "All")
    query = request.args.get("q", "").strip().lower()
    saved_only = request.args.get("saved") == "1"

    filtered = [
        article
        for article in articles
        if (section == "All" or article["section"] == section)
        and (not saved_only or article["saved"])
        and (not query or query in f"{article['title']} {article['summary']} {article['author']}".lower())
    ]
    sections = ["All", *sorted({article["section"] for article in articles})]
    lead = next((article for article in filtered if article["priority"] == "Lead"), filtered[0] if filtered else None)
    side_articles = [article for article in filtered if not lead or article["id"] != lead["id"]]
    saved_count = sum(1 for article in articles if article["saved"])
    read_minutes = sum(article["read"] for article in articles)

    return render_template(
        "dashboard.html",
        user=user,
        articles=filtered,
        lead=lead,
        side_articles=side_articles,
        sections=sections,
        section=section,
        query=query,
        saved_only=saved_only,
        saved_count=saved_count,
        read_minutes=read_minutes,
        today=date.today().strftime("%A, %B %d, %Y"),
    )


@app.route("/article/add", methods=["POST"])
def add_article():
    user = current_user()
    if not user:
        return redirect(url_for("login"))

    articles = articles_for(user["id"])
    articles.insert(
        0,
        {
            "id": uuid.uuid4().hex,
            "title": request.form.get("title", "Untitled bulletin").strip(),
            "section": request.form.get("section", "General").strip(),
            "author": request.form.get("author", "Desk").strip(),
            "read": int(request.form.get("read", 4)),
            "priority": request.form.get("priority", "Brief"),
            "saved": False,
            "summary": request.form.get("summary", "No summary yet.").strip(),
        },
    )
    save_articles(user["id"], articles)
    return redirect(url_for("dashboard"))


@app.route("/article/<article_id>/<action>", methods=["POST"])
def article_action(article_id: str, action: str):
    user = current_user()
    if not user:
        return redirect(url_for("login"))

    articles = articles_for(user["id"])
    for article in articles:
        if article["id"] != article_id:
            continue
        if action == "save":
            article["saved"] = not article["saved"]
        elif action == "lead":
            article["priority"] = "Lead"
        elif action == "delete":
            articles = [item for item in articles if item["id"] != article_id]
        break

    save_articles(user["id"], articles)
    return redirect(request.referrer or url_for("dashboard"))


@app.route("/logout", methods=["POST"])
def logout():
    session.clear()
    return redirect(url_for("login"))


if __name__ == "__main__":
    app.run(debug=True, port=5184)
