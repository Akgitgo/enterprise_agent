"""Atlassian Jira tools — issues, sprints, projects"""

import os
import httpx
import base64
from tools.registry import BaseTool

JIRA_URL   = os.getenv("JIRA_URL", "")          # e.g. https://yourcompany.atlassian.net
JIRA_EMAIL = os.getenv("JIRA_EMAIL", "")
JIRA_TOKEN = os.getenv("JIRA_TOKEN", "")

def _headers():
    creds = base64.b64encode(f"{JIRA_EMAIL}:{JIRA_TOKEN}".encode()).decode()
    return {"Authorization": f"Basic {creds}", "Content-Type": "application/json"}


class SearchIssuesTool(BaseTool):
    name = "jira_search_issues"
    description = "Search Jira issues using JQL (Jira Query Language)"
    software = "jira"
    parameters = {
        "jql": {"type": "string", "description": "JQL query e.g. 'assignee = currentUser() AND status != Done'", "required": True},
        "limit": {"type": "integer", "description": "Number of results (default 10)", "required": False},
    }

    async def execute(self, jql: str, limit: int = 10):
        async with httpx.AsyncClient() as client:
            r = await client.get(
                f"{JIRA_URL}/rest/api/3/search",
                headers=_headers(),
                params={"jql": jql, "maxResults": limit, "fields": "summary,status,priority,assignee,issuetype,created,updated"}
            )
            r.raise_for_status()
            data = r.json()
            issues = data.get("issues", [])
            if not issues:
                return f"No issues found for JQL: {jql}"
            lines = [f"Found {data.get('total', len(issues))} issue(s):\n"]
            for issue in issues:
                f = issue["fields"]
                assignee = f.get("assignee", {}) or {}
                lines.append(
                    f"• [{issue['key']}] {f.get('summary','?')} | "
                    f"Status: {f['status']['name']} | "
                    f"Priority: {f.get('priority',{}).get('name','?')} | "
                    f"Assignee: {assignee.get('displayName','Unassigned')}"
                )
            return "\n".join(lines)


class CreateIssueTool(BaseTool):
    name = "jira_create_issue"
    description = "Create a new Jira issue (bug, task, story, epic)"
    software = "jira"
    parameters = {
        "project_key": {"type": "string", "description": "Project key e.g. 'ENG', 'SALES'", "required": True},
        "summary": {"type": "string", "description": "Issue title/summary", "required": True},
        "issue_type": {"type": "string", "description": "Bug | Task | Story | Epic", "required": False},
        "description": {"type": "string", "description": "Detailed description", "required": False},
        "priority": {"type": "string", "description": "Highest | High | Medium | Low | Lowest", "required": False},
        "assignee_email": {"type": "string", "description": "Assignee email address", "required": False},
    }

    async def execute(self, project_key: str, summary: str, issue_type: str = "Task",
                      description: str = "", priority: str = "Medium", assignee_email: str = ""):
        payload = {
            "fields": {
                "project": {"key": project_key},
                "summary": summary,
                "issuetype": {"name": issue_type},
                "priority": {"name": priority},
            }
        }
        if description:
            payload["fields"]["description"] = {
                "type": "doc", "version": 1,
                "content": [{"type": "paragraph", "content": [{"type": "text", "text": description}]}]
            }
        if assignee_email:
            # Look up account ID
            async with httpx.AsyncClient() as client:
                ur = await client.get(f"{JIRA_URL}/rest/api/3/user/search", headers=_headers(), params={"query": assignee_email})
                users = ur.json()
                if users:
                    payload["fields"]["assignee"] = {"accountId": users[0]["accountId"]}

        async with httpx.AsyncClient() as client:
            r = await client.post(f"{JIRA_URL}/rest/api/3/issue", headers=_headers(), json=payload)
            r.raise_for_status()
            data = r.json()
            return f"Issue created: {data['key']} — {JIRA_URL}/browse/{data['key']}"


class TransitionIssueTool(BaseTool):
    name = "jira_transition_issue"
    description = "Move a Jira issue to a different status (To Do, In Progress, Done, etc.)"
    software = "jira"
    parameters = {
        "issue_key": {"type": "string", "description": "Issue key e.g. 'ENG-123'", "required": True},
        "status": {"type": "string", "description": "Target status name e.g. 'In Progress', 'Done'", "required": True},
    }

    async def execute(self, issue_key: str, status: str):
        async with httpx.AsyncClient() as client:
            # Get available transitions
            r = await client.get(f"{JIRA_URL}/rest/api/3/issue/{issue_key}/transitions", headers=_headers())
            r.raise_for_status()
            transitions = r.json().get("transitions", [])

            # Find matching transition
            target = next((t for t in transitions if status.lower() in t["name"].lower()), None)
            if not target:
                avail = [t["name"] for t in transitions]
                return f"No transition named '{status}' found. Available: {avail}"

            r2 = await client.post(
                f"{JIRA_URL}/rest/api/3/issue/{issue_key}/transitions",
                headers=_headers(),
                json={"transition": {"id": target["id"]}}
            )
            r2.raise_for_status()
            return f"{issue_key} moved to '{target['name']}' successfully."


class SprintSummaryTool(BaseTool):
    name = "jira_sprint_summary"
    description = "Get a summary of the current active sprint for a project board"
    software = "jira"
    parameters = {
        "board_id": {"type": "string", "description": "Jira board ID (numeric)", "required": True},
    }

    async def execute(self, board_id: str):
        async with httpx.AsyncClient() as client:
            # Get active sprint
            r = await client.get(
                f"{JIRA_URL}/rest/agile/1.0/board/{board_id}/sprint",
                headers=_headers(),
                params={"state": "active"}
            )
            r.raise_for_status()
            sprints = r.json().get("values", [])
            if not sprints:
                return f"No active sprint on board {board_id}."
            sprint = sprints[0]

            # Get issues
            r2 = await client.get(
                f"{JIRA_URL}/rest/agile/1.0/sprint/{sprint['id']}/issue",
                headers=_headers(),
                params={"maxResults": 100, "fields": "status,issuetype,assignee"}
            )
            r2.raise_for_status()
            issues = r2.json().get("issues", [])

        status_counts: dict[str, int] = {}
        for issue in issues:
            st = issue["fields"]["status"]["name"]
            status_counts[st] = status_counts.get(st, 0) + 1

        lines = [
            f"Sprint: {sprint.get('name')}",
            f"Goal: {sprint.get('goal', 'No goal set')}",
            f"Dates: {sprint.get('startDate','?')[:10]} → {sprint.get('endDate','?')[:10]}",
            f"\nIssue breakdown ({len(issues)} total):"
        ]
        for st, count in sorted(status_counts.items()):
            bar = "█" * min(count, 20)
            lines.append(f"  {st:20s} {bar} {count}")
        return "\n".join(lines)


TOOLS = [SearchIssuesTool, CreateIssueTool, TransitionIssueTool, SprintSummaryTool]
