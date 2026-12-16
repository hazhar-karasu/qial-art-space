
from fastapi import FastAPI, Form, Request
from fastapi.responses import HTMLResponse, RedirectResponse
from fastapi.staticfiles import StaticFiles
from fastapi.templating import Jinja2Templates
from starlette.middleware.sessions import SessionMiddleware
from passlib.context import CryptContext
from fastapi import UploadFile, File
from pathlib import Path
from uuid import uuid4

from database import connect_db




app = FastAPI(title="Qial - Art Space")

app.add_middleware(
    SessionMiddleware,
    secret_key="afa4c17daf6403935898d7d96e37ce15a200f57b6871c4d1ce851509cf18b9dd"
)

app.mount("/static", StaticFiles(directory="static"), name="static")

UPLOAD_DIR = Path("static/uploads")
UPLOAD_DIR.mkdir(parents=True, exist_ok=True)

templates = Jinja2Templates(directory="templates")

pwd_context = CryptContext(
    schemes=["bcrypt"],
    deprecated="auto"
)

@app.get("/", response_class=HTMLResponse)
def home(request: Request, registered: int = 0):

    username = request.session.get("username")

    return templates.TemplateResponse(
        request=request,
        name="home.html",
        context={
            "registered": registered,
            "username": username
        }
    )

#регистрауия
@app.get("/register", response_class=HTMLResponse)
def register_page(request: Request):

    return templates.TemplateResponse(
        request=request,
        name="register.html",
        context={
            "error": None
        }
    )


@app.post("/register", response_class=HTMLResponse)
def register(
    request: Request,
    username: str = Form(...),
    email: str = Form(...),
    password: str = Form(...),
    confirm_password: str = Form(...)
):

    username = username.strip()
    email = email.strip().lower()

    if len(username) < 3:
        return templates.TemplateResponse(
            request=request,
            name="register.html",
            context={
                "error": "Имя должно содержать минимум 3 символа."
            },
            status_code=400
        )

    if len(password) < 8:
        return templates.TemplateResponse(
            request=request,
            name="register.html",
            context={
                "error": "Пароль должен содержать минимум 8 символов."
            },
            status_code=400
        )

    if password != confirm_password:
        return templates.TemplateResponse(
            request=request,
            name="register.html",
            context={
                "error": "Пароли не совпадают."
            },
            status_code=400
        )

    db = None
    cursor = None

    try:
        db = connect_db()
        cursor = db.cursor()

        cursor.execute(
            """
            SELECT 1 FROM users
            WHERE LOWER(email) = %s
            OR LOWER(username) = %s
            """,
            (email, username.lower())
        )

        existing_user = cursor.fetchone()

        if existing_user:
            return templates.TemplateResponse(
                request=request,
                name="register.html",
                context={
                    "error": "Такая почта или имя пользователя уже заняты."
                },
                status_code=400
            )

        password_hash = pwd_context.hash(password)

        cursor.execute(
            """
            INSERT INTO users (username, email, password_hash)
            VALUES (%s, %s, %s)
            """,
            (username, email, password_hash)
        )

        db.commit()

        return RedirectResponse(
            url="/?registered=1",
            status_code=303
        )

    except Exception as e:
        import traceback

        print("ОШИБКА РЕГИСТРАЦИИ:", e)
        traceback.print_exc()

        if db:
            db.rollback()

        return templates.TemplateResponse(
            request=request,
            name="register.html",
            context={
                "error": "Не удалось выполнить регистрацию. Попробуйте позже."
            },
            status_code=500
        )

    finally:
        if cursor:
            cursor.close()

        if db:
            db.close()


#автлризация

@app.get("/login", response_class=HTMLResponse)
def login_page(request: Request):

    return templates.TemplateResponse(
        request=request,
        name="login.html",
        context={
            "error": None
        }
    )


@app.post("/login", response_class=HTMLResponse)
def login(
    request: Request,
    username: str = Form(...),
    password: str = Form(...)
):

    db = None
    cursor = None

    try:
        db = connect_db()
        cursor = db.cursor()

        login_value = username.strip().lower()

        cursor.execute(
            """
            SELECT id, username, email, password_hash
            FROM users
            WHERE LOWER(username) = %s
            OR LOWER(email) = %s
            """,
            (login_value, login_value)
        )

        user = cursor.fetchone()

        if (
            not user
            or not user[3]
            or not pwd_context.verify(password, user[3])
        ):
            return templates.TemplateResponse(
                request=request,
                name="login.html",
                context={
                    "error": "Неверный логин или пароль."
                },
                status_code=401
            )

        request.session.clear()
        request.session["user_id"] = user[0]
        request.session["username"] = user[1]

        return RedirectResponse(
            url="/profile",
            status_code=303
        )

    except Exception as e:
        print("ОШИБКА АВТОРИЗАЦИИ:", e)

        return templates.TemplateResponse(
            request=request,
            name="login.html",
            context={
                "error": "Не удалось выполнить вход."
            },
            status_code=500
        )

    finally:
        if cursor:
            cursor.close()

        if db:
            db.close()


