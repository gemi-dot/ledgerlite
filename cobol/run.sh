#!/bin/bash
# Compile and run the LedgerLite posting batch on the sample files.
# The DD_ variables work like JCL DD statements: they tell the
# program which real file each logical file name points to.
set -e
cd "$(dirname "$0")"
mkdir -p bin output
cobc -x -I copybooks -o bin/posttxn src/POSTTXN.cbl

export DD_ACCTIN=samples/accounts.dat
export DD_TXNIN=samples/transactions.dat
export DD_ACCTOUT=output/accounts-new.dat
export DD_TXNSTAT=output/txn-status.dat
export DD_REJECTS=output/rejects.dat
export DD_REPORT=output/report.txt

./bin/posttxn
echo
cat output/report.txt
echo
echo "Transaction status:"
cat output/txn-status.dat
echo
echo "Rejected transactions:"
cat output/rejects.dat
