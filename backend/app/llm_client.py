import json
from typing import List, Dict, Any, Type, TypeVar, Optional
import httpx
from pydantic import BaseModel, ValidationError

from .config import settings

T = TypeVar("T", bound=BaseModel)

class OllamaClient:
    """
    Thin async wrapper around Ollama's /api/chat.
    Provides a helper to enforce JSON output and validate via Pydantic.
    """
    def __init__(self, base_url: Optional[str] = None):
        self.base_url = base_url or settings.OLLAMA_BASE_URL
        self._client: Optional[httpx.AsyncClient] = None  # LAZY

    def _ensure_client(self) -> httpx.AsyncClient:
        if self._client is None:
            # keep a modest timeout so tests can fail quickly if unmocked
            self._client = httpx.AsyncClient(
                base_url=self.base_url,
                timeout=60,
                trust_env=False,     # <-- ignore HTTP(S)_PROXY, etc.
            )

        return self._client

    async def aclose(self):
        if self._client is not None:
            await self._client.aclose()
            self._client = None

    async def chat_raw(self, *, model: str, messages: List[Dict[str, str]], format: Optional[str] = None) -> Dict[str, Any]:
        payload: Dict[str, Any] = {"model": model, "messages": messages}
        if format:
            payload["format"] = format
        payload["stream"] = False
        client = self._ensure_client()
        resp = await client.post("/api/chat", json=payload)
        resp.raise_for_status()
        return resp.json()
    
    def _coerce_taskplan_shape(self, data: Dict[str, Any]) -> Dict[str, Any]:
        """
        Best-effort normalization for common LLM shapes into our TaskPlan schema.
        - projectName -> ignored
        - tasks[*].task -> title
        - tasks[*].name -> title (fallback)
        - tasks[*].estimatedHours -> estimates.hours
        - tasks[*].hours -> estimates.hours
        - tasks[*].priority (any case) -> lower()
        - tasks[*].owner: default 'PM' if missing
        - add empty description/deps if missing
        """
        out = dict(data)
        if "summary" not in out:
            # try a few common fields
            for k in ("overview", "plan", "summaryText", "description"):
                if k in out and isinstance(out[k], str):
                    out["summary"] = out[k]
                    break
            if "summary" not in out:
                out["summary"] = "Initial plan"

        tasks = out.get("tasks") or out.get("items") or []
        norm_tasks = []
        for t in tasks:
            if not isinstance(t, dict):
                continue
            title = t.get("title") or t.get("task") or t.get("name") or "Untitled task"
            desc = t.get("description") or t.get("details") or ""
            # priority normalize
            pr = t.get("priority") or "medium"
            if isinstance(pr, str):
                pr = pr.lower()
            if pr not in ("low", "medium", "high"):
                pr = "medium"
            # owner
            owner = t.get("owner") or "PM"
            # estimates
            est = t.get("estimates") or {}
            if "hours" not in est:
                hours = (
                    t.get("estimatedHours")
                    or t.get("hours")
                    or (t.get("estimate") if isinstance(t.get("estimate"), (int, float)) else None)
                )
                if isinstance(hours, (int, float)):
                    est["hours"] = float(hours)
            if "hours" not in est:
                est["hours"] = 1.0
            deps = t.get("dependencies") or t.get("dependsOn") or []
            # coerce deps to list[str]
            if isinstance(deps, str):
                deps = [deps]
            norm_tasks.append({
                "title": title,
                "description": desc,
                "priority": pr,
                "owner": owner,
                "estimates": est,
                "dependencies": deps,
            })
        out["tasks"] = norm_tasks
        return out


    async def chat_json(
        self, *, model: str, system: str, user: str, schema: Type[T], options: Optional[Dict[str, Any]] = None
    ) -> T:
        messages = [
            {"role": "system", "content": system.strip()},
            {"role": "user", "content": (
                "Return ONLY valid JSON that matches the schema. No markdown fences.\n\n"
                f"User request:\n{user}\n"
            )},
        ]
        data = await self.chat_raw(model=model, messages=messages, format="json")
        content = data.get("message", {}).get("content", "")
        if not content:
            raise ValueError("Empty response from model")
        import json as _json
        try:
            parsed = _json.loads(content)
        except _json.JSONDecodeError as e:
            raise ValueError(f"Model did not return parseable JSON: {e}") from e
        # 1st attempt
        try:
            return schema.model_validate(parsed)
        except ValidationError:
            # Only attempt TaskPlan-specific repair; keep other schemas strict
            if getattr(schema, "__name__", "") == "TaskPlan":
                repaired = self._coerce_taskplan_shape(parsed)
                return schema.model_validate(repaired)
            raise


# Helper factory (one-per-request lifecycle would be ideal for prod)
ollama = OllamaClient()
