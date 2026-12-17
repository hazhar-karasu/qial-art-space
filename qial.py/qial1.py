from pathlib import Path
from urllib.parse import urlparse, parse_qs
from uuid import uuid4
import os
import re

from fastapi import FastAPI, Request, Form, File, UploadFile
from fastapi.responses import RedirectResponse
from fastapi.staticfiles import StaticFiles
from fastapi.templating import Jinja2Templates
from starlette.middleware.sessions import SessionMiddleware
from passlib.context import CryptContext

from database import connect_db


BASE_DIR = Path(__file__).resolve().parent
STATIC_DIR = BASE_DIR / "static"
UPLOAD_DIR = STATIC_DIR / "uploads"
TEMPLATES_DIR = BASE_DIR / "templates"

UPLOAD_DIR.mkdir(parents=True, exist_ok=True)

app = FastAPI(title="Qial Art Space")

app.add_middleware(
    SessionMiddleware,
    secret_key=os.getenv("SESSION_SECRET", "qial-local-dev-change-before-publishing"),
    same_site="lax",
    https_only=False
)

app.mount("/static", StaticFiles(directory=str(STATIC_DIR)), name="static")

templates = Jinja2Templates(directory=str(TEMPLATES_DIR))

pwd_context = CryptContext(schemes=["bcrypt"], deprecated="auto")

ALLOWED_TYPES = {
    "image/jpeg": ".jpg",
    "image/png": ".png",
    "image/webp": ".webp"
}

MAX_IMAGE_SIZE = 5 * 1024 * 1024


def get_music_embed(url: str | None) -> str | None:
    if not url:
        return None

    try:
        parsed = urlparse(url.strip())

        if parsed.scheme not in ("https", "http"):
            return None

        host = (parsed.hostname or "").lower()
        path = parsed.path.strip("/").split("/")

        video_id = None

        # Обычная ссылка ютуб
        if host in ("youtube.com", "www.youtube.com", "m.youtube.com"):
            if path[0] == "watch":
                video_id = parse_qs(parsed.query).get("v", [None])[0]

            elif len(path) >= 2 and path[0] in ("embed", "shorts"):
                video_id = path[1]

        # Короткая ссылка ютб
        elif host == "youtu.be":
            video_id = path[0]

        if video_id and re.fullmatch(r"[A-Za-z0-9_-]{11}", video_id):
            return f"https://www.youtube-nocookie.com/embed/{video_id}"

        #спотифай
        if host == "open.spotify.com":
            if len(path) >= 2 and path[0] in ("track", "album", "playlist"):
                music_type = path[0]
                music_id = path[1]

                if re.fullmatch(r"[A-Za-z0-9]+", music_id):
                    return f"https://open.spotify.com/embed/{music_type}/{music_id}"

    except ValueError:
        return None

    return None


def add_music_embed_to_artworks(artworks, music_url_index):
    result = []

    for artwork in artworks:
        embed_url = get_music_embed(artwork[music_url_index])
        result.append(tuple(artwork) + (embed_url,))

    return result


def redirect_to(url):
    return RedirectResponse(url=url, status_code=303)



@app.get("/")
def home(request: Request):
    return templates.TemplateResponse(
        request=request,
        name="home.html",
        context={
            "username": request.session.get("username"),
            "registered": request.query_params.get("registered")
        }
    )




@app.get("/register")
def register_page(request: Request):
    return templates.TemplateResponse(
        request=request,
        name="register.html",
        context={"error": None}
    )


@app.post("/register")
def register(
    request: Request,
    username: str = Form(...),
    email: str = Form(...),
    password: str = Form(...),
    confirm_password: str = Form(...)
):
    username = username.strip()
    email = email.strip().lower()

    error = None

    if len(username) < 3:
        error = "Имя пользователя должно содержать минимум 3 символа."

    elif len(password) < 8:
        error = "Пароль должен содержать минимум 8 символов."

    elif len(password.encode("utf-8")) > 72:
        error = "Пароль слишком длинный для bcrypt."

    elif password != confirm_password:
        error = "Пароли не совпадают."

    if error:
        return templates.TemplateResponse(
            request=request,
            name="register.html",
            context={"error": error}
        )

    conn = connect_db()
    cursor = conn.cursor()

    try:
        cursor.execute(
            "SELECT id FROM users WHERE username = %s OR email = %s",
            (username, email)
        )

        existing_user = cursor.fetchone()

        if existing_user:
            return templates.TemplateResponse(
                request=request,
                name="register.html",
                context={"error": "Такое имя или email уже зарегистрированы."}
            )

        password_hash = pwd_context.hash(password)

        cursor.execute(
            """
            INSERT INTO users (username, email, password_hash)
            VALUES (%s, %s, %s)
            """,
            (username, email, password_hash)
        )

        conn.commit()

    except Exception:
        conn.rollback()
        raise

    finally:
        cursor.close()
        conn.close()

    return redirect_to("/?registered=1")




@app.get("/login")
def login_page(request: Request):
    return templates.TemplateResponse(
        request=request,
        name="login.html",
        context={"error": None}
    )


