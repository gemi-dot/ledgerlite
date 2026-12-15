# LedgerLite

**A mini core-banking system with a real COBOL batch engine behind a modern web app.**

Many banks still post their transactions overnight with COBOL batch programs, while customers and staff use modern web and mobile apps during the day. LedgerLite rebuilds that pattern at small scale: a **GnuCOBOL** end-of-day batch, wrapped by a **Django REST** API, with a **Next.js** front end.

![LedgerLite demo: a teller enters a withdrawal, the admin runs the COBOL batch, and the customer sees the new balance](docs/screenshots/demo.gif)

## How it works

1. **Tellers enter deposits and withdrawals** in the web app. They are saved as *pending*; balances don't change yet.
2. **An admin runs the end-of-day batch.** Django exports accounts and pending transactions to fixed-width files.
3. **The COBOL program `POSTTXN` posts them**: it validates each transaction, updates balances, rejects bad ones with a reason, and writes a report.
4. **Django imports the results** in one database transaction, and customers see their new posted balances.

```mermaid
flowchart LR
    A[Next.js web app] -->|REST + JWT| B[Django API]
    B -->|fixed-width files| C[GnuCOBOL POSTTXN]
    C -->|new balances, statuses, report| B
    B --> D[(Database)]
```

## Tech stack

| Layer | Technology |
|-------|-----------|
| Batch engine | GnuCOBOL 3, copybooks, line-sequential files, DD-style file assignment |
| Backend | Python, Django 6, Django REST framework, JWT auth (SimpleJWT) |
| Front end | Next.js 16 (App Router), React 19, TypeScript, Tailwind CSS |
| Data | SQLite (development) |

## What this project demonstrates

- **Legacy integration:** a modern API driving a COBOL batch through file interfaces, the way real mainframe modernization projects connect old and new systems.
- **COBOL fundamentals:** copybooks shared across record layouts, `EVALUATE`, `88`-level conditions, in-memory tables with `OCCURS`, edited `PIC` fields for reports.
- **Matching record contracts across languages:** the same field sizes run from the COBOL copybooks to the Django models to the TypeScript types.
- **Safe batch processing:** each run gets its own folder of input and output files, COBOL's output is checked before anything is saved, the import is all-or-nothing, and only one batch can run at a time.
- **Role-based access:** customers, tellers and admins each see and do only what their role allows, enforced by the API.
- **Testing:** 17 Django tests, including end-to-end tests that compile and run the real COBOL program.

## Screenshots

| Login | Teller |
|-------|--------|
| ![Login page with demo accounts](docs/screenshots/login.png) | ![Teller page with new transaction form and pending list](docs/screenshots/teller.png) |
| **End of day (admin)** | **Customer accounts** |
| ![Admin end-of-day page with batch results, rejects and the COBOL report](docs/screenshots/batch.png) | ![Customer dashboard with posted balance and history](docs/screenshots/dashboard.png) |

## Quick start

Needs GnuCOBOL (`cobc`), Python 3.12+ and Node 20.9+. First-time setup is in [backend/README.md](backend/README.md) and [frontend/README.md](frontend/README.md).

Run each in its own Terminal window:

```bash
# 1. The API
cd backend && source .venv/bin/activate && python manage.py runserver

# 2. The web app
cd frontend && npm run dev
```

Open http://localhost:3000 and log in as `teller` / `teller12345` to enter transactions, then as `admin` / `admin12345` to run the batch.

To try the COBOL program on its own with the sample files: `./cobol/run.sh`

## Project layout
```
ledgerlite/
  cobol/
    copybooks/   ACCTREC, TXNREC, STATREC record layouts
    src/         POSTTXN.cbl  end-of-day posting batch
    samples/     sample input files for run.sh
    run.sh       compile + run on the samples
    runs/        one folder per batch run from Django (generated)
  backend/       Django REST API (see backend/README.md)
  frontend/      Next.js pages for customers, tellers and admins (see frontend/README.md)
  docs/          screenshots
```

## Record layouts
**Account, ACCTREC (52 chars)**

| Field   | Pos   | Len | COBOL PIC |
|---------|-------|-----|-----------|
| ID      | 1-10  | 10  | X(10) |
| Name    | 11-40 | 30  | X(30) |
| Balance | 41-52 | 12  | S9(9)V99 SIGN LEADING SEPARATE (`+00001500000` = 15,000.00) |

**Transaction, TXNREC (30 chars)**

| Field  | Pos   | Len | COBOL PIC |
|--------|-------|-----|-----------|
| Ref    | 1-10  | 10  | X(10), the Django transaction ID (`0000000042`) |
| Acct   | 11-20 | 10  | X(10) |
| Type   | 21    | 1   | X (`D` deposit, `W` withdrawal) |
| Amount | 22-30 | 9   | 9(7)V99 (`000500000` = 5,000.00) |

**Status, STATREC (48 chars)**: Ref X(10), Status X(8) `POSTED`/`REJECTED`, Reason X(30)

## File names work like JCL DD statements
The program opens logical names (`ACCTIN`, `TXNIN`, `ACCTOUT`, `TXNSTAT`, `REJECTS`, `REPORT`). GnuCOBOL looks up `DD_<name>` environment variables to find the real file, so Django can point each run at its own folder, just as JCL does on a mainframe.

## Roadmap
- **AI COBOL explainer:** upload a `.cbl` file and get plain-English documentation of its business rules from an LLM.
- **AI-assisted translation with proof:** translate `POSTTXN` to Python with an LLM, then run both versions on the same input files and compare every output record.
- **Monthly interest batch** (`INTCALC.cbl`).
