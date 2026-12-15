      *>----------------------------------------------------------------
      *> STATREC - Transaction status record (48 characters)
      *>   One line per input transaction: POSTED or REJECTED + reason.
      *>----------------------------------------------------------------
       01  TXN-STAT-REC.
           05  TS-REF           PIC X(10).
           05  TS-STATUS        PIC X(08).
           05  TS-REASON        PIC X(30).
