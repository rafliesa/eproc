"""Set the internal user's password from a prompt or standard input."""

import sys
from getpass import getpass

from sqlalchemy.orm import Session

from app.db import get_engine
from app.modules.auth import set_password


def main() -> None:
    if sys.stdin.isatty():
        password = getpass("Kata sandi baru: ")
        if password != getpass("Ulangi kata sandi: "):
            sys.exit("Kata sandi tidak sama.")
    else:
        password = sys.stdin.readline().rstrip("\r\n")
    try:
        with Session(get_engine()) as session, session.begin():
            set_password(session, password)
    except ValueError as error:
        sys.exit(str(error))
    print("Kata sandi tersimpan. Semua sesi masuk sebelumnya dihentikan.")


if __name__ == "__main__":
    main()
