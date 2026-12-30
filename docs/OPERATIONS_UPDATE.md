# BenchDesk operations hub — version 9

This release adds six operational modules and a read-only report center. The
existing role dashboards, lending, kits, inventory, repair, audit and procurement
workflows remain available. The new links are **Operations** and **Insights**.

## Local upgrade

1. Stop the old server and back up your private instance directory.
2. Replace the application source files with the new files; retain your own
   instance directory. The distributed archive contains no database or secret.
3. Install the existing requirements and run:
   `python -m flask --app app check-db`.
4. Run the development server and sign in with an existing role account.

The database migrates automatically from version 8 to version 9. The backup
verification command understands the new schema. Do not downgrade a version 9
database with an older application build.

## Roles and workflows

| Module | Who initiates | Review or completion |
|---|---|---|
| Reservations | Member requests a date range | Lending staff approve, decline, cancel or confirm a matching checkout |
| Preventive maintenance | Stock or technician schedules | Technician starts service and records completion |
| Relocations | Inventory manager proposes | Administrator approves; inventory manager confirms the physical move |
| Room stocktake | Inventory manager opens a frozen equipment list and counts it | Auditor reviews submitted count |
| Consumable inventory | Inventory manager registers/receives stock; member requests supplies | Lending staff issue or decline the request |
| Safety induction | Member requests induction for a registered category | Lending staff records result and expiry |

### Reservation and service rules
- Reservation windows are inclusive, limited to 14 days, and begin within 180 days.
- Staff approval checks open loans, repair holds and other approved reservations.
- The SQLite triggers prevent overlapping checkout or renewal by another member.
  Reservations are plans; actual checkout still uses the existing lending flow.
- Beginning preventive service places a specifically labeled repair hold, which
  cannot be cleared manually while its service task is in progress. Completing
  the plan releases that hold.
- A transfer must be approved, asset must not be on loan or under repair, and
  the original location must still match before relocation.
- The stocktake list is frozen when the room count starts. Missing or moved items
  require an explanatory note; every item must be counted before submission.
- Consumable issues atomically decrement available quantity and create a ledger
  entry. Insufficient stock leaves the request and quantity unchanged.
- Training records document human assessment; they do not constitute real
  certification or enforce equipment access.

## Insights

The report library has 74 reports using authorized database queries. Reports
include asset availability, lending demand, faults, inspections, procurement,
findings, reservations, preventive maintenance, relocations, stocktakes,
consumables, supply requests, training and supply movements.

Filters include date range (where the source stores a relevant date), reference
date, status and aggregate group. Sorting, charts and CSV exports respect the
chosen report. No raw member identity, passwords, notes or session secrets are
exported. A member sees aggregates of that member's records only. Technician
issue analysis is limited to assigned or unclaimed open issues. Cross-role
operational aggregates follow each report's explicit role policy.

Report status is the current status, not a reconstructed historical snapshot.
Current room joins should not be interpreted as historical asset locations.
Inspection reports compare the recorded expected and observed rooms. The
unit-based supply reports do not add quantities from unlike physical units.

## Verification

```sh
python -m unittest discover -s tests -v
node --test tests/test_copy_tag.js
python -m flask --app app check-db
```

The expanded test suite includes per-report group and filtering contracts,
shared catalog invariants, domain workflow tests on SQLite, and Flask route,
role and CSRF integration tests. A test data fixture uses synthetic records.
