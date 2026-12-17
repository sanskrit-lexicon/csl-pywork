
pwab.sqlite

# Next is done only once.
# No need to redo.
python make_pwab.py pwab_prelim.txt pwab_input.txt
# to update, work with pwab_input.txt
sh redo.sh

12-17-2026  (Uprava H9092; PWK docs/ABBREV_IMPROVEMENT_PLAN_2026-12-16.md, move M2)
make_pwab.py and redo.sh named above are not in this directory (not located in the repository).
Real rebuild route of pwab.sqlite from pwab_input.txt:
  cd v02/makotemplates/pywork/sqlite
  python sqlite_txt.py ../../../distinctfiles/pw/pywork/pwab/pwab_input.txt pwab.sqlite pwab
  (then move pwab.sqlite to web/sqlite/, as redo.sh does for the other tooltip databases)
Reconciler and drift gate (python >= 3.9, standard library only):
  python pwab_reconcile.py census  --source <csl-orig/v02/pw/pw.txt> [--json out.json] [--md out.md]
  python pwab_reconcile.py apply   --add <pending-rows file>     # atomic write, idempotent
  python pwab_reconcile.py manifest                              # per-row sha256 -> pwab_rows.sha256
  python pwab_reconcile.py check   --source <csl-orig/v02/pw/pw.txt>   # drift gate, exit 0 = PASS
  python pwab_reconcile.py selftest
12 rows added, the attested <ab> labels that had no tooltip: a. a. O., Aufl., Bedd., Corrigg.,
demonstrat., folg., log., rel., u. d., uberh., Unterschrr., vergl.
Rows and their provenance: pwab_pending_H9092_2026-12-17.txt. Coverage after: 296 / 296.
