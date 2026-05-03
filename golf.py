from flask import Flask, request, jsonify, render_template_string
import sqlite3
from pathlib import Path
from datetime import datetime

app = Flask(__name__)
DB_FILE = Path("leaderboard.db")
UPLOAD_DIR = Path("static")
UPLOAD_DIR.mkdir(exist_ok=True)
ADMIN_PASSWORD = "sqwormy."


def init_db():
    with sqlite3.connect(DB_FILE) as conn:
        conn.execute(
            """
            CREATE TABLE IF NOT EXISTS scores (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                name TEXT NOT NULL,
                score INTEGER NOT NULL,
                level INTEGER NOT NULL,
                created_at TEXT NOT NULL
            )
            """
        )
        conn.commit()


def clean_name(name):
    name = (name or "PLAYER").strip().upper()
    name = "".join(ch for ch in name if ch.isalnum() or ch in " -_")
    return name[:12] or "PLAYER"


@app.route("/")
def index():
    return render_template_string(HTML)


@app.route("/api/scores", methods=["GET"])
def get_scores():
    with sqlite3.connect(DB_FILE) as conn:
        conn.row_factory = sqlite3.Row
        rows = conn.execute(
            """
            SELECT id, name, score, level, created_at
            FROM scores
            ORDER BY score DESC, level DESC, id ASC
            """
        ).fetchall()
    return jsonify([dict(row) for row in rows])


@app.route("/api/scores", methods=["POST"])
def add_score():
    data = request.get_json(force=True, silent=True) or {}
    name = clean_name(data.get("name"))
    try:
        score = max(0, int(data.get("score", 0)))
        level = max(1, int(data.get("level", 1)))
    except ValueError:
        return jsonify({"error": "Invalid score"}), 400

    with sqlite3.connect(DB_FILE) as conn:
        conn.execute(
            """
            INSERT INTO scores (name, score, level, created_at)
            VALUES (?, ?, ?, ?)
            """,
            (name, score, level, datetime.now().strftime("%Y-%m-%d %H:%M:%S")),
        )
        cursor = conn.execute("SELECT last_insert_rowid()")
        new_id = cursor.fetchone()[0]
        conn.commit()

    return jsonify({"ok": True, "id": new_id})


@app.route("/admin")
def admin():
    if request.args.get("password") != ADMIN_PASSWORD:
        return "Forbidden", 403

    with sqlite3.connect(DB_FILE) as conn:
        conn.row_factory = sqlite3.Row
        rows = conn.execute(
            """
            SELECT id, name, score, level, created_at
            FROM scores
            ORDER BY score DESC, level DESC, id ASC
            """
        ).fetchall()

    return render_template_string(ADMIN_HTML, rows=rows, password=ADMIN_PASSWORD)


@app.route("/admin/delete/<int:score_id>", methods=["POST"])
def admin_delete(score_id):
    if request.form.get("password") != ADMIN_PASSWORD:
        return "Forbidden", 403

    with sqlite3.connect(DB_FILE) as conn:
        conn.execute("DELETE FROM scores WHERE id = ?", (score_id,))
        conn.commit()

    return """
    <html>
      <head><meta http-equiv="refresh" content="0; url=/admin?password={password}"></head>
      <body>Deleted</body>
    </html>
    """.format(password=ADMIN_PASSWORD)


@app.route("/upload", methods=["POST"])
def upload():
    file = request.files.get("file")
    if not file:
        return "No file", 400

    allowed_filenames = {"splash.jpg", "splash.png", "start.png", "leader.png"}
    filename = Path(file.filename).name

    if filename not in allowed_filenames:
        return "Filename not allowed. Use splash.jpg, splash.png, start.png, or leader.png", 400

    filepath = UPLOAD_DIR / filename
    file.save(filepath)
    return f"Uploaded {filename}"


ADMIN_HTML = r'''
<!DOCTYPE html>
<html lang="en">
<head>
<meta charset="UTF-8" />
<meta name="viewport" content="width=device-width, initial-scale=1.0" />
<title>Gnome Golf Invaders Admin</title>
<style>
body {
  margin: 0;
  background: #07140a;
  color: white;
  font-family: "Courier New", monospace;
  padding: 18px;
}
h1 { color: #fff7a8; }
table {
  width: 100%;
  border-collapse: collapse;
  background: #050505;
  border: 3px solid #fff7a8;
}
th, td {
  padding: 8px;
  border-bottom: 1px dashed #333;
  text-align: left;
}
th { color: #70ff70; }
button {
  background: #ff5555;
  color: white;
  border: 0;
  padding: 7px 10px;
  font-family: inherit;
  cursor: pointer;
}
button:hover { background: #ff2222; }
.small { color: #aaa; margin-bottom: 16px; }
</style>
</head>
<body>
<h1>GNOME GOLF INVADERS ADMIN</h1>
<div class="small">Secret leaderboard editor</div>
<table>
  <tr>
    <th>Rank</th>
    <th>Name</th>
    <th>Score</th>
    <th>Hole</th>
    <th>Date</th>
    <th>Delete</th>
  </tr>
  {% for row in rows %}
  <tr>
    <td>{{ loop.index }}</td>
    <td>{{ row.name }}</td>
    <td>{{ row.score }}</td>
    <td>{{ row.level }}</td>
    <td>{{ row.created_at }}</td>
    <td>
      <form method="POST" action="/admin/delete/{{ row.id }}" onsubmit="return confirm('Delete this score?');">
        <input type="hidden" name="password" value="{{ password }}" />
        <button type="submit">DELETE</button>
      </form>
    </td>
  </tr>
  {% endfor %}
</table>
</body>
</html>
'''


