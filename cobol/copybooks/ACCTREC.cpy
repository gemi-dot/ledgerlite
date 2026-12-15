      *>----------------------------------------------------------------
      *> ACCTREC - Account master record (52 characters)
      *>   Use: COPY ACCTREC REPLACING LEADING ==XX-== BY ==AI-==.
      *>----------------------------------------------------------------
       01  XX-ACCT-REC.
           05  XX-ID            PIC X(10).
           05  XX-NAME          PIC X(30).
           05  XX-BALANCE       PIC S9(9)V99 SIGN LEADING SEPARATE.
