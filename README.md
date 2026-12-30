# BenchDesk • six roles

Extract the entire folder. Use Python 3.11 or 3.12 and run Start-BenchDesk.cmd on Windows. Keep the terminal open. Open http://127.0.0.1:5000/#roles to select a login. Stop the server with Ctrl+C.

## First run

1. Enter Y for the eight optional sample assets.
2. Choose an administrator username and password, or press Enter to skip if you are using the demo administrator below.
3. Enter Y for six local demo accounts. Save their unique, randomly generated passwords from the terminal. Passwords are shown once. Existing credentials are never replaced.
4. Click the corresponding role on the landing page. Use the username and password printed in the terminal.

| Login | Demo username | Work |
|---|---|---|
| Member | demo_member | Borrow items and kits, renew, watch availability and report faults |
| Lending staff | demo_staff | Check returns, handle kits and review lending history |
| Inventory manager | demo_stock | Register assets, move stock, inspect shelves and request purchases |
| Technician | demo_tech | Claim and resolve reports, place and clear repair holds |
| Auditor | demo_audit | Filter inspection evidence, export CSV and report discrepancies |
| Administrator | demo_admin | Provision accounts, suspend or reactivate non-admins, approve orders and resolve findings |

The administrator manages access and approvals. Operational actions belong to their specific roles. Public registration creates members only. The general sign-in accepts any account and uses its stored role. The six dedicated sign-ins also check that the role matches.

## Existing projects and manual installation

Stop the old server and back up the instance folder before upgrading. Extract to a new folder. Copy only the old instance directory into the new BenchDesk folder if you need existing data. Existing staff and members keep their roles. The .configured marker skips first-run prompts. Run the following from the new project folder in PowerShell, skipping creation commands for accounts you already have.

```powershell
py -3 -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
.\.venv\Scripts\python.exe -m flask --app app check-db
.\.venv\Scripts\python.exe -m flask --app app create-admin labadmin
.\.venv\Scripts\python.exe -m flask --app app demo-accounts
.\.venv\Scripts\python.exe -m flask --app app sample-inventory
.\.venv\Scripts\python.exe -m flask --app app run
```

Use demo accounts only on a local demonstration database. Keep instance/ private and outside Git. The development server is for local use.

## Walkthrough

- Sign in as inventory manager and request a new microphone. Sign out, approve it as an administrator, then return to inventory and enter a unique asset tag to receive the item.
- As a member, report a broken switch. As technician, claim the case, place a repair hold, clear the hold after testing and enter the resolution. Review it as the original member.
- Assign Lab A in inventory and record an inspection in Lab B. The auditor can flag this mismatch. The administrator can record a corrective action and the auditor can review it.

## Verification

With the virtual environment active run python -m unittest discover -s tests and node --test tests/test_copy_tag.js (Node 22+).


## Operations and insights

The Operations hub adds reservations, maintenance, equipment transfers, room stocktake, consumable requests, and safety induction records. The Insights report center offers 74 role-scoped aggregate reports. See [Operations update](docs/OPERATIONS_UPDATE.md) for migration and workflow details.