HTML = r'''
<!DOCTYPE html>
<html lang="en">
<head>
<meta charset="UTF-8" />
<meta name="viewport" content="width=device-width, initial-scale=1.0" />
<title>Gnome Golf Invaders</title>
<style>
* { box-sizing: border-box; }

body {
  margin: 0;
  background: radial-gradient(circle at top, #224d27, #07140a 70%);
  color: white;
  font-family: "Courier New", monospace;
  min-height: 100vh;
  display: flex;
  justify-content: center;
  align-items: center;
  overflow: hidden;
  touch-action: none;
  user-select: none;
}

#splash {
  position: fixed;
  inset: 0;
  background-color: #000;
  display: flex;
  align-items: center;
  justify-content: center;
  flex-direction: column;
  z-index: 10;
  transition: opacity 1s ease;
}

#splash.hidden { opacity: 0; pointer-events: none; }

.splash-image {
  width: min(92vw, 900px);
  height: min(66vh, 620px);
  background-image: linear-gradient(rgba(0,0,0,0.08), rgba(0,0,0,0.18)), url('/static/splash.jpg');
  background-position: center;
  background-size: contain;
  background-repeat: no-repeat;
}

.splash-menu {
  width: min(92vw, 900px);
  display: flex;
  flex-direction: column;
  align-items: center;
  padding: 8px 0 16px;
}

.splash-title {
  font-size: 64px;
  color: #fff7a8;
  text-shadow: 5px 5px #000, 0 0 18px #000;
  margin-bottom: 20px;
  text-align: center;
  letter-spacing: 4px;
}

.splash-sub {
  font-size: 22px;
  color: #70ff70;
  text-shadow: 3px 3px #000;
  animation: blink 1s infinite;
}

.menu-button {
  display: block;
  width: 260px;
  max-width: 80vw;
  margin-top: 12px;
  padding: 14px;
  background: #fff7a8;
  border: 3px solid #000;
  color: #111;
  font-family: inherit;
  font-size: 18px;
  font-weight: bold;
  cursor: pointer;
  box-shadow: 4px 4px #000;
}

.menu-button:hover {
  background: #70ff70;
  transform: translateY(-2px);
}

.mobile-score-screen,
.mobile-leaderboard-screen {
  display: none;
  position: fixed;
  inset: 0;
  z-index: 20;
  background: radial-gradient(circle at top, #224d27, #07140a 75%);
  color: white;
  padding: 18px;
  align-items: center;
  justify-content: center;
  flex-direction: column;
}

.mobile-score-card,
.mobile-leaderboard-card {
  width: min(94vw, 520px);
  border: 4px solid #fff7a8;
  background: #050505;
  padding: 18px;
  box-shadow: 0 0 24px rgba(0,0,0,0.75);
}

.mobile-score-card h2,
.mobile-leaderboard-card h2 {
  margin: 0 0 14px;
  text-align: center;
  color: #fff7a8;
}

.leaderboard-scroll {
  max-height: 68vh;
  overflow-y: auto;
  border-top: 2px solid #70ff70;
  border-bottom: 2px solid #70ff70;
  padding: 4px 0;
}

.score-row.current-score {
  background: #fff7a8;
  color: #111;
  font-weight: bold;
  padding-left: 4px;
}

.splash-high-score {
  margin-top: 18px;
  padding: 8px 14px;
  background: rgba(0, 0, 0, 0.7);
  border: 2px solid #fff7a8;
  color: #fff7a8;
  font-size: 20px;
  text-shadow: 2px 2px #000;
}

@keyframes blink { 50% { opacity: 0.3; } }

.layout {
  display: grid;
  grid-template-columns: 820px 330px;
  gap: 22px;
  align-items: start;
}

@media (max-width: 900px) {
  body {
    align-items: flex-start;
    overflow-y: auto;
  }

  .layout {
    width: 100vw;
    min-height: 100vh;
    display: flex;
    flex-direction: column;
    gap: 8px;
    padding: 6px;
  }

  main {
    width: 100%;
  }

  h1 {
    font-size: 20px;
    margin: 4px 0 6px;
    letter-spacing: 2px;
  }

  canvas {
    width: 100%;
    height: auto;
    max-height: calc(100dvh - 76px);
    object-fit: contain;
  }

  .panel {
    display: none;
  }

  .layout {
    justify-content: flex-start;
  }

  .panel h2 {
    font-size: 18px;
    margin-bottom: 8px;
  }

  .score-row {
    font-size: 13px;
    padding: 4px 0;
  }

  .info {
    font-size: 12px;
    margin-top: 4px;
  }

  #splash {
    justify-content: flex-start;
    padding-top: env(safe-area-inset-top);
    padding-bottom: env(safe-area-inset-bottom);
  }

  .splash-image {
    width: 90vw;
    margin: 0 auto;
    height: calc(100dvh - 185px);
    min-height: 260px;
    background-size: contain;
    background-position: center bottom;
  }

  .splash-menu {
    width: 90vw;
    margin: 0 auto;
    padding: 6px 0 10px;
  }

  .splash-title {
    font-size: clamp(22px, 8vw, 34px);
    padding: 0 12px;
    margin-bottom: 8px;
    line-height: 1.05;
  }

  .menu-button {
    width: min(210px, 68vw);
    margin-top: 8px;
    padding: 10px;
    font-size: clamp(14px, 4.2vw, 17px);
  }

  .splash-sub {
    font-size: 16px;
  }

  .splash-high-score {
    font-size: clamp(12px, 3.6vw, 15px);
    margin-top: 8px;
    max-width: 86vw;
    text-align: center;
  }

  .mobile-score-screen,
  .mobile-leaderboard-screen {
    padding: 8px;
  }

  .mobile-score-card,
  .mobile-leaderboard-card {
    width: 96vw;
    max-height: 96dvh;
    padding: 12px;
    overflow: hidden;
  }

  .mobile-score-card h2,
  .mobile-leaderboard-card h2 {
    font-size: clamp(20px, 6vw, 28px);
    margin-bottom: 8px;
  }

  .leaderboard-scroll {
    max-height: calc(100dvh - 190px);
  }

  input {
    padding: 8px;
    font-size: 16px;
  }

  button {
    padding: 9px;
    margin-top: 8px;
  }
}

  .splash-sub {
    font-size: 16px;
  }

  .splash-high-score {
    font-size: clamp(12px, 3.6vw, 15px);
    margin-top: 8px;
    max-width: 86vw;
    text-align: center;
  }

  .mobile-score-screen,
  .mobile-leaderboard-screen {
    padding: 8px;
  }

  .mobile-score-card,
  .mobile-leaderboard-card {
    width: 96vw;
    max-height: 96dvh;
    padding: 12px;
    overflow: hidden;
  }

  .mobile-score-card h2,
  .mobile-leaderboard-card h2 {
    font-size: clamp(20px, 6vw, 28px);
    margin-bottom: 8px;
  }

  .leaderboard-scroll {
    max-height: calc(100dvh - 190px);
  }

  input {
    padding: 8px;
    font-size: 16px;
  }

  button {
    padding: 9px;
    margin-top: 8px;
  }
}

h1 {
  margin: 0 0 10px;
  letter-spacing: 4px;
  text-align: center;
  color: #fff7a8;
  text-shadow: 3px 3px #1b1b1b;
}

canvas {
  background: #3f8f3f;
  border: 4px solid #f4f1d0;
  image-rendering: pixelated;
  box-shadow: 0 0 24px rgba(0, 0, 0, 0.65);
}

.info {
  margin-top: 10px;
  font-size: 14px;
  color: #e9e9e9;
  text-align: center;
}

.panel {
  border: 4px solid #fff7a8;
  background: #050505;
  padding: 16px;
  box-shadow: 0 0 18px rgba(255, 247, 168, 0.25);
  min-height: 608px;
}

.panel h2 {
  margin: 0 0 14px;
  color: #fff7a8;
  text-align: center;
  letter-spacing: 2px;
}

.score-row {
  display: grid;
  grid-template-columns: 32px 1fr 76px 46px;
  gap: 8px;
  padding: 6px 0;
  border-bottom: 1px dashed #333;
  font-size: 15px;
}

.score-row.header {
  color: #70ff70;
  border-bottom: 2px solid #70ff70;
  margin-bottom: 4px;
}

.empty {
  color: #888;
  text-align: center;
  margin-top: 25px;
}

.submit-box {
  display: none;
  margin-top: 18px;
  padding: 12px;
  border: 2px solid #70ff70;
  background: #071407;
}

.submit-box.visible { display: block; }

label {
  display: block;
  margin-bottom: 8px;
  color: #fff7a8;
}

input {
  width: 100%;
  padding: 10px;
  background: #000;
  border: 2px solid #fff7a8;
  color: white;
  font-family: inherit;
  font-size: 18px;
  text-transform: uppercase;
}

button {
  width: 100%;
  margin-top: 10px;
  padding: 10px;
  background: #fff7a8;
  border: 0;
  color: #111;
  font-family: inherit;
  font-weight: bold;
  cursor: pointer;
}

button:hover { background: #70ff70; }

.final-score {
  color: #70ff70;
  margin-bottom: 10px;
  text-align: center;
}
</style>
</head>
<body>

<div id="splash">
  <div class="splash-image"></div>
  <div class="splash-menu">
    <button class="menu-button" onclick="startGame()">START GAME</button>
    <button class="menu-button" onclick="showLeaderboardScreen()">VIEW LEADERBOARD</button>
    <div class="splash-high-score" id="splashHighScore">HIGH SCORE: --</div>
  </div>
</div>

<div id="mobileScoreScreen" class="mobile-score-screen">
  <div class="mobile-score-card">
    <h2>ROUND OVER</h2>
    <div class="final-score" id="mobileFinalScore"></div>
    <label for="mobilePlayerName">ENTER NAME</label>
    <input id="mobilePlayerName" maxlength="12" placeholder="PLAYER" />
    <button onclick="submitScore()">SAVE SCORE</button>
    <button onclick="playAgain()">RESTART GAME</button>
  </div>
</div>

<div id="mobileLeaderboardScreen" class="mobile-leaderboard-screen">
  <div class="mobile-leaderboard-card">
    <h2>LEADERBOARD</h2>
    <div class="score-row header">
      <div>#</div><div>NAME</div><div>SCORE</div><div>HOLE</div>
    </div>
    <div id="mobileLeaderboard" class="leaderboard-scroll"></div>
    <button onclick="playAgain()">START GAME</button>
    <button onclick="showSplash()">MAIN MENU</button>
  </div>
</div>

<div class="layout">
  <main>
    <h1>GNOME GOLF INVADERS</h1>
    <canvas id="game" width="800" height="600"></canvas>
    <div class="info">Desktop: ← → / A D, Space, R &nbsp; Mobile: swipe/drag left-right, auto-fire</div>
  </main>

  <aside class="panel">
    <h2>LEADERBOARD</h2>
    <div class="score-row header">
      <div>#</div><div>NAME</div><div>SCORE</div><div>HOLE</div>
    </div>
    <div id="leaderboard"></div>

    <div id="submitBox" class="submit-box">
      <div class="final-score" id="finalScore"></div>
      <label for="playerName">ENTER NAME</label>
      <input id="playerName" maxlength="12" placeholder="PLAYER" />
      <button onclick="submitScore()">SAVE SCORE</button>
      <button id="playAgainButton" onclick="playAgain()" style="display:none;">PLAY AGAIN</button>
    </div>
  </aside>
</div>

<script>
let started = false;

const canvas = document.getElementById("game");
const ctx = canvas.getContext("2d");
const keys = {};

const player = {
  x: canvas.width / 2 - 25,
  y: canvas.height - 60,
  width: 50,
  height: 34,
  speed: 6,
  lives: 3
};

let bullets = [];
let enemyBullets = [];
let enemies = [];
let particles = [];
let score = 0;
let level = 1;
let gameOver = false;
let scoreSubmitted = false;
let lastSubmittedScoreId = null;
let latestScores = [];
let enemyDirection = 1;
let enemySpeed = 1;
let enemyDrop = 25;
let lastShotTime = 0;
let shotCooldown = 250;

const COURSE_LAYOUTS = [
  {
    bunkers: [
      { x: 120, y: 460, rx: 55, ry: 22, rot: 0.2 },
      { x: 680, y: 380, rx: 65, ry: 25, rot: -0.2 }
    ],
    water: [
      { x: 410, y: 510, rx: 95, ry: 20, rot: 0 }
    ]
  },
  {
    bunkers: [
      { x: 210, y: 500, rx: 70, ry: 24, rot: -0.15 },
      { x: 590, y: 305, rx: 48, ry: 18, rot: 0.35 },
      { x: 720, y: 455, rx: 38, ry: 15, rot: 0.1 }
    ],
    water: [
      { x: 390, y: 430, rx: 120, ry: 24, rot: 0.1 }
    ]
  },
  {
    bunkers: [
      { x: 95, y: 335, rx: 52, ry: 19, rot: 0.25 },
      { x: 430, y: 485, rx: 78, ry: 21, rot: -0.3 },
      { x: 655, y: 245, rx: 58, ry: 18, rot: 0.2 }
    ],
    water: [
      { x: 235, y: 530, rx: 90, ry: 22, rot: -0.1 },
      { x: 610, y: 520, rx: 92, ry: 20, rot: 0.15 }
    ]
  },
  {
    bunkers: [
      { x: 160, y: 410, rx: 45, ry: 18, rot: -0.25 },
      { x: 500, y: 360, rx: 72, ry: 24, rot: 0.25 },
      { x: 680, y: 505, rx: 52, ry: 18, rot: -0.1 }
    ],
    water: [
      { x: 380, y: 545, rx: 150, ry: 23, rot: 0 }
    ]
  },
  {
    bunkers: [
      { x: 280, y: 310, rx: 55, ry: 20, rot: 0.1 },
      { x: 525, y: 470, rx: 70, ry: 22, rot: 0.35 }
    ],
    water: [
      { x: 145, y: 515, rx: 80, ry: 24, rot: 0.25 },
      { x: 700, y: 330, rx: 70, ry: 19, rot: -0.2 }
    ]
  }
];
let lastFrameTime = 0;
let isTouching = false;
let touchTargetX = null;
const isMobile = window.matchMedia("(pointer: coarse)").matches;

async function loadLeaderboard(highlightId = null) {
  const response = await fetch("/api/scores");
  const scores = await response.json();
  latestScores = scores;
  const board = document.getElementById("leaderboard");
  const mobileBoard = document.getElementById("mobileLeaderboard");
  const splashHighScore = document.getElementById("splashHighScore");

  if (!scores.length) {
    board.innerHTML = '<div class="empty">NO SCORES YET</div>';
    mobileBoard.innerHTML = '<div class="empty">NO SCORES YET</div>';
    if (splashHighScore) splashHighScore.textContent = "HIGH SCORE: --";
    return;
  }

  const top = scores[0];
  if (splashHighScore) {
    splashHighScore.textContent = `HIGH SCORE: ${top.score} - ${escapeHtml(top.name)}`;
  }

  const rowsHtml = scores.map((row, index) => {
    const currentClass = highlightId && row.id === highlightId ? " current-score" : "";
    return `
      <div class="score-row${currentClass}" data-score-id="${row.id}">
        <div>${index + 1}</div>
        <div>${escapeHtml(row.name)}</div>
        <div>${row.score}</div>
        <div>${row.level}</div>
      </div>
    `;
  }).join("");

  board.innerHTML = rowsHtml;
  mobileBoard.innerHTML = rowsHtml;

  if (highlightId) {
    setTimeout(() => scrollToScore(highlightId), 100);
  }
}

function escapeHtml(value) {
  return String(value)
    .replaceAll("&", "&amp;")
    .replaceAll("<", "&lt;")
    .replaceAll(">", "&gt;")
    .replaceAll('"', "&quot;")
    .replaceAll("'", "&#039;");
}

function showSubmitBox() {
  if (scoreSubmitted) return;

  if (isMobile) {
    document.getElementById("mobileFinalScore").textContent = `FINAL SCORE: ${score}`;
    document.getElementById("mobilePlayerName").value = "";
    document.getElementById("mobileScoreScreen").style.display = "flex";
    setTimeout(() => document.getElementById("mobilePlayerName").focus(), 100);
  } else {
    document.getElementById("submitBox").classList.add("visible");
    document.getElementById("finalScore").textContent = `FINAL SCORE: ${score}`;
    document.getElementById("playerName").focus();
  }
}

async function submitScore() {
  if (scoreSubmitted) return;

  const saveButtons = Array.from(document.querySelectorAll('button[onclick="submitScore()"]'));
  saveButtons.forEach(btn => {
    btn.disabled = true;
    btn.style.opacity = "0.6";
    btn.style.cursor = "not-allowed";
    btn.textContent = "SAVING...";
  });

  const nameInput = isMobile ? document.getElementById("mobilePlayerName") : document.getElementById("playerName");
  const name = nameInput.value || "PLAYER";
  const response = await fetch("/api/scores", {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify({ name, score, level })
  });

  const result = await response.json();
  lastSubmittedScoreId = result.id;
  scoreSubmitted = true;
  await loadLeaderboard(lastSubmittedScoreId);

  if (isMobile) {
    document.getElementById("mobileScoreScreen").style.display = "none";
    showLeaderboardScreen(lastSubmittedScoreId);
  } else {
    document.getElementById("finalScore").textContent = "SCORE SAVED";
    document.getElementById("playerName").style.display = "none";
    document.querySelector('label[for="playerName"]').style.display = "none";
    document.querySelector('button[onclick="submitScore()"]').style.display = "none";
    document.getElementById("playAgainButton").style.display = "block";
  }
}

function scrollToScore(scoreId) {
  const mobileBoard = document.getElementById("mobileLeaderboard");
  const row = mobileBoard.querySelector(`[data-score-id="${scoreId}"]`);
  if (row) {
    row.scrollIntoView({ block: "center", behavior: "smooth" });
  }
}

function startGame() {
  started = true;
  document.getElementById("splash").classList.add("hidden");
  document.getElementById("mobileLeaderboardScreen").style.display = "none";
  document.getElementById("mobileScoreScreen").style.display = "none";
  resetGame();
}

function showSplash() {
  started = false;
  gameOver = false;
  document.getElementById("splash").classList.remove("hidden");
  document.getElementById("mobileLeaderboardScreen").style.display = "none";
  document.getElementById("mobileScoreScreen").style.display = "none";
}

async function showLeaderboardScreen(highlightId = null) {
  await loadLeaderboard(highlightId || lastSubmittedScoreId);
  document.getElementById("splash").classList.add("hidden");
  document.getElementById("mobileScoreScreen").style.display = "none";
  document.getElementById("mobileLeaderboardScreen").style.display = "flex";
  if (highlightId || lastSubmittedScoreId) scrollToScore(highlightId || lastSubmittedScoreId);
}

function resetSaveButtons() {
  const saveButtons = Array.from(document.querySelectorAll('button[onclick="submitScore()"]'));
  saveButtons.forEach(btn => {
    btn.disabled = false;
    btn.style.opacity = "1";
    btn.style.cursor = "pointer";
    btn.textContent = "SAVE SCORE";
  });
}

function playAgain() {
  document.getElementById("playerName").style.display = "block";
  document.querySelector('label[for="playerName"]').style.display = "block";
  document.querySelector('button[onclick="submitScore()"]').style.display = "block";
  document.getElementById("playAgainButton").style.display = "none";
  document.getElementById("playerName").value = "";
  resetGame();
}

function createEnemies() {
  enemies = [];
  const rows = 5;
  const cols = 11;
  const enemyWidth = 38;
  const enemyHeight = 34;
  const gap = 16;
  const startX = 70;
  const startY = 75;

  for (let row = 0; row < rows; row++) {
    for (let col = 0; col < cols; col++) {
      enemies.push({
        x: startX + col * (enemyWidth + gap),
        y: startY + row * (enemyHeight + gap),
        width: enemyWidth,
        height: enemyHeight,
        alive: true,
        points: (rows - row) * 10
      });
    }
  }
}

function resetGame() {
  resetSaveButtons();
  started = true;
  document.getElementById("splash").classList.add("hidden");
  document.getElementById("mobileScoreScreen").style.display = "none";
  document.getElementById("mobileLeaderboardScreen").style.display = "none";
  player.x = canvas.width / 2 - 25;
  player.lives = 3;
  bullets = [];
  enemyBullets = [];
  particles = [];
  score = 0;
  level = 1;
  gameOver = false;
  scoreSubmitted = false;
  enemyDirection = 1;
  enemySpeed = 1;
  document.getElementById("submitBox").classList.remove("visible");
  document.getElementById("playerName").style.display = "block";
  document.querySelector('label[for="playerName"]').style.display = "block";
  document.querySelector('button[onclick="submitScore()"]').style.display = "block";
  document.getElementById("playAgainButton").style.display = "none";
  createEnemies();
}

function nextLevel() {
  level++;
  bullets = [];
  enemyBullets = [];
  enemyDirection = 1;
  enemySpeed += 0.4;
  createEnemies();
}

function drawPlayer() {
  ctx.fillStyle = "#f4f1d0";
  ctx.fillRect(player.x + 6, player.y + 18, 38, 12);

  ctx.fillStyle = "#222";
  ctx.beginPath();
  ctx.arc(player.x + 14, player.y + 32, 5, 0, Math.PI * 2);
  ctx.arc(player.x + 38, player.y + 32, 5, 0, Math.PI * 2);
  ctx.fill();

  ctx.fillStyle = "#1b4f9c";
  ctx.fillRect(player.x + 22, player.y + 5, 10, 18);

  ctx.fillStyle = "#ffd29b";
  ctx.beginPath();
  ctx.arc(player.x + 27, player.y, 7, 0, Math.PI * 2);
  ctx.fill();

  ctx.fillStyle = "#ff3344";
  ctx.fillRect(player.x + 17, player.y - 8, 20, 7);
  ctx.fillRect(player.x + 20, player.y - 18, 14, 12);

  ctx.strokeStyle = "#d7d7d7";
  ctx.lineWidth = 3;
  ctx.beginPath();
  ctx.moveTo(player.x + 33, player.y + 10);
  ctx.lineTo(player.x + 48, player.y + 2);
  ctx.lineTo(player.x + 52, player.y + 5);
  ctx.stroke();
}

function drawEnemy(enemy) {
  ctx.fillStyle = "#1d1d1d";
  ctx.beginPath();
  ctx.ellipse(enemy.x + 19, enemy.y + 29, 15, 5, 0, 0, Math.PI * 2);
  ctx.fill();

  ctx.strokeStyle = "#ffffff";
  ctx.lineWidth = 3;
  ctx.beginPath();
  ctx.moveTo(enemy.x + 19, enemy.y + 28);
  ctx.lineTo(enemy.x + 19, enemy.y + 2);
  ctx.stroke();

  ctx.fillStyle = "#ff3344";
  ctx.beginPath();
  ctx.moveTo(enemy.x + 20, enemy.y + 3);
  ctx.lineTo(enemy.x + 42, enemy.y + 10);
  ctx.lineTo(enemy.x + 20, enemy.y + 17);
  ctx.closePath();
  ctx.fill();

  ctx.fillStyle = "#eadb9b";
  ctx.fillRect(enemy.x + 2, enemy.y + 23, 10, 5);
  ctx.fillRect(enemy.x + 28, enemy.y + 22, 8, 5);
}

function drawBullets() {
  ctx.fillStyle = "#ffffff";
  bullets.forEach(ball => {
    ctx.beginPath();
    ctx.arc(ball.x + ball.width / 2, ball.y + ball.height / 2, 5, 0, Math.PI * 2);
    ctx.fill();
  });

  ctx.fillStyle = "#eadb9b";
  enemyBullets.forEach(divot => {
    ctx.beginPath();
    ctx.arc(divot.x + divot.width / 2, divot.y + divot.height / 2, 5, 0, Math.PI * 2);
    ctx.fill();
  });
}

function drawParticles() {
  particles.forEach(p => {
    ctx.fillStyle = p.color;
    ctx.fillRect(p.x, p.y, p.size, p.size);
  });
}

function drawHud() {
  ctx.fillStyle = "white";
  ctx.font = "20px Courier New";
  ctx.fillText("Score: " + score, 20, 30);
  ctx.fillText("Balls: " + player.lives, 350, 30);
  ctx.fillText("Hole: " + level, 680, 30);
}

function drawMessage(title, subtitle) {
  ctx.fillStyle = "rgba(0, 0, 0, 0.7)";
  ctx.fillRect(0, 0, canvas.width, canvas.height);
  ctx.fillStyle = "white";
  ctx.textAlign = "center";
  ctx.font = "48px Courier New";
  ctx.fillText(title, canvas.width / 2, canvas.height / 2 - 30);
  ctx.font = "22px Courier New";
  ctx.fillText(subtitle, canvas.width / 2, canvas.height / 2 + 20);
  ctx.textAlign = "left";
}

function shoot() {
  const now = Date.now();
  if (now - lastShotTime > shotCooldown) {
    bullets.push({
      x: player.x + player.width / 2 - 5,
      y: player.y - 10,
      width: 10,
      height: 10,
      speed: 8
    });
    lastShotTime = now;
  }
}

function enemyShoot() {
  if (Math.random() < 0.015 + level * 0.002) {
    const aliveEnemies = enemies.filter(enemy => enemy.alive);
    if (aliveEnemies.length > 0) {
      const enemy = aliveEnemies[Math.floor(Math.random() * aliveEnemies.length)];
      enemyBullets.push({
        x: enemy.x + enemy.width / 2 - 5,
        y: enemy.y + enemy.height,
        width: 10,
        height: 10,
        speed: 4 + level * 0.3
      });
    }
  }
}

function createExplosion(x, y, color) {
  for (let i = 0; i < 12; i++) {
    particles.push({
      x,
      y,
      vx: (Math.random() - 0.5) * 5,
      vy: (Math.random() - 0.5) * 5,
      size: Math.random() * 4 + 2,
      life: 25,
      color
    });
  }
}

function updatePlayer(dt) {
  if (keys["ArrowLeft"] || keys["a"] || keys["A"]) player.x -= player.speed * dt * 60;
  if (keys["ArrowRight"] || keys["d"] || keys["D"]) player.x += player.speed * dt * 60;

  if (touchTargetX !== null) {
    const target = touchTargetX - player.width / 2;
    const diff = target - player.x;
    player.x += diff * Math.min(1, dt * 15);
  }

  if (keys[" "] || isMobile) shoot();
  player.x = Math.max(0, Math.min(canvas.width - player.width, player.x));
}

function updateBullets(dt) {
  bullets.forEach(ball => ball.y -= ball.speed * dt * 60);
  bullets = bullets.filter(ball => ball.y + ball.height > 0);
  enemyBullets.forEach(divot => divot.y += divot.speed * dt * 60);
  enemyBullets = enemyBullets.filter(divot => divot.y < canvas.height);
}

function updateEnemies(dt) {
  const aliveEnemies = enemies.filter(enemy => enemy.alive);
  if (!aliveEnemies.length) return;

  const dx = enemyDirection * enemySpeed * dt * 60;
  const leftEdge = Math.min(...aliveEnemies.map(enemy => enemy.x));
  const rightEdge = Math.max(...aliveEnemies.map(enemy => enemy.x + enemy.width));
  const willHitLeft = leftEdge + dx <= 10;
  const willHitRight = rightEdge + dx >= canvas.width - 10;

  if (willHitLeft || willHitRight) {
    enemyDirection *= -1;

    // Important: this must stay a fixed step, not delta-time scaled.
    // Otherwise slow mobile frames can make the whole group suddenly fall.
    aliveEnemies.forEach(enemy => {
      enemy.y += enemyDrop;
      enemy.x = Math.max(10, Math.min(canvas.width - 10 - enemy.width, enemy.x));
    });
  } else {
    aliveEnemies.forEach(enemy => {
      enemy.x += dx;
    });
  }

  aliveEnemies.forEach(enemy => {
    if (enemy.y + enemy.height >= player.y) endGame();
  });
}

function updateParticles(dt) {
  particles.forEach(p => {
    p.x += p.vx * dt * 60;
    p.y += p.vy * dt * 60;
    p.life -= dt * 60;
  });
  particles = particles.filter(p => p.life > 0);
}

function isColliding(a, b) {
  return a.x < b.x + b.width &&
         a.x + a.width > b.x &&
         a.y < b.y + b.height &&
         a.y + a.height > b.y;
}

function endGame() {
  if (!gameOver) {
    gameOver = true;
    showSubmitBox();
  }
}

function checkCollisions() {
  bullets.forEach(ball => {
    enemies.forEach(enemy => {
      if (enemy.alive && isColliding(ball, enemy)) {
        enemy.alive = false;
        ball.dead = true;
        score += enemy.points;
        createExplosion(enemy.x + enemy.width / 2, enemy.y + enemy.height / 2, "#ffffff");
      }
    });
  });

  bullets = bullets.filter(ball => !ball.dead);

  enemyBullets.forEach(divot => {
    if (isColliding(divot, player)) {
      divot.dead = true;
      player.lives--;
      createExplosion(player.x + player.width / 2, player.y + player.height / 2, "#eadb9b");
      if (player.lives <= 0) endGame();
    }
  });

  enemyBullets = enemyBullets.filter(divot => !divot.dead);

  if (enemies.every(enemy => !enemy.alive)) nextLevel();
}

function getCourseLayout() {
  return COURSE_LAYOUTS[(level - 1) % COURSE_LAYOUTS.length];
}

function drawHazardEllipse(hazard) {
  ctx.beginPath();
  ctx.ellipse(hazard.x, hazard.y, hazard.rx, hazard.ry, hazard.rot, 0, Math.PI * 2);
  ctx.fill();
}

function drawCourse() {
  for (let i = 0; i < canvas.width; i += 80) {
    ctx.fillStyle = i % 160 === 0 ? "#3f8f3f" : "#347f35";
    ctx.fillRect(i, 0, 80, canvas.height);
  }

  ctx.fillStyle = "#255f2b";
  ctx.fillRect(0, 0, 25, canvas.height);
  ctx.fillRect(canvas.width - 25, 0, 25, canvas.height);

  const layout = getCourseLayout();

  ctx.fillStyle = "#e5d393";
  layout.bunkers.forEach(drawHazardEllipse);

  ctx.fillStyle = "#4ca3dd";
  layout.water.forEach(drawHazardEllipse);
}

function update(dt) {
  if (started && !gameOver) {
    updatePlayer(dt);
    updateBullets(dt);
    updateEnemies(dt);
    enemyShoot();
    checkCollisions();
    updateParticles(dt);
  }
}

function draw() {
  ctx.clearRect(0, 0, canvas.width, canvas.height);
  drawCourse();
  drawPlayer();
  enemies.forEach(enemy => { if (enemy.alive) drawEnemy(enemy); });
  drawBullets();
  drawParticles();
  drawHud();
  if (gameOver) drawMessage("ROUND OVER", "Enter your name on the leaderboard");
}

function gameLoop(timestamp) {
  if (!lastFrameTime) lastFrameTime = timestamp;
  let dt = (timestamp - lastFrameTime) / 1000;
  lastFrameTime = timestamp;
  dt = Math.min(dt, 0.05);

  update(dt);
  draw();
  requestAnimationFrame(gameLoop);
}

document.addEventListener("keydown", event => {
  if (!started && event.target.tagName !== "INPUT") startGame();

  keys[event.key] = true;
  if (event.key === "r" || event.key === "R") resetGame();
  if (event.key === " ") event.preventDefault();
});

document.addEventListener("keyup", event => {
  keys[event.key] = false;
});

function startGameFromTouch() {
  if (!started) startGame();
}

function touchToCanvasX(event) {
  const touch = event.touches[0] || event.changedTouches[0];
  const rect = canvas.getBoundingClientRect();

  // Use the whole screen width as the control surface,
  // then map that to the internal canvas coordinate system.
  const xRatio = touch.clientX / window.innerWidth;
  return Math.max(0, Math.min(canvas.width, xRatio * canvas.width));
}

function touchIsForGame(event) {
  const blocked = event.target.closest("button, input, .mobile-score-screen, .mobile-leaderboard-screen, #splash");
  return started && !gameOver && !blocked;
}

document.addEventListener("touchstart", event => {
  if (!touchIsForGame(event)) return;
  startGameFromTouch();
  isTouching = true;
  touchTargetX = touchToCanvasX(event);
  event.preventDefault();
}, { passive: false });

document.addEventListener("touchmove", event => {
  if (!isTouching || !touchIsForGame(event)) return;
  touchTargetX = touchToCanvasX(event);
  event.preventDefault();
}, { passive: false });

document.addEventListener("touchend", event => {
  if (isTouching) {
    isTouching = false;
    event.preventDefault();
  }
}, { passive: false });

createEnemies();
loadLeaderboard();
gameLoop();
function fitMobileGameToScreen() {
  if (!isMobile) return;

  const title = document.querySelector("main h1");
  const info = document.querySelector(".info");
  const verticalPadding = 18;
  const usedHeight = title.offsetHeight + info.offsetHeight + verticalPadding;
  const availableHeight = Math.max(220, window.innerHeight - usedHeight);
  const availableWidth = window.innerWidth - 12;

  const scale = Math.min(availableWidth / canvas.width, availableHeight / canvas.height);
  canvas.style.width = `${Math.floor(canvas.width * scale)}px`;
  canvas.style.height = `${Math.floor(canvas.height * scale)}px`;
}

window.addEventListener("resize", fitMobileGameToScreen);
window.addEventListener("orientationchange", () => setTimeout(fitMobileGameToScreen, 250));
setTimeout(fitMobileGameToScreen, 100);
</script>
</body>
</html>
'''


if __name__ == "__main__":
    init_db()
    app.run(host="0.0.0.0", port=4000, debug=True)
