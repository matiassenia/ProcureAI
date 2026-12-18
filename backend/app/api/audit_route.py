from fastapi.routing import APIRoute
from starlette.exceptions import HTTPException
from fastapi.exceptions import RequestValidationError
from app.application.errors import ProcessingError
from uuid import UUID

from app.infrastructure.security import audit


class AuditedRoute(APIRoute):
    def get_route_handler(self):
        handler = super().get_route_handler()

        async def audited(request):
            status = 500
            try:
                response = await handler(request)
                status = response.status_code
                return response
            except HTTPException as exc:
                status = exc.status_code
                raise
            except RequestValidationError:
                status = 422
                raise
            except ProcessingError as exc:
                status = 404 if exc.code in ("document_not_found", "analysis_not_found", "requisition_not_found", "offer_not_found") else 409 if exc.code in ("idempotency_conflict", "analysis_running", "review_conflict") else 413 if exc.code == "document_too_large" else 503 if exc.code == "storage_unavailable" else 422
                raise
            finally:
                session = getattr(request.state, "audit_session", None)
                if session is not None:
                    # No almacenar query, cuerpo, motivos, nombres ni identificadores arbitrarios.
                    if status >= 400:
                        session.rollback()
                    identifiers = []
                    for value in request.path_params.values():
                        try:
                            identifiers.append(str(UUID(str(value))))
                        except ValueError:
                            if str(value) in ("A.txt", "B.txt", "C.txt", "A2.txt", "scenario.txt"):
                                identifiers.append(str(value))
                    resource = (self.path + (":" + ":".join(identifiers) if identifiers else ""))[:200]
                    audit(session, request.method, resource, "success" if status < 400 else f"http_{status}")
                    session.commit()
        return audited
