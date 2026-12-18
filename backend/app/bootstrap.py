"""python -m app.bootstrap USERNAME: creación inicial interactiva, sin contraseña en argv/env."""
import argparse
import getpass
import re

from sqlalchemy import select, text
from sqlalchemy.orm import Session

from app.infrastructure.database import get_engine
from app.infrastructure.models import UserRecord
from app.infrastructure.security import create_user, audit


def main():
    parser = argparse.ArgumentParser(description="Crear el primer ADMIN de ProcureAI")
    parser.add_argument("username")
    args = parser.parse_args()
    if not re.fullmatch(r"[a-zA-Z0-9_.@-]{1,80}", args.username):
        parser.error("Nombre de usuario inválido")
    password = getpass.getpass("Contraseña (12–256 caracteres): ")
    if password != getpass.getpass("Repetir contraseña: "):
        parser.error("Las contraseñas no coinciden")
    with Session(get_engine()) as session:
        session.execute(text("SELECT pg_advisory_xact_lock(5485001)"))
        if session.scalar(select(UserRecord.id).where(UserRecord.active.is_(True)).limit(1)):
            parser.error("Ya existen usuarios activos; utilice un ADMIN autenticado")
        if session.scalar(select(UserRecord.id).where(UserRecord.username == args.username.lower())):
            parser.error("El nombre pertenece a una identidad histórica; elija otro nombre")
        user = create_user(session, args.username, password, "ADMIN")
        audit(session, "bootstrap", str(user.id), user_id=user.id)
        session.commit()
    print("ADMIN inicial creado. Inicie sesión para gestionar usuarios.")


if __name__ == "__main__":
    main()
