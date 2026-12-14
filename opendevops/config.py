import json
import os
import re
from dataclasses import dataclass, field
from pathlib import Path
from .projects import validate_projects

UNIT = re.compile(r"[A-Za-z0-9][A-Za-z0-9_.@:\\-]{0,127}\.service\Z")

def units(values):
    if not isinstance(values, list) or len(values) > 30 or any(not isinstance(x, str) or not UNIT.fullmatch(x) for x in values):
        raise ValueError("Expected up to 30 explicit systemd .service names")
    return tuple(dict.fromkeys(values))

@dataclass(frozen=True)
class Config:
    services: tuple = ()
    projects: tuple = ()
    user_services: tuple = ()
    action_services: tuple = ()
    docker: bool = False
    pm2: bool = False
    token: str = field(default="", repr=False)
    github_enabled: bool = False
    github_token: str = field(default="", repr=False)
    ai_model: str = ""
    ai_key: str = field(default="", repr=False)
    audit_path: Path = Path.home() / ".local/state/opendevops/audit.jsonl"

    @classmethod
    def load(cls, path=None):
        data = json.loads(Path(path).read_text(encoding="utf-8")) if path else {}
        if not isinstance(data, dict):
            raise ValueError("Configuration must be an object")
        unknown = set(data) - {"services", "user_services", "action_services", "docker", "pm2", "ai_model", "projects", "github_enabled"}
        if unknown:
            raise ValueError("Unknown configuration keys: " + ", ".join(sorted(unknown)))
        for flag in ("docker", "pm2", "github_enabled"):
            if flag in data and type(data[flag]) is not bool:
                raise ValueError(f"{flag} must be a boolean")
        user = units(data.get("user_services", []))
        actions = units(data.get("action_services", []))
        if not set(actions) <= set(user):
            raise ValueError("action_services must be a subset of user_services")
        token = os.environ.get("OPENDEVOPS_TOKEN", "")
        if token and (len(token) < 24 or not re.fullmatch(r"[A-Za-z0-9._~-]+", token)):
            raise ValueError("OPENDEVOPS_TOKEN must be at least 24 URL-safe ASCII characters")
        if actions and not token:
            raise ValueError("Actions require OPENDEVOPS_TOKEN")
        model = data.get("ai_model", "")
        if not isinstance(model, str) or len(model) > 100 or (model and not re.fullmatch(r"[\w.:-]+", model, re.ASCII)):
            raise ValueError("Invalid ai_model")
        system = units(data.get("services", []))
        projects = validate_projects(data.get("projects", []), system)
        if (projects or data.get("github_enabled")) and not token:
            raise ValueError("Project catalog requires OPENDEVOPS_TOKEN")
        return cls(services=system, projects=projects, user_services=user,
                   action_services=actions, docker=data.get("docker", False), pm2=data.get("pm2", False),
                   token=token, github_enabled=data.get("github_enabled", False), github_token=os.environ.get("OPENDEVOPS_GITHUB_TOKEN", ""), ai_model=model, ai_key=os.environ.get("OPENAI_API_KEY", ""),
                   audit_path=Path(os.environ.get("OPENDEVOPS_AUDIT_PATH", str(cls.audit_path))))
