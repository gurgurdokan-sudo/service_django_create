import re
import shutil
import sys
from pathlib import Path

root = Path.cwd()
compose = root / "docker-compose.yml"
req = root / "requirements.txt"
env = root / ".env"

for p in (compose, req, env):
    if not p.exists():
        sys.exit(f"{p} が見つかりません。リポジトリのルートで実行してください。")

if not re.search(r"^POSTGRES_PASSWORD=.+", env.read_text(), re.M):
    sys.exit(".env に POSTGRES_PASSWORD=現在のパスワード を先に追加してください。")

shutil.copy(compose, compose.with_suffix(".yml.bak"))
shutil.copy(req, req.with_suffix(".txt.bak"))

text = compose.read_text()
text, n1 = re.subn(
    r"command:.*runserver.*",
    "command: gunicorn app.wsgi:application --bind 0.0.0.0:8000 "
    "--workers 2 --threads 2 --timeout 120 "
    "--access-logfile - --error-logfile -",
    text,
)
text, n2 = re.subn(
    r"POSTGRES_PASSWORD:.*",
    "POSTGRES_PASSWORD: ${POSTGRES_PASSWORD:?POSTGRES_PASSWORD is not set in .env}",
    text,
)
compose.write_text(text)

req_text = req.read_text()
if "gunicorn" not in req_text:
    req.write_text(req_text.rstrip("\n") + "\ngunicorn\n")

print(f"command 置換: {n1}件 / POSTGRES_PASSWORD 置換: {n2}件")
print("次に: docker-compose up -d --build web")
