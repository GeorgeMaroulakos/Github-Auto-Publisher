import os
import sys
import json
import shutil
import subprocess
from pathlib import Path
from dotenv import load_dotenv
from google import genai
from github import Github

load_dotenv()

IGNORE_DIRS = {
    ".git", "node_modules", "__pycache__", "venv", ".venv",
    "Library", "Temp", "Obj", "Build", "Builds", "dist", "build", ".idea", ".vscode"
}
IGNORE_FILES = {".env", ".DS_Store"}


TEXT_EXTS = {
    ".py", ".js", ".ts", ".cs", ".cpp", ".c", ".h", ".java", ".ino",
    ".html", ".css", ".json", ".yaml", ".yml", ".toml", ".md", ".txt",
    ".asc", ".cir", ".net", ".lib", ".sub", ".asy",
    ".kicad_sch", ".kicad_pcb", ".kicad_pro",
}


def setup_env_if_missing():
    """Αν δεν υπάρχουν τα keys στο .env, τα ζητάει μία φορά και τα αποθηκεύει."""
    gemini_key = os.getenv("GEMINI_API_KEY")
    github_token = os.getenv("GITHUB_TOKEN")

    if not gemini_key or not github_token:
        print("[!] Δεν βρέθηκαν τα API keys. Πάμε να τα ρυθμίσουμε μία φορά:")
        if not gemini_key:
            gemini_key = input("Βάλε το δικό σου GEMINI_API_KEY: ").strip()
        if not github_token:
            github_token = input("Βάλε το δικό σου GITHUB_TOKEN: ").strip()

        env_path = Path(__file__).parent / ".env"
        env_path.write_text(
            f"GEMINI_API_KEY={gemini_key}\nGITHUB_TOKEN={github_token}\n",
            encoding="utf-8"
        )
        os.environ["GEMINI_API_KEY"] = gemini_key
        os.environ["GITHUB_TOKEN"] = github_token
        print(f"[✓] Αποθηκεύτηκαν στο {env_path}\n")


def scan_project(project_path: Path):
    """Διαβάζει όλο τον φάκελο και επιστρέφει τη λίστα αρχείων + δείγματα περιεχομένου."""
    tree = []
    samples = []

    for root, dirs, files in os.walk(project_path):
        dirs[:] = [d for d in dirs if d not in IGNORE_DIRS]
        rel_root = Path(root).relative_to(project_path)

        for file in files:
            if file in IGNORE_FILES:
                continue
            rel_path = (rel_root / file) if str(rel_root) != "." else Path(file)
            tree.append(str(rel_path))

            full_path = Path(root) / file
            if full_path.suffix.lower() in TEXT_EXTS and len(samples) < 10:
                try:
                    content = full_path.read_text(encoding="utf-8", errors="ignore")[:4000]
                    samples.append(f"--- {rel_path} ---\n{content}")
                except Exception:
                    pass

    return "\n".join(tree), "\n\n".join(samples)



def organize_project(project_path: Path, tree: str, client: genai.Client):
    """Ζητάει από το Gemini ένα JSON με τις μετακινήσεις αρχείων σε καθαρούς φακέλους."""
    prompt = f"""
Έχω έναν φάκελο project με τα παρακάτω αρχεία:
{tree}

Οργάνωσέ τα σε λογικούς φακέλους (π.χ. src/, docs/, schematics/, cad/, images/, simulations/, config/) ανάλογα με το τι είναι το project.

Επίστρεψε ΜΟΝΟ ένα έγκυρο JSON dictionary όπου:
- key = το τωρινό relative path του αρχείου
- value = το νέο relative path του αρχείου
Αν ένα αρχείο πρέπει να μείνει στο root (π.χ. README.md, .gitignore, LICENSE), μην το βάλεις στο JSON.
"""
    resp = client.models.generate_content(
        model="gemini-3.5-flash-lite",
        contents=prompt,
        config={"response_mime_type": "application/json"},
    )
    moves = json.loads(resp.text)

    if not moves:
        print("[i] Δεν χρειάζεται αναδιοργάνωση.")
        return

    print("\n[+] Προτεινόμενη οργάνωση:")
    for old, new in moves.items():
        print(f"  {old}  -->  {new}")

    if input("\nΘες να μετακινήσω τα αρχεία έτσι; (y/n): ").strip().lower() != "y":
        return

    for old, new in moves.items():
        src = project_path / old
        dst = project_path / new
        if src.exists() and not dst.exists():
            dst.parent.mkdir(parents=True, exist_ok=True)
            shutil.move(str(src), str(dst))
    print("[✓] Ο φάκελος οργανώθηκε!")