@app.post("/login")
def login(
    request: Request,
    username: str = Form(...),
    password: str = Form(...)
):
    username = username.strip()

    conn = connect_db()
    cursor = conn.cursor()

    try:
        cursor.execute(
            """
            SELECT id, username, password_hash
            FROM users
            WHERE username = %s
            """,
            (username,)
        )

        user = cursor.fetchone()

    finally:
        cursor.close()
        conn.close()

    valid_password = False

    if user and user[2]:
        try:
            valid_password = pwd_context.verify(password, user[2])
        except (ValueError, TypeError):
            valid_password = False

    if not valid_password:
        return templates.TemplateResponse(
            request=request,
            name="login.html",
            context={"error": "Неверное имя пользователя или пароль."}
        )

    request.session.clear()
    request.session["user_id"] = user[0]
    request.session["username"] = user[1]

    return redirect_to("/profile")




@app.get("/profile")
def profile(request: Request):
    user_id = request.session.get("user_id")

    if not user_id:
        return redirect_to("/login")

    conn = connect_db()
    cursor = conn.cursor()

    try:
        cursor.execute(
            """
            SELECT id, username, email, bio
            FROM users
            WHERE id = %s
            """,
            (user_id,)
        )

        user = cursor.fetchone()

        if not user:
            request.session.clear()
            return redirect_to("/login")

        cursor.execute(
            """
            SELECT
                id,
                title,
                description,
                image_path,
                category,
                created_at,
                song_title,
                song_artist,
                song_url
            FROM artworks
            WHERE user_id = %s
            ORDER BY created_at DESC, id DESC
            """,
            (user_id,)
        )

        artworks = cursor.fetchall()

    finally:
        cursor.close()
        conn.close()

    artworks = add_music_embed_to_artworks(artworks, 8)

    return templates.TemplateResponse(
        request=request,
        name="profile.html",
        context={
            "user": user,
            "username": user[1],
            "email": user[2],
            "bio": user[3],
            "artworks": artworks,
            "error": None
        }
    )


@app.post("/logout")
def logout(request: Request):
    request.session.clear()
    return redirect_to("/")


@app.post("/artworks/add")
async def add_artwork(
    request: Request,
    title: str = Form(...),
    description: str = Form(""),
    category: str = Form(...),
    image: UploadFile = File(...),
    song_title: str = Form(""),
    song_artist: str = Form(""),
    song_url: str = Form("")
):
    user_id = request.session.get("user_id")

    if not user_id:
        await image.close()
        return redirect_to("/login")

    title = title.strip()
    description = description.strip()
    category = category.strip()
    song_title = song_title.strip()
    song_artist = song_artist.strip()
    song_url = song_url.strip()

    if not title or len(title) > 150:
        await image.close()
        return redirect_to("/profile?error=title")

    if not category or len(category) > 100:
        await image.close()
        return redirect_to("/profile?error=category")

    if len(song_title) > 200 or len(song_artist) > 150:
        await image.close()
        return redirect_to("/profile?error=music")

    if song_url and not get_music_embed(song_url):
        await image.close()
        return redirect_to("/profile?error=music_url")

    if image.content_type not in ALLOWED_TYPES:
        await image.close()
        return redirect_to("/profile?error=image_type")

    extension = ALLOWED_TYPES[image.content_type]

    try:
        image_data = await image.read(MAX_IMAGE_SIZE + 1)
    finally:
        await image.close()

    if not image_data or len(image_data) > MAX_IMAGE_SIZE:
        return redirect_to("/profile?error=image_size")

   
    signatures = {
        ".jpg": image_data.startswith(b"\xff\xd8\xff"),
        ".png": image_data.startswith(b"\x89PNG\r\n\x1a\n"),
        ".webp": (
            len(image_data) >= 12
            and image_data[:4] == b"RIFF"
            and image_data[8:12] == b"WEBP"
        )
    }

    if not signatures[extension]:
        return redirect_to("/profile?error=image_type")

    filename = f"{uuid4().hex}{extension}"
    file_path = UPLOAD_DIR / filename
    image_path = f"/static/uploads/{filename}"

    conn = connect_db()
    cursor = conn.cursor()

    try:
        file_path.write_bytes(image_data)

        cursor.execute(
            """
            INSERT INTO artworks (
                user_id,
                title,
                description,
                image_path,
                category,
                song_title,
                song_artist,
                song_url
            )
            VALUES (%s, %s, %s, %s, %s, %s, %s, %s)
            """,
            (
                user_id,
                title,
                description,
                image_path,
                category,
                song_title or None,
                song_artist or None,
                song_url or None
            )
        )

        conn.commit()

    except Exception:
        conn.rollback()
        file_path.unlink(missing_ok=True)
        raise

    finally:
        cursor.close()
        conn.close()

    return redirect_to("/profile?uploaded=1")




@app.get("/artworks")
def artworks_page(request: Request):
    conn = connect_db()
    cursor = conn.cursor()

    try:
        cursor.execute(
            """
            SELECT
                artworks.id,
                artworks.title,
                artworks.description,
                artworks.image_path,
                artworks.category,
                artworks.created_at,
                users.username,
                artworks.song_title,
                artworks.song_artist,
                artworks.song_url
            FROM artworks
            JOIN users ON artworks.user_id = users.id
            ORDER BY artworks.created_at DESC, artworks.id DESC
            """
        )

        artworks = cursor.fetchall()

    finally:
        cursor.close()
        conn.close()

    artworks = add_music_embed_to_artworks(artworks, 9)

    return templates.TemplateResponse(
        request=request,
        name="artworks.html",
        context={
            "artworks": artworks,
            "username": request.session.get("username")
        }
    )