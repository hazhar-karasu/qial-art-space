
from fastapi import FastAPI, Form, Request
from fastapi.responses import HTMLResponse, RedirectResponse
from fastapi.staticfiles import StaticFiles
from fastapi.templating import Jinja2Templates
from database import connect_db
from passlib.context import CryptContext

app = FastAPI(title="Qial - Art Space")

app.mount("/static", StaticFiles(directory="static"), name="static")

templates = Jinja2Templates(directory="templates")


@app.get("/", response_class=HTMLResponse)
def home():
    return """
    <html>
        <head>
            <title>Qial</title>
        </head>
        <body>
            <h1>Qial — Art Space</h1>
            <p>Твоё воображение — твоё искусство.</p>
            <a href="/register">Регистрация</a>
            <a href="/login">Войти</a>
            <a href="/artworks">Галерея</a>
        </body>
    </html>
    """

pwd_context = CryptContext(
    schemes=["bcrypt"],
    deprecated="auto"
)



@app.get("/", response_class=HTMLResponse)
def home(request: Request, registered: int = 0):

    return templates.TemplateResponse(
        request=request,
        name="home.html",
        context={
            "registered": registered
        }
    )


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
            context={"error": "Имя должно содержать минимум 3 символа."},
            status_code=400
        )

    
    if len(password) < 8:
        return templates.TemplateResponse(
            request=request,
            name="register.html",
            context={"error": "Пароль должен содержать минимум 8 символов."},
            status_code=400
        )

    
    if password != confirm_password:
        return templates.TemplateResponse(
            request=request,
            name="register.html",
            context={"error": "Пароли не совпадают."},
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

    except Exception:
        return HTMLResponse(
            "Не удалось загрузить галерею.",
            status_code=500
        )
 
    finally:
        if cursor:
            cursor.close()

        if db:
            db.close()



@app.get("/login", response_class=HTMLResponse)
def login_page(request: Request): 

    return templates.TemplateResponse(
        request=request,
        name="login.html",
        context={}
    )

