"""Copy the built frontend into Vercel's static public directory."""
from pathlib import Path
from shutil import copy2, copytree

root = Path(__file__).resolve().parent.parent
frontend = root / "frontend"
public = root / "public"
for asset in (frontend / "index.html", frontend / "generated" / "app.js", frontend / "generated" / "app.css"):
    if not asset.is_file():
        raise SystemExit(f"Build the frontend first: missing {asset.relative_to(root)}")
public.mkdir(exist_ok=True)
copy2(frontend / "index.html", public / "index.html")
copytree(frontend / "css", public / "css", dirs_exist_ok=True)
copytree(frontend / "generated", public / "generated", dirs_exist_ok=True)
print("Prepared public/index.html and frontend assets")
