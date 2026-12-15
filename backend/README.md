# LedgerLite backend (Django REST)

## Setup (macOS)
Needs Python 3.12+ and GnuCOBOL (`cobc --version` should work).

```bash
cd ~/Desktop/SoftWorks/ledgerlite/backend
python3 -m venv .venv
source .venv/bin/activate          # run this every time you open a new Terminal
pip install -r requirements.txt
python manage.py migrate
python manage.py seed_demo
python manage.py test banking      # 17 tests, including real COBOL runs
python manage.py runserver
```

If `cobc` is not on your PATH, point Django at it:
`export COBC=/opt/local/bin/cobc`

## Demo logins (from `seed_demo`)
| User   | Password    | Role |
|--------|-------------|------|
| admin  | admin12345  | Admin: runs the batch, opens /admin/ |
| teller | teller12345 | Teller: enters transactions |
| juan   | juan12345   | Customer |
| maria  | maria12345  | Customer |
| jose   | jose12345   | Customer |

`python manage.py seed_demo --reset` restores opening balances and clears all transactions.

## API
| Method | URL | Who | Does |
|--------|-----|-----|------|
| POST | `/api/token/` | Anyone | Log in: `{"username","password"}` returns `access` and `refresh` tokens |
| POST | `/api/token/refresh/` | Anyone | New access token from a refresh token |
| GET  | `/api/me/` | Logged in | Username, role, name |
| GET  | `/api/accounts/` | Logged in | Customers: own accounts. Staff: all |
| GET  | `/api/transactions/?status=PENDING&account=ACC0000001` | Logged in | Filtered list |
| POST | `/api/transactions/` | Teller, admin | `{"account":"ACC0000001","type":"D","amount":"500.00"}`, starts as PENDING |
| POST | `/api/batch/run/` | Admin | Runs the COBOL end-of-day batch |
| GET  | `/api/batch/runs/` | Admin | Past runs with the COBOL report |

Send the token on every call: `Authorization: Bearer <access token>`.

You can also browse the API at http://127.0.0.1:8000/api/ after logging in at http://127.0.0.1:8000/admin/.

## Try it from Terminal
```bash
TOKEN=$(curl -s -X POST http://127.0.0.1:8000/api/token/ \
  -H 'Content-Type: application/json' \
  -d '{"username":"admin","password":"admin12345"}' \
  | python3 -c "import sys,json; print(json.load(sys.stdin)['access'])")

curl -s -X POST http://127.0.0.1:8000/api/batch/run/ -H "Authorization: Bearer $TOKEN"
```

## Code map
| File | What it does |
|------|--------------|
| `banking/models.py` | Customer, Account, Transaction, BatchRun. Field sizes match the copybooks |
| `banking/services/records.py` | Writes and reads the fixed-width records, one function per copybook |
| `banking/services/batch.py` | The bridge: export, compile if needed, run COBOL, check, import |
| `banking/permissions.py` | Admin, teller and customer roles |
| `banking/views.py`, `serializers.py`, `urls.py` | The REST API |
| `banking/tests.py` | Record-format, permission and end-to-end batch tests |
| `banking/management/commands/seed_demo.py` | Demo data |

## How a batch run stays safe
- Each run writes its files to `cobol/runs/run-NNNNN/in` and `/out`, so every run can be inspected afterwards.
- COBOL's output is checked first: every exported transaction must come back with a status.
- The database is updated inside one transaction, so a failure leaves balances untouched and transactions still PENDING.
- Only one batch can run at a time (a second request gets HTTP 409).
