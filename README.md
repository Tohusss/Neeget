# Neeget — server-backed admin workspace

[![CI/CD](https://github.com/Tohusss/Neeget/actions/workflows/ci.yml/badge.svg)](https://github.com/Tohusss/Neeget/actions/workflows/ci.yml)

Python 3.10+ and SQLite (standard library, no pip dependencies). From the extracted folder in PowerShell:

```powershell
$env:NEEGET_PASSWORD = 'choose-your-own-long-password'
python server.py
```
Open http://127.0.0.1:8000. Username admin (override NEEGET_USER). SQLite is created in data/neeget.sqlite3. Keep that file backed up. To share on the same trusted Wi-Fi, set `$env:HOST='0.0.0.0'` before launching and allow TCP 8000 on the private Windows firewall; friend opens your LAN IP:8000. Do not expose this HTTP development server to the internet. For remote sharing use a properly configured HTTPS reverse proxy and persistent disk, NEEGET_SECURE_COOKIE=1, a strong password, and production server hardening. Static Netlify Drop cannot run this backend.

Features: authenticated admin API, server-side transition validation, shared persistent data, user blocking, provider approvals, booking status changes, dispute resolution with payout/refund approval records, case message notes, audit actor/time/reason, dashboard totals, CSV export. Existing customer/provider HTML remains a design prototype. No payment gateway, external message delivery, actual identity documents, separate admin roles or customer/provider backend. Payment approval is not actual money movement. Seed data is illustrative. Session expires after eight hours or server restart. This is a development implementation, not a production security certification.

## Worker performance
Open AdminPerformance.html from the admin sidebar. Original bookings are migrated to stable worker IDs and scheduled dates without resetting existing records. Filter by worker and date range, view booking graph and comparison, export CSV, and record admin rating/punctuality after completing a booking. Changes are audited and stored in SQLite. Ratings are admin assessments, not customer reviews; missing data stays unknown. Gross completed booking value is not verified earnings. Existing provider/customer prototypes are not integrated. To upgrade, stop the server, back up data/ and replace source files while retaining data/.

## Provider onboarding (new)
From the homepage choose Apply now, or open ProviderSignup.html. Fill the five steps with fictional details and sample JPG/PNG/PDF documents (2 MB each). Save the application ID and private access key. ProviderStatus.html supports status lookup and correction/resubmission. In the admin sidebar open Provider applications, review a profile, download documents, save the verification checklist, schedule an interview, request corrections, approve/reject or suspend/reactivate. Reasons and history are persisted. Approved applicants appear in the provider directory and worker performance selector. Existing demo records are preserved; the new tables are created automatically. Stop the old server and back up the database before upgrading.

Documents and personal fields are stored in SQLite outside the public directory; access keys are hashed. Admin documents require an authenticated session; admin review requires CSRF validation. File signature/size validation is not malware scanning or identity verification. No encryption at rest, OTP, password recovery, email/SMS delivery, automated NID verification, real payment, job acceptance portal or live job dispatch. Interview times are manually communicated and licence expiry is displayed on the profile. Existing booking/payment/dispute features remain limited to their existing data and workflows; approval is not a complete provider login/account system. Use fictional data only, especially with public tunnels. Production use requires hardened hosting, rate limiting, encrypted storage, malware scanning, access control, retention/deletion policy and legal/privacy review. Run `python -m unittest -v` for backend regression tests.

## Integrated marketplace update
Use `http://localhost:8000/` as the launch page. All main modules are linked there. Admin deep links return to their intended page after login. `Marketplace.html` provides real customer registration, approved-provider access using application credentials, booking, accept/decline, start/complete, cancellation, customer rating and stored booking messages. Existing app screens remain design references, not all individually connected. Payment records are unpaid/manual; no actual transfers, automatic NID checks, email/SMS delivery, malware scanning or production deployment are implemented. Use fictional data only. The marketplace uses credentials on each HTTPS request (in-memory UI state), not persistent customer sessions. Before public production, add throttling, proper session management and security review. Run `python -m unittest` for backend tests. Browser testing was blocked by the execution environment's browser policy. HTTP smoke tests cover the main routes and admin API login. On Windows, stop any old server before starting the new folder. Back up the old data directory before copying it to the new folder. Run `python server.py` after setting NEEGET_PASSWORD (12+ characters). Server now prints the listening address.

## Connected mobile screens and live chat

The original mobile screen routes now share a responsive navy/teal app shell and authenticated server sessions. The previous HTML layouts are retained in `public/design-reference/` for reference (their navigation leads to live routes). Open `/Login.html` for customer or approved-provider login. Customers register at `/Signup.html`; providers apply through `/ProviderSignup.html` and use their application ID and private access key after approval. Open a booking and choose Message to chat. The server uses authenticated Server-Sent Events, checks booking ownership, polls stored messages once per second, and streams changes to the browser; the browser reconnects automatically. Text only, no calls, attachments, read receipts or typing indicators. Chat is also persisted in the existing booking records. Use separate browser profiles for the two accounts. Sessions expire after eight hours; customer and provider share one app cookie per browser profile.

Connected routes include login/signup, home, service search, provider details, booking creation and lists, job transitions, rating, chat, customer/provider name and phone, saved addresses, notification preference, booking activity, gross completed job value, support report storage and logout. Payment remains manual/unpaid. Support reports are stored in app profiles but not yet integrated into the admin dispute queue. Password recovery, account deletion, push/email/SMS notifications, withdrawals, online payments and non-operational design/component screens remain unsupported; no simulated success is shown for those actions. Provider profile editing covers name and phone only. The existing desktop marketplace remains available. Back up the old database before upgrading. Use fictional demo data only on public tunnels.

Run `python -m unittest -q` to test backend and HTTP chat delivery. Browser interaction and Cloudflare streaming have not been tested in this environment.

## Marketplace and chat fix
Marketplace now uses the same session login as the app screens. Customer signup signs in automatically. Messages is in both role menus. Conversations require a booking. To test with fictional data, run these PowerShell commands from the project root:

```powershell
$env:NEEGET_DB = "$PWD\data\demo.sqlite3"
$env:NEEGET_PASSWORD = "ChooseYourOwnPassword123!"
python demo_accounts.py
python server.py
```

Copy the generated provider ID and key privately. Open Marketplace.html, create a customer account, book Demo Electrician, and open Messages. Use a separate browser profile or incognito for the provider login. Do not use the demo script on a real database. Backend automated tests pass; browser automation was blocked by the environment. Cloudflare delivery has not been verified.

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
