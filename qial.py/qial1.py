from fastapi import FastAPI, Form
from fastapi.responses import HTMLResponse
from database import connect_db
from passlib.context import CryptContext
app = FastAPI()

pwd_context = CryptContext(schemes=["bcrypt"], deprecated="auto") 

@app.get("/", response_class=HTMLResponse)
def home():
    return """
    <html>
    <head>
        <title>Qial</title>
    </head>
    <body>
        <h1>Qial - Art Space</h1>
        <p>Твоё воображение — твоё искусство.</p>
     <a href="/artworks">Посмотреть галерею</a>
     <br><br>

        <a href="/register">Зарегистрироваться</a>
     <br><br>
     <a href="/login">Войти в аккаунт</a>  
     
    </body>
    </html>
    """



@app.get("/database")
def check_database():
    try:
        db = connect_db()
        cursor = db.cursor()

        cursor.execute("SELECT current_database()")
        result = cursor.fetchone()

        cursor.close()
        db.close()

        return {
            "status": "Connected",
            "database": result[0]
        }

    except Exception as error:
        return {
            "status": "Error",
            "message": str(error)
        }



@app.get("/artworks")
def get_artworks():
    try:
        db = connect_db()
        cursor = db.cursor()

        cursor.execute("SELECT * FROM artworks")
        artworks = cursor.fetchall()

        cursor.close()
        db.close()

        return {
            "artworks": [
                {
                    "id": art[0],
                    "title": art[1],
                    "description": art[2]
                }
                for art in artworks
            ]
        }

    except Exception as error:
        return {
            "status": "Error",
            "message": str(error)
        }

    


# Страница регистрации
@app.get("/register", response_class=HTMLResponse)

def register_page():
    return """
    <html>
    <head>
        <title>Регистрация Qial</title>
    </head>
    <body>
        <h1>Регистрация в Qial</h1>

        <form action="/register" method="post">
            <input type="text" name="username"
                   placeholder="Имя пользователя" required>
            <br><br>

            <input type="email" name="email"
                   placeholder="Электронная почта" required>


            <br><br>

            <input type="password" name="password"
                   placeholder="Пароль" required>
            <br><br>

            <button type="submit">Зарегистрироваться</button>
        </form>
    </body>
    </html>
    """
 

@app.post("/register")
def register(
    username: str = Form(...),
    email: str = Form(...),
    password: str = Form(...)
):
    db = connect_db()
    cursor = db.cursor()

    try:
        password_hash = pwd_context.hash(password)

        cursor.execute(
            """
            INSERT INTO users (username, email, password_hash)
            VALUES (%s, %s, %s)
            """,
            (username, email, password_hash)
        )

        db.commit()

        return {"message": "Регистрация прошла успешно!"}

    except Exception:
        db.rollback()
        return {"message": "Ошибка регистрации. Возможно, такая почта уже существует."}

    finally:
        cursor.close()
        db.close() 

