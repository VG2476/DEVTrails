"""Prints docs/API.md from the running code, so the document can't drift from it."""
from fastapi.routing import APIRoute

from api import auth, chat, demo, insights, me, operations, system
from api.deps import admin, staff, who


def access(route) -> str:
    calls, stack = set(), [route.dependant]
    while stack:
        d = stack.pop()
        stack += d.dependencies
        calls.add(d.call)
    if admin in calls:
        return "Admin"
    if staff in calls:
        return "Admin, visitor"
    if any("own_page" in getattr(c, "__qualname__", "") for c in calls):
        return "Worker or private link"
    if who in calls:
        return "Anyone logged in"
    return {"/live": "One-time ticket", "/webhooks/payments": "Signed by the gateway"}.get(route.path, "Open")


print("# API reference\n\nMade from the code with `python -m tools.api_doc`. Every path starts with `/api/v1`. Try them at "
      "[localhost:8080/api/docs](http://localhost:8080/api/docs) while the project is running.\n\n"
      "Errors use the matching HTTP code and `{\"detail\": \"reason\"}`: 401 not logged in, 403 not allowed, 404 not found, "
      "409 not possible now, 422 bad input, 429 too many tries, 503 main database down.")
for title, module in (("Login", auth), ("Dashboard, map and analytics", insights), ("Workers, claims, payouts and settings", operations), ("Chat simulator", chat),
                      ("Demo", demo), ("Worker's own pages", me), ("System", system)):
    print(f"\n## {title}\n\n| Method | Path | Who | What it does |\n|---|---|---|---|")
    for r in module.router.routes:
        if isinstance(r, APIRoute):
            what = (r.endpoint.__doc__ or r.name.replace("_", " ").capitalize()).strip().split("\n")[0]
            print(f"| {'/'.join(r.methods)} | `{r.path}` | {access(r)} | {what} |")
