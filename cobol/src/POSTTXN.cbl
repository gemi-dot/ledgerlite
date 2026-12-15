      *>****************************************************************
      *> POSTTXN - LedgerLite end-of-day transaction posting batch
      *>   Files are named like mainframe DD statements. Set the
      *>   environment variable DD_<name> to the real path:
      *>   Reads : ACCTIN   account master
      *>           TXNIN    today's transactions
      *>   Writes: ACCTOUT  updated account master
      *>           TXNSTAT  one status line per transaction
      *>           REJECTS  invalid transactions
      *>           REPORT   posting summary report
      *>****************************************************************
       IDENTIFICATION DIVISION.
       PROGRAM-ID. POSTTXN.

       ENVIRONMENT DIVISION.
       INPUT-OUTPUT SECTION.
       FILE-CONTROL.
           SELECT ACCT-IN   ASSIGN TO "ACCTIN"
               ORGANIZATION IS LINE SEQUENTIAL.
           SELECT TXN-IN    ASSIGN TO "TXNIN"
               ORGANIZATION IS LINE SEQUENTIAL.
           SELECT ACCT-OUT  ASSIGN TO "ACCTOUT"
               ORGANIZATION IS LINE SEQUENTIAL.
           SELECT STAT-OUT  ASSIGN TO "TXNSTAT"
               ORGANIZATION IS LINE SEQUENTIAL.
           SELECT REJ-OUT   ASSIGN TO "REJECTS"
               ORGANIZATION IS LINE SEQUENTIAL.
           SELECT RPT-OUT   ASSIGN TO "REPORT"
               ORGANIZATION IS LINE SEQUENTIAL.

       DATA DIVISION.
       FILE SECTION.
       FD  ACCT-IN.
       COPY ACCTREC REPLACING LEADING ==XX-== BY ==AI-==.

       FD  TXN-IN.
       COPY TXNREC.

       FD  ACCT-OUT.
       COPY ACCTREC REPLACING LEADING ==XX-== BY ==AO-==.

       FD  STAT-OUT.
       COPY STATREC.

       FD  REJ-OUT.
       01  REJ-OUT-REC.
           05  RJ-TXN           PIC X(30).
           05  FILLER           PIC X(01).
           05  RJ-REASON        PIC X(30).

       FD  RPT-OUT.
       01  RPT-OUT-REC          PIC X(80).

       WORKING-STORAGE SECTION.
       01  WS-FLAGS.
           05  WS-ACCT-EOF      PIC X VALUE "N".
               88  ACCT-EOF         VALUE "Y".
           05  WS-TXN-EOF       PIC X VALUE "N".
               88  TXN-EOF          VALUE "Y".
           05  WS-FOUND         PIC X VALUE "N".
               88  FOUND            VALUE "Y".
       01  WS-REASON            PIC X(30).

      *> In-memory account table (up to 500 accounts)
       01  WS-ACCT-COUNT        PIC 9(4) VALUE 0.
       01  WS-ACCT-TABLE.
           05  WS-ACCT OCCURS 500 TIMES INDEXED BY IX.
               10  T-ID         PIC X(10).
               10  T-NAME       PIC X(30).
               10  T-BALANCE    PIC S9(9)V99.

       01  WS-COUNTERS.
           05  WS-TXN-READ      PIC 9(6) VALUE 0.
           05  WS-TXN-POSTED    PIC 9(6) VALUE 0.
           05  WS-TXN-REJECTED  PIC 9(6) VALUE 0.
           05  WS-TOTAL-DEP     PIC 9(11)V99 VALUE 0.
           05  WS-TOTAL-WD      PIC 9(11)V99 VALUE 0.

      *> Report lines
       01  RPT-TITLE.
           05  FILLER  PIC X(80) VALUE
               "LEDGERLITE - END OF DAY POSTING REPORT".
       01  RPT-DASH             PIC X(80) VALUE ALL "-".
       01  RPT-HEAD.
           05  FILLER  PIC X(12) VALUE "ACCOUNT".
           05  FILLER  PIC X(32) VALUE "NAME".
           05  FILLER  PIC X(20) VALUE "     CLOSING BALANCE".
       01  RPT-DETAIL.
           05  RD-ID            PIC X(10).
           05  FILLER           PIC X(02) VALUE SPACES.
           05  RD-NAME          PIC X(30).
           05  FILLER           PIC X(02) VALUE SPACES.
           05  RD-BALANCE       PIC -ZZZ,ZZZ,ZZ9.99.
       01  RPT-TOTAL.
           05  RT-LABEL         PIC X(30).
           05  RT-VALUE         PIC ZZ,ZZZ,ZZZ,ZZ9.99.
       01  RPT-COUNT.
           05  RC-LABEL         PIC X(30).
           05  RC-VALUE         PIC ZZZ,ZZ9.

       PROCEDURE DIVISION.
       0000-MAIN.
           PERFORM 1000-LOAD-ACCOUNTS
           PERFORM 2000-POST-TRANSACTIONS
           PERFORM 3000-WRITE-ACCOUNTS
           PERFORM 4000-WRITE-REPORT
           DISPLAY "POSTTXN complete. Posted: " WS-TXN-POSTED
                   "  Rejected: " WS-TXN-REJECTED
           STOP RUN.

       1000-LOAD-ACCOUNTS.
           OPEN INPUT ACCT-IN
           PERFORM UNTIL ACCT-EOF
               READ ACCT-IN
                   AT END
                       SET ACCT-EOF TO TRUE
                   NOT AT END
                       ADD 1 TO WS-ACCT-COUNT
                       SET IX TO WS-ACCT-COUNT
                       MOVE AI-ID      TO T-ID (IX)
                       MOVE AI-NAME    TO T-NAME (IX)
                       MOVE AI-BALANCE TO T-BALANCE (IX)
               END-READ
           END-PERFORM
           CLOSE ACCT-IN.

       2000-POST-TRANSACTIONS.
           OPEN INPUT TXN-IN
           OPEN OUTPUT REJ-OUT STAT-OUT
           PERFORM UNTIL TXN-EOF
               READ TXN-IN
                   AT END
                       SET TXN-EOF TO TRUE
                   NOT AT END
                       ADD 1 TO WS-TXN-READ
                       PERFORM 2100-APPLY-ONE
               END-READ
           END-PERFORM
           CLOSE TXN-IN REJ-OUT STAT-OUT.

       2100-APPLY-ONE.
           MOVE "N" TO WS-FOUND
           PERFORM VARYING IX FROM 1 BY 1
                   UNTIL IX > WS-ACCT-COUNT OR FOUND
               IF T-ID (IX) = TI-ACCT-ID
                   SET FOUND TO TRUE
               END-IF
           END-PERFORM
      *>   The loop steps one past the match, so step back
           IF FOUND
               SET IX DOWN BY 1
           END-IF

           EVALUATE TRUE
               WHEN NOT FOUND
                   MOVE "ACCOUNT NOT FOUND" TO WS-REASON
                   PERFORM 2900-REJECT
               WHEN TI-AMOUNT NOT NUMERIC OR TI-AMOUNT = 0
                   MOVE "INVALID AMOUNT" TO WS-REASON
                   PERFORM 2900-REJECT
               WHEN TI-DEPOSIT
                   ADD TI-AMOUNT TO T-BALANCE (IX)
                   ADD TI-AMOUNT TO WS-TOTAL-DEP
                   PERFORM 2800-POSTED
               WHEN TI-WITHDRAWAL
                   IF TI-AMOUNT > T-BALANCE (IX)
                       MOVE "INSUFFICIENT FUNDS" TO WS-REASON
                       PERFORM 2900-REJECT
                   ELSE
                       SUBTRACT TI-AMOUNT FROM T-BALANCE (IX)
                       ADD TI-AMOUNT TO WS-TOTAL-WD
                       PERFORM 2800-POSTED
                   END-IF
               WHEN OTHER
                   MOVE "INVALID TRANSACTION TYPE" TO WS-REASON
                   PERFORM 2900-REJECT
           END-EVALUATE.

       2800-POSTED.
           MOVE TI-REF     TO TS-REF
           MOVE "POSTED"   TO TS-STATUS
           MOVE SPACES     TO TS-REASON
           WRITE TXN-STAT-REC
           ADD 1 TO WS-TXN-POSTED.

       2900-REJECT.
           MOVE SPACES     TO REJ-OUT-REC
           MOVE TXN-IN-REC TO RJ-TXN
           MOVE WS-REASON  TO RJ-REASON
           WRITE REJ-OUT-REC
           MOVE TI-REF     TO TS-REF
           MOVE "REJECTED" TO TS-STATUS
           MOVE WS-REASON  TO TS-REASON
           WRITE TXN-STAT-REC
           ADD 1 TO WS-TXN-REJECTED.

       3000-WRITE-ACCOUNTS.
           OPEN OUTPUT ACCT-OUT
           PERFORM VARYING IX FROM 1 BY 1 UNTIL IX > WS-ACCT-COUNT
               MOVE T-ID (IX)      TO AO-ID
               MOVE T-NAME (IX)    TO AO-NAME
               MOVE T-BALANCE (IX) TO AO-BALANCE
               WRITE AO-ACCT-REC
           END-PERFORM
           CLOSE ACCT-OUT.

       4000-WRITE-REPORT.
           OPEN OUTPUT RPT-OUT
           WRITE RPT-OUT-REC FROM RPT-TITLE
           WRITE RPT-OUT-REC FROM RPT-DASH
           WRITE RPT-OUT-REC FROM RPT-HEAD
           WRITE RPT-OUT-REC FROM RPT-DASH
           PERFORM VARYING IX FROM 1 BY 1 UNTIL IX > WS-ACCT-COUNT
               MOVE T-ID (IX)      TO RD-ID
               MOVE T-NAME (IX)    TO RD-NAME
               MOVE T-BALANCE (IX) TO RD-BALANCE
               WRITE RPT-OUT-REC FROM RPT-DETAIL
           END-PERFORM
           WRITE RPT-OUT-REC FROM RPT-DASH
           MOVE "Transactions read:"     TO RC-LABEL
           MOVE WS-TXN-READ              TO RC-VALUE
           WRITE RPT-OUT-REC FROM RPT-COUNT
           MOVE "Transactions posted:"   TO RC-LABEL
           MOVE WS-TXN-POSTED            TO RC-VALUE
           WRITE RPT-OUT-REC FROM RPT-COUNT
           MOVE "Transactions rejected:" TO RC-LABEL
           MOVE WS-TXN-REJECTED          TO RC-VALUE
           WRITE RPT-OUT-REC FROM RPT-COUNT
           MOVE "Total deposits:"        TO RT-LABEL
           MOVE WS-TOTAL-DEP             TO RT-VALUE
           WRITE RPT-OUT-REC FROM RPT-TOTAL
           MOVE "Total withdrawals:"     TO RT-LABEL
           MOVE WS-TOTAL-WD              TO RT-VALUE
           WRITE RPT-OUT-REC FROM RPT-TOTAL
           CLOSE RPT-OUT.
