# LedgerLite

A mini core-banking system: a **GnuCOBOL** end-of-day batch engine, a **Django REST** backend, and a **Next.js** front end.

Tellers enter transactions during the day. They stay *pending* until an admin runs the end-of-day batch, the way real banks work: Django exports the data to fixed-width files, the COBOL program posts it, and Django imports the results.

```
Next.js  ->  Django API  ->  fixed-width files  ->  GnuCOBOL POSTTXN
                 ^                                          |
                 +-------- new balances + statuses <--------+
```

## Layout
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

## Quick start
Run each in its own Terminal window:

```bash
# 1. The API (see backend/README.md for first-time setup)
cd backend && source .venv/bin/activate && python manage.py runserver

# 2. The web app (see frontend/README.md)
cd frontend && npm run dev
```
Open http://localhost:3000 and log in as `admin` / `admin12345`.

To try the COBOL program on its own with the sample files: `./cobol/run.sh`
