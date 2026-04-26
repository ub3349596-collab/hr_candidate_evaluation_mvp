# HR Candidate Evaluation Demo MVP

This project is a beginner-friendly internal demo web app for HR candidate evaluation.

It is intentionally simple:

- Python Flask backend
- HTML/CSS/JavaScript frontend
- No database
- JSON-based department configuration
- OpenAI API call from backend only
- Ready to deploy on Render

This is a demo MVP only. It is not a real hiring decision tool, and it should not be used to make actual employment decisions.

## What the app does

1. Shows a pre-filled sample resume.
2. Lets the user choose a department.
3. Sends the resume and selected department criteria to OpenAI from the Flask backend when the user clicks **Evaluate Candidate**.
4. Calculates the final weighted score in Python using the department weights from `departments.json`.
5. Displays the final score, score band, category breakdown, strengths, gaps, and department fit summary.
6. Keeps the API key on the server side only.

## Project files

- `app.py`: Flask app, OpenAI evaluator, response validation, and weighted scoring
- `departments.json`: Department scoring weights and language guidance
- `templates/index.html`: Main UI
- `static/styles.css`: Dashboard styling
- `requirements.txt`: Python dependencies
- `.gitignore`: Common local files to ignore

## Run locally

1. Create and activate a virtual environment:

```bash
python3 -m venv .venv
source .venv/bin/activate
```

2. Install dependencies:

```bash
pip install -r requirements.txt
```

3. Set your OpenAI API key:

```bash
export OPENAI_API_KEY="your_api_key_here"
```

4. Start the Flask app:

```bash
python app.py
```

5. Open your browser and go to:

```text
http://127.0.0.1:5000
```

## Deploy on Render

Create a new **Web Service** on Render and connect this GitHub repository.

Use these settings:

- Build Command: `pip install -r requirements.txt`
- Start Command: `gunicorn app:app`

Add this environment variable in Render:

- `OPENAI_API_KEY`: your OpenAI API key

You can also optionally add:

- `OPENAI_MODEL`: override the default backend model if needed

## Push to GitHub

Example commands:

```bash
git init
git add .
git commit -m "Add HR candidate evaluation demo MVP"
git branch -M main
git remote add origin YOUR_GITHUB_REPO_URL
git push -u origin main
```

## Next step

The current frontend can stay unchanged while you continue improving prompts, validation rules, or deployment settings on the backend.
