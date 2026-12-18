"""Worker PostgreSQL independiente. SIGKILL se recupera al vencer el lease."""
import logging
from threading import Event, Thread
from time import sleep
from sqlalchemy.orm import Session

from app.application.analyses import run_analysis
from app.application.jobs import LeaseLost, claim, renew_lease
from app.infrastructure.config import get_settings
from app.infrastructure.database import get_engine


def process_one(engine, settings, *, runner=run_analysis):
    with Session(engine) as session:
        claimed = claim(session, settings)
    if not claimed:
        return False
    run_id, token = claimed
    stopped = Event()

    def heartbeat():
        while not stopped.wait(settings.worker_lease_seconds / 3):
            try:
                with Session(engine) as heartbeat_session:
                    if not renew_lease(heartbeat_session, run_id, token, settings.worker_lease_seconds):
                        return
            except Exception:
                logging.getLogger(__name__).error("worker_heartbeat_failed")

    thread = Thread(target=heartbeat, daemon=True)
    thread.start()
    try:
        with Session(engine) as session:
            runner(session, run_id, settings, job_token=token)
    except LeaseLost:
        pass
    finally:
        stopped.set()
        thread.join(timeout=5)
    return True


def main():
    settings = get_settings()
    while True:
        try:
            if not process_one(get_engine(), settings):
                sleep(1)
        except Exception:
            logging.getLogger(__name__).error("worker_iteration_failed")
            sleep(2)


if __name__ == "__main__":
    main()