@app.get("/profile", response_class=HTMLResponse)
def profile(request: Request):

    user_id = request.session.get("user_id")

    if not user_id:
        return RedirectResponse("/login", status_code=303)

    db = None
    cursor = None

    try:
        db = connect_db()
        cursor = db.cursor()

    
        cursor.execute(
            """
            SELECT username, email, bio
            FROM users
            WHERE id = %s
            """,
            (user_id,)
        )

        user = cursor.fetchone()

        if not user:
            request.session.clear()
            return RedirectResponse("/login", status_code=303)

        
        cursor.execute(
            """
            SELECT id, title, description, image_path, category, created_at
            FROM artworks
            WHERE user_id = %s
            ORDER BY id DESC
            """,
            (user_id,)
        )

        artworks = cursor.fetchall()

        return templates.TemplateResponse(
            request=request,
            name="profile.html",
            context={
                "username": user[0],
                "email": user[1],
                "bio": user[2],
                "artworks": artworks
            }
        )

    except Exception as e:
        print("ОШИБКА ЛИЧНОГО КАБИНЕТА:", e)
        return HTMLResponse(
            "Не удалось загрузить личный кабинет.",
            status_code=500
        )

    finally:
        if cursor:
            cursor.close()

        if db:
            db.close()

@app.post("/logout")
def logout(request: Request):

    request.session.clear()

    return RedirectResponse(
        url="/",
        status_code=303
    )

@app.post("/artworks/add")
async def add_artwork(
    request: Request,
    title: str = Form(...),
    description: str = Form(""),
    category: str = Form(""),
    image: UploadFile = File(...)
):
    user_id = request.session.get("user_id")

    if not user_id:
        return RedirectResponse("/login", status_code=303)

    allowed_types = {
        "image/jpeg": ".jpg",
        "image/png": ".png",
        "image/webp": ".webp",
        "image/gif": ".gif"
    }

    if image.content_type not in allowed_types:
        return HTMLResponse(
            "Можно загружать только JPG, PNG, WEBP или GIF.",
            status_code=400
        )

    if not title.strip():
        return HTMLResponse(
            "Укажи название рисунка.",
            status_code=400
        )

    image_data = await image.read()

    if len(image_data) > 5 * 1024 * 1024:
        return HTMLResponse(
            "Размер изображения не должен превышать 5 МБ.",
            status_code=400
        )

    if not image_data:
        return HTMLResponse(
            "Выбери изображение.",
            status_code=400
        )

    extension = allowed_types[image.content_type]
    filename = f"{uuid4().hex}{extension}"
    file_path = UPLOAD_DIR / filename

    db = None
    cursor = None

    try:
        file_path.write_bytes(image_data)

        db = connect_db()
        cursor = db.cursor()

        cursor.execute(
            """
            INSERT INTO artworks
            (user_id, title, description, image_path, category)
            VALUES (%s, %s, %s, %s, %s)
            """,
            (
                user_id,
                title.strip(),
                description.strip(),
                f"/static/uploads/{filename}",
                category.strip()
            )
        )

        db.commit()

        return RedirectResponse(
            url="/profile",
            status_code=303
        )

    except Exception as e:
        print("ОШИБКА ДОБАВЛЕНИЯ РИСУНКА:", e)

        if db:
            db.rollback()

        if file_path.exists():
            file_path.unlink()

        return HTMLResponse(
            "Не удалось загрузить рисунок.",
            status_code=500
        )

    finally:
        if cursor:         
            cursor.close()

        if db:
            db.close()

        await image.close()


@app.get("/artworks", response_class=HTMLResponse)
def get_artworks(request: Request):

    db = None
    cursor = None

    try:
        db = connect_db()
        cursor = db.cursor()

        cursor.execute(
            "SELECT * FROM artworks ORDER BY id DESC"
        )

        artworks = cursor.fetchall()

        return templates.TemplateResponse(
            request=request,
            name="artworks.html",
            context={
                "artworks": artworks
            }
        )

    except Exception as e:
        print("ОШИБКА ГАЛЕРЕИ:", e)

        return HTMLResponse(
            "Не удалось загрузить галерею.",
            status_code=500
        )

    finally:
        if cursor:
            cursor.close()

        if db:
            db.close()
