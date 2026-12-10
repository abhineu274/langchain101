from fastapi import Depends, HTTPException, status

from app.security.authentication import get_current_user


def require_role(required_role: str):

    def role_checker(
        current_user: dict = Depends(get_current_user),
    ) -> dict:

        if required_role not in current_user["roles"]:
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail="Insufficient permissions.",
            )

        return current_user

    return role_checker


def require_scope(required_scope: str):

    def scope_checker(
        current_user: dict = Depends(get_current_user),
    ) -> dict:

        if required_scope not in current_user["scopes"]:
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail="Required API scope is missing.",
            )

        return current_user

    return scope_checker