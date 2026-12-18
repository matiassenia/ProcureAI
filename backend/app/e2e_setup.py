"""Provisionamiento explícito de cuenta efímera para E2E local. JSON por stdin, sin secretos en argv."""
import json
import re
import sys
from sqlalchemy.orm import Session
from sqlalchemy import select
from app.infrastructure.config import get_settings
from app.infrastructure.database import get_engine
from app.infrastructure.security import create_user, audit, revoke_sessions
from app.infrastructure.models import UserRecord


def main():
    if get_settings().environment != "development":
        raise RuntimeError("E2E solo se provisiona en desarrollo local")
    data = json.load(sys.stdin)
    if not re.fullmatch(r"e2e-[a-f0-9-]{36}", data["username"]):
        raise ValueError("Identidad E2E inválida")
    with Session(get_engine()) as session:
        if data.get("cleanup"):
            user = session.scalar(select(UserRecord).where(UserRecord.username == data["username"]))
            if user:
                user.active = False
                revoke_sessions(session, user.id)
                audit(session, "e2e.deactivate", str(user.id), user_id=user.id)
        else:
            user = create_user(session, data["username"], data["password"], "ADMIN")
            audit(session, "e2e.provision", str(user.id), user_id=user.id)
        session.commit()


if __name__ == "__main__":
    main()