def generate_readme(project_name: str, tree: str, samples: str, client: genai.Client) -> str:
    """Ζητάει από το Gemini να γράψει το README.md με βάση την τελική δομή."""
    prompt = f"""
Είσαι expert engineer (software, electronics & hardware). Γράψε ένα καθαρό, επαγγελματικό README.md στα Αγγλικά (ή Ελληνικά αν τα ονόματα/σχόλια είναι κυρίως ελληνικά) για το project "{project_name}".

Δομή αρχείων:
{tree}

Δείγματα περιεχομένου:
{samples}

Περιέγραψε:
1. Τίτλο & σύντομη περιγραφή.
2. Features / Key Components.
3. Project Structure.
4. How to Run / Open / Simulate.
Δώσε μόνο το καθαρό Markdown.
"""
    resp = client.models.generate_content(
        model="gemini-3.5-flash-lite",
        contents=prompt,
    )
    return resp.text.strip()


def create_gitignore(project_path: Path):
    """Δημιουργεί ένα βασικό .gitignore αν δεν υπάρχει ήδη."""
    gi_path = project_path / ".gitignore"
    if not gi_path.exists():
        content = "\n".join([
            ".env", "__pycache__/", "*.pyc", "venv/", ".venv/",
            "node_modules/", "Library/", "Temp/", "Builds/", ".DS_Store", ""
        ])
        gi_path.write_text(content, encoding="utf-8")


def push_to_github(project_path: Path, repo_name: str, private: bool):
    """Φτιάχνει νέο repo στο GitHub μέσω API και ανεβάζει τον φάκελο με git εντολές."""
    token = os.getenv("GITHUB_TOKEN")
    g = Github(token)
    user = g.get_user()
    repo = user.create_repo(repo_name, private=private)

    cmds = [
        ["git", "init"],
        ["git", "branch", "-M", "main"],
        ["git", "add", "."],
        ["git", "commit", "-m", "Initial commit (auto-organized)"],
        ["git", "remote", "add", "origin", repo.clone_url],
        ["git", "push", "-u", "origin", "main"],
    ]
    for cmd in cmds:
        subprocess.run(cmd, cwd=project_path, check=True)

    print(f"\n[✓] Έτοιμο! Ανέβηκε εδώ: {repo.html_url}")


def main():
    if len(sys.argv) < 2:
        print("Χρήση: python publish.py <διαδρομή_φακέλου>")
        sys.exit(1)

    project_path = Path(sys.argv[1]).resolve()
    if not project_path.is_dir():
        print(f"Ο φάκελος '{project_path}' δεν υπάρχει.")
        sys.exit(1)

    setup_env_if_missing()

    client = genai.Client(api_key=os.getenv("GEMINI_API_KEY"))
    project_name = project_path.name

    print(f"[*] Σάρωση φακέλου: {project_path}")
    tree, _ = scan_project(project_path)
    organize_project(project_path, tree, client)

    print("\n[*] Δημιουργία README.md...")
    tree, samples = scan_project(project_path)
    readme_text = generate_readme(project_name, tree, samples, client)

    print("\n" + "=" * 50)
    print(readme_text)
    print("=" * 50 + "\n")

    if input("Αποθήκευση README.md; (y/n): ").strip().lower() != "y":
        return

    (project_path / "README.md").write_text(readme_text, encoding="utf-8")
    create_gitignore(project_path)

    if input("Upload στο GitHub; (y/n): ").strip().lower() == "y":
        repo_name = input(f"Όνομα repo [{project_name}]: ").strip() or project_name
        private = input("Private; (y/n) [n]: ").strip().lower() == "y"
        push_to_github(project_path, repo_name, private)


if __name__ == "__main__":
    main()