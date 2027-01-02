"""Workspace & email invitation feature package."""

from app.features.workspace.router import get_workspace_repo, router

__all__ = ["get_workspace_repo", "router"]
