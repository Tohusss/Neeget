# Neeget

[![CI/CD](https://github.com/Tohusss/Neeget/actions/workflows/ci.yml/badge.svg)](https://github.com/Tohusss/Neeget/actions/workflows/ci.yml)

A full-stack service marketplace that connects customers with local service providers, with provider onboarding, bookings, live chat and an admin workspace. The backend uses only the Python standard library and SQLite, so there is nothing to install with pip.

![Neeget home page](docs/screenshots/home.png)

## Features

**Customers**
- Sign up, search services and view provider details
- Book, cancel and rate jobs
- Chat with the provider on each booking

**Providers**
- Five-step application with document upload and status tracking
- Accept, decline, start and complete jobs
- See completed job value

**Admins**
- Review provider applications, users, bookings and disputes
- Compare worker performance by date range and export CSV
- Audit log with actor, time and reason

![Provider onboarding](docs/screenshots/signup.png)

## Tech stack

| Layer | Technology |
| --- | --- |
| Backend | Python 3.10+ (`http.server`), SQLite |
| Frontend | HTML, CSS, JavaScript |
| Live chat | Server-Sent Events |
| Tests | `unittest` |

## Getting started

```powershell
git clone https://github.com/Tohusss/Neeget.git
cd Neeget
$env:NEEGET_PASSWORD = "choose-a-long-password"   # 12+ characters
python server.py
```

Open http://127.0.0.1:8000. The admin username is `admin` unless you set `NEEGET_USER`.

## Tests

```powershell
python -m unittest
```

## Run with Docker

```powershell
Copy-Item .env.example .env
notepad .env
docker compose up --build -d
docker compose ps
```

Set your own password (12+ characters) in `.env`, then open http://localhost:8000. The database is kept in the `neeget-data` volume. `docker compose down` stops the app and keeps the data; `docker compose down -v` also deletes the data.

## CI/CD

Every push to `main` and every pull request runs the unit tests, builds the Docker image and smoke tests the running container. A push to `main` then publishes the image to GitHub Container Registry, tagged `latest` and with the commit SHA. The image is published only; it is not deployed to a server.

## Project structure

| Path | Purpose |
| --- | --- |
| `server.py` | HTTP server, admin API and database setup |
| `marketplace.py` | Customer and provider booking flow |
| `onboarding.py` | Provider applications and review |
| `app_sessions.py` | App login sessions and chat |
| `performance.py` | Worker performance reports |
| `public/` | Web pages, styles and scripts |

## Project status

This is a development project, not a production service. Payments are recorded manually and no real money moves. Use fictional data only. Setup details, demo accounts and known limits are in [docs/DEVELOPMENT.md](docs/DEVELOPMENT.md).

## Related

[neeget-mobile](https://github.com/Tohusss/neeget-mobile): the Flutter app for customers and workers.

## Author

**Tauhidul Islam** · [@Tohusss](https://github.com/Tohusss)
