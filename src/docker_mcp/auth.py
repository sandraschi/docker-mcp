import os
import secrets

from fastapi import HTTPException, Security, status
from fastapi.security import HTTPBasic, HTTPBasicCredentials

security = HTTPBasic(auto_error=False)


def authenticate(credentials: HTTPBasicCredentials | None = Security(security)) -> str:
    """Require a login for the chat if MCP_USER and MCP_PASS are set. There is no default password."""
    username, password = os.getenv("MCP_USER", ""), os.getenv("MCP_PASS", "")
    if not username and not password:
        return ""
    correct = (
        bool(username and password)
        and credentials is not None
        and secrets.compare_digest(credentials.username.encode(), username.encode())
        and secrets.compare_digest(credentials.password.encode(), password.encode())
    )
    if not correct:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Incorrect credentials",
            headers={"WWW-Authenticate": "Basic"},
        )
    return credentials.username
