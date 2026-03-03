from fastapi import FastAPI, Request, Form, UploadFile, File
from fastapi.responses import HTMLResponse, RedirectResponse
from fastapi.staticfiles import StaticFiles
from fastapi.templating import Jinja2Templates
import sqlite3
import os
import shutil

app = FastAPI()
DATABASE = "study_rooms.db"
templates = Jinja2Templates(directory="templates")

# Folders
os.makedirs("uploads", exist_ok=True)
os.makedirs("static", exist_ok=True)

app.mount("/static", StaticFiles(directory="static"), name="static")
app.mount("/uploads", StaticFiles(directory="uploads"), name="uploads")

# ================= DATABASE =================
def init_db():
    conn = sqlite3.connect(DATABASE)
    c = conn.cursor()

    c.execute("""
    CREATE TABLE IF NOT EXISTS users(
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        username TEXT UNIQUE,
        password TEXT
    )
    """)

    c.execute("""
    CREATE TABLE IF NOT EXISTS rooms(
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        name TEXT,
        password TEXT,
        owner_id INTEGER
    )
    """)

    c.execute("""
    CREATE TABLE IF NOT EXISTS room_members(
        user_id INTEGER,
        room_id INTEGER
    )
    """)

    c.execute("""
    CREATE TABLE IF NOT EXISTS files(
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        filename TEXT,
        room_id INTEGER,
        uploader_id INTEGER
    )
    """)

    conn.commit()
    conn.close()

init_db()

# ================= AUTH =================
@app.get("/", response_class=HTMLResponse)
def home(request: Request):
    return templates.TemplateResponse("login.html", {"request": request, "error": None})


@app.post("/register")
def register(request: Request, username: str = Form(...), password: str = Form(...)):
    conn = sqlite3.connect(DATABASE)
    c = conn.cursor()
    try:
        c.execute("INSERT INTO users (username,password) VALUES (?,?)",(username,password))
        conn.commit()
    except:
        conn.close()
        return templates.TemplateResponse("login.html",{
            "request":request,
            "error":"Username already exists."
        })

    conn.close()
    response = RedirectResponse("/dashboard", status_code=303)
    response.set_cookie("user", username)
    return response


@app.post("/login")
def login(request: Request, username: str = Form(...), password: str = Form(...)):
    conn = sqlite3.connect(DATABASE)
    c = conn.cursor()

    c.execute("SELECT * FROM users WHERE username=? AND password=?",(username,password))
    user = c.fetchone()
    conn.close()

    if not user:
        return templates.TemplateResponse("login.html",{
            "request":request,
            "error":"No account found with these credentials."
        })

    response = RedirectResponse("/dashboard", status_code=303)
    response.set_cookie("user", username)
    return response


@app.get("/logout")
def logout():
    response = RedirectResponse("/", status_code=303)
    response.delete_cookie("user")
    return response


# ================= DASHBOARD =================
@app.get("/dashboard", response_class=HTMLResponse)
def dashboard(request: Request):
    user = request.cookies.get("user")
    if not user:
        return RedirectResponse("/")

    conn = sqlite3.connect(DATABASE)
    c = conn.cursor()

    c.execute("""
    SELECT rooms.name
    FROM rooms
    JOIN room_members ON rooms.id = room_members.room_id
    JOIN users ON users.id = room_members.user_id
    WHERE users.username = ?
    """,(user,))
    rooms = c.fetchall()

    conn.close()

    return templates.TemplateResponse("dashboard.html",{
        "request":request,
        "rooms":rooms,
        "user":user
    })


# ================= CREATE ROOM =================
@app.post("/create-room")
def create_room(request: Request, room_name: str = Form(...), password: str = Form(...)):
    user = request.cookies.get("user")
    if not user:
        return RedirectResponse("/")

    conn = sqlite3.connect(DATABASE)
    c = conn.cursor()

    c.execute("SELECT id FROM users WHERE username=?",(user,))
    owner_id = c.fetchone()[0]

    c.execute("INSERT INTO rooms (name,password,owner_id) VALUES (?,?,?)",
              (room_name,password,owner_id))
    conn.commit()

    c.execute("SELECT id FROM rooms WHERE name=? AND owner_id=?",
              (room_name,owner_id))
    room_id = c.fetchone()[0]

    c.execute("INSERT INTO room_members (user_id,room_id) VALUES (?,?)",
              (owner_id,room_id))

    conn.commit()
    conn.close()

    return RedirectResponse("/dashboard", status_code=303)


# ================= ROOM PAGE =================
@app.get("/room/{room_name}", response_class=HTMLResponse)
def room_page(request: Request, room_name: str):
    user = request.cookies.get("user")
    if not user:
        return RedirectResponse("/")

    conn = sqlite3.connect(DATABASE)
    c = conn.cursor()

    c.execute("SELECT id FROM rooms WHERE name=?",(room_name,))
    room = c.fetchone()
    if not room:
        return RedirectResponse("/dashboard")

    room_id = room[0]

    c.execute("SELECT filename FROM files WHERE room_id=?",(room_id,))
    files = c.fetchall()

    conn.close()

    return templates.TemplateResponse("room.html",{
        "request":request,
        "room_name":room_name,
        "files":files
    })


# ================= UPLOAD =================
@app.post("/upload/{room_name}")
def upload_file(request: Request, room_name: str, file: UploadFile = File(...)):
    user = request.cookies.get("user")
    if not user:
        return RedirectResponse("/")

    conn = sqlite3.connect(DATABASE)
    c = conn.cursor()

    c.execute("SELECT id FROM rooms WHERE name=?",(room_name,))
    room_id = c.fetchone()[0]

    file_location = f"uploads/{file.filename}"
    with open(file_location,"wb") as buffer:
        shutil.copyfileobj(file.file, buffer)

    c.execute("SELECT id FROM users WHERE username=?",(user,))
    user_id = c.fetchone()[0]

    c.execute("INSERT INTO files (filename,room_id,uploader_id) VALUES (?,?,?)",
              (file.filename,room_id,user_id))

    conn.commit()
    conn.close()

    return RedirectResponse(f"/room/{room_name}", status_code=303)