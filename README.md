# Github-Auto-Publisher

A Python CLI tool that uses **Gemini AI** to automatically organize messy project folders, generate a clean, professional `README.md`, create a `.gitignore`, and publish the project directly to GitHub in one command.

---

## Features

- **AI-Powered Project Organization:** Scans your folder and suggests a clean directory structure (e.g., `src/`, `docs/`, `schematics/`, `simulations/`, `config/`), moving files only after your confirmation.
- **Automatic README Generation:** Reads your project structure and sample text/code/schematic files to generate a tailored, professional `README.md`.
- **Safe Publishing:** Automatically generates a basic `.gitignore` (protecting `.env`, cache files, and build artifacts) before pushing.
- **One-Command GitHub Deployment:** Creates a new public or private GitHub repository via the GitHub API and runs `git init`, `add`, `commit`, `remote`, and `push` automatically.
- **First-Time Interactive Setup:** If API keys are missing, the script prompts you once and saves them locally to a `.env` file.

---

## Requirements

- **Python 3.10+**
- **Git** installed and configured (`user.name` and `user.email`)
- A **Gemini API Key** (from [Google AI Studio](https://aistudio.google.com/))
- A **GitHub Personal Access Token** (classic token with the `repo` scope)

---

## Installation

1. **Clone the repository:**
   ```bash
   git clone [https://github.com/george569/Github-Auto-Publisher.git](https://github.com/george569/Github-Auto-Publisher.git)
   cd Github-Auto-Publisher
