"""Interactive, local setup for the Windows launcher."""

from pathlib import Path
import subprocess
import sys
from getpass import getpass
from app import app, create_user


def flask(*args):
    command = [sys.executable, "-m", "flask", "--app", "app", *args]
    return subprocess.run(command).returncode == 0


def main():
    marker = Path("instance/.configured")
    if marker.exists():
        return
    if input("Load example equipment? [y/N] ").strip().lower() in ("y", "yes"):
        if not flask("sample-inventory"):
            raise SystemExit(1)
    while True:
        account = input(
            "Choose an administrator username or press Enter to skip: "
        ).strip()
        if not account:
            break
        print("Choose a password of 10-128 characters. Input will be hidden.")
        password = getpass("Password: ")
        if password != getpass("Confirm password: "):
            print("Passwords do not match. Try again.")
            continue
        try:
            with app.app_context():
                create_user(account, password, role="admin")
        except ValueError as error:
            print(error)
            continue
        print("Administrator created.")
        break
    if input(
        "Generate six local demo logins with unique passwords? [y/N] "
    ).strip().lower() in ("y", "yes"):
        print("Save the passwords below now. They will only be shown once.")
        if not flask("demo-accounts"):
            raise SystemExit(1)
    marker.parent.mkdir(exist_ok=True)
    marker.touch()


if __name__ == "__main__":
    main()
