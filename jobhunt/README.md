# Job Hunt Application

Automated job hunting assistant with resume parsing, application tracking, and AI-powered features.

## Features

- **Resume Parsing** - Upload PDF resumes, auto-extract info with LLM
- **Job Search** - Search jobs from LinkedIn, Indeed
- **Application Tracking** - Track status, interviews, follow-ups
- **Auto-Apply** - Fill job application forms automatically
- **Email Outreach** - Generate cold emails, follow-ups, thank yous
- **Interview Prep** - AI-generated practice questions
- **PostgreSQL Database** - Production-ready data storage

## Quick Start

### Local Development

```bash
# Install dependencies
pip install -r jobhunt/requirements.txt

# Set up PostgreSQL
createdb jobhunt

# Run the app
cd jobhunt
DATABASE_URL=postgresql://localhost/jobhunt python -m web.app
```

### Docker

```bash
cd jobhunt
docker-compose up --build
```

Access at http://localhost:5001

## Environment Variables

| Variable | Description | Default |
|----------|-------------|---------|
| DATABASE_URL | PostgreSQL connection string | postgresql://localhost/jobhunt |
| PORT | Server port | 5001 |
| FLASK_DEBUG | Debug mode | false |
| SECRET_KEY | Flask secret key | dev-secret-key |
| OLLAMA_HOST | Ollama API URL | http://localhost:11434 |
| LLM_MODEL | LLM model to use | llama3 |

## Production

```bash
# With gunicorn (4 workers)
gunicorn -w 4 -b 0.0.0.0:5001 jobhunt.web.app:app

# Or use Docker
docker build -t jobhunt .
docker run -p 5001:5001 -e DATABASE_URL=postgresql://host:5432/jobhunt jobhunt
```

## Project Structure

```
jobhunt/
├── __init__.py
├── cli.py           # CLI commands
├── database.py      # SQLite (legacy)
├── database_pg.py   # PostgreSQL
├── models.py        # Data models
├── parser.py        # Resume parser
├── scraper.py        # Job scraper
├── form_filler.py   # Auto-apply
├── emailer.py       # Email composer
├── interviews.py    # Interview prep
├── web/
│   ├── app.py       # Flask app
│   ├── templates/  # HTML templates
│   └── static/      # CSS/JS
├── Dockerfile
├── docker-compose.yml
├── requirements.txt
└── .env.example
```

## API Endpoints

- `POST /api/resume/parse` - Parse uploaded PDF
- `POST /api/resume/save-parsed` - Save parsed resume
- `POST /api/jobs/search` - Search jobs
- `POST /api/apply` - Auto-apply to job
- `POST /api/email/generate` - Generate email
- `GET /api/stats` - Get dashboard stats
