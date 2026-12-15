# LedgerLite front end (Next.js)

Four pages that talk to the Django REST API with a JWT token:

| Page | Who | What it does |
|------|-----|--------------|
| `/login` | Everyone | Log in. Click a demo account to fill it in |
| `/dashboard` | Customers (staff see all) | Posted balances and transaction history |
| `/teller` | Teller, admin | Enter deposits and withdrawals; see what's pending |
| `/batch` | Admin | Run the GnuCOBOL end-of-day batch; results, rejects and the raw COBOL report |

`/` sends each user to the right page for their role.

## Run it
The Django API must be running first (`python manage.py runserver` in `backend/`).

```bash
cd ~/Desktop/SoftWorks/ledgerlite/frontend
npm install        # first time only
npm run dev
```
Open http://localhost:3000 and log in as `admin` / `admin12345`, `teller` / `teller12345` or `juan` / `juan12345`.

The API address defaults to `http://127.0.0.1:8000`. To change it, copy `.env.local.example` to `.env.local` and edit it.

## Code map
| File | What it does |
|------|--------------|
| `lib/api.ts` | Types matching the Django serializers, token storage, the `api()` fetch helper, `login()` |
| `lib/format.ts` | Peso and date formatting |
| `components/AppShell.tsx` | Checks the login, loads `/api/me/`, blocks the wrong roles, draws the top bar |
| `components/ui.tsx` | Card, Stat, StatusBadge and other small pieces |
| `app/*/page.tsx` | One file per page |

## Checks
```bash
npm run lint
npm run build
```
