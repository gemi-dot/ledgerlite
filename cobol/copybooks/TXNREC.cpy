      *>----------------------------------------------------------------
      *> TXNREC - Transaction input record (30 characters)
      *>   TI-REF is the Django transaction id, so results can be
      *>   matched back to the right database row.
      *>----------------------------------------------------------------
       01  TXN-IN-REC.
           05  TI-REF           PIC X(10).
           05  TI-ACCT-ID       PIC X(10).
           05  TI-TYPE          PIC X(01).
               88  TI-DEPOSIT       VALUE "D".
               88  TI-WITHDRAWAL    VALUE "W".
           05  TI-AMOUNT        PIC 9(7)V99.
