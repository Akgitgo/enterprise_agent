"""HubSpot CRM tools — contacts, deals, companies, pipeline"""

import os
import httpx
from tools.registry import BaseTool

HUBSPOT_TOKEN = os.getenv("HUBSPOT_API_TOKEN", "")
BASE = "https://api.hubapi.com"
HEADERS = lambda: {"Authorization": f"Bearer {HUBSPOT_TOKEN}", "Content-Type": "application/json"}


class SearchContactsTool(BaseTool):
    name = "hubspot_search_contacts"
    description = "Search HubSpot contacts by name, email, or company"
    software = "hubspot"
    parameters = {
        "query": {"type": "string", "description": "Name, email, or company name to search", "required": True},
        "limit": {"type": "integer", "description": "Number of results (default 10)", "required": False},
    }

    async def execute(self, query: str, limit: int = 10):
        async with httpx.AsyncClient() as client:
            r = await client.post(f"{BASE}/crm/v3/objects/contacts/search", headers=HEADERS(), json={
                "filterGroups": [{
                    "filters": [{"propertyName": "email", "operator": "CONTAINS_TOKEN", "value": query}]
                }],
                "properties": ["firstname", "lastname", "email", "company", "phone", "lifecyclestage"],
                "limit": limit
            })
            r.raise_for_status()
            results = r.json().get("results", [])
            if not results:
                return f"No contacts found matching '{query}'."
            lines = [f"Found {len(results)} contact(s):\n"]
            for c in results:
                p = c.get("properties", {})
                lines.append(
                    f"• {p.get('firstname','')} {p.get('lastname','')} | "
                    f"{p.get('email','N/A')} | {p.get('company','N/A')} | "
                    f"Stage: {p.get('lifecyclestage','N/A')}"
                )
            return "\n".join(lines)


class GetDealsTool(BaseTool):
    name = "hubspot_get_deals"
    description = "List HubSpot deals with filters (stage, owner, closing date)"
    software = "hubspot"
    parameters = {
        "stage": {"type": "string", "description": "Pipeline stage filter e.g. 'closedwon', 'appointmentscheduled'", "required": False},
        "limit": {"type": "integer", "description": "Number of deals to return (default 10)", "required": False},
        "sort_by": {"type": "string", "description": "Sort field: 'amount' or 'closedate'", "required": False},
    }

    async def execute(self, stage: str = None, limit: int = 10, sort_by: str = "amount"):
        payload = {
            "properties": ["dealname", "amount", "dealstage", "closedate", "pipeline", "hubspot_owner_id"],
            "limit": limit,
            "sorts": [{"propertyName": sort_by, "direction": "DESCENDING"}]
        }
        if stage:
            payload["filterGroups"] = [{
                "filters": [{"propertyName": "dealstage", "operator": "EQ", "value": stage}]
            }]

        async with httpx.AsyncClient() as client:
            r = await client.post(f"{BASE}/crm/v3/objects/deals/search", headers=HEADERS(), json=payload)
            r.raise_for_status()
            results = r.json().get("results", [])
            if not results:
                return "No deals found matching criteria."
            total = sum(float(d["properties"].get("amount") or 0) for d in results)
            lines = [f"Found {len(results)} deal(s) | Total value: ${total:,.0f}\n"]
            for d in results:
                p = d["properties"]
                amt = f"${float(p.get('amount') or 0):,.0f}"
                lines.append(
                    f"• {p.get('dealname','Unnamed')} | {amt} | "
                    f"Stage: {p.get('dealstage','?')} | Close: {p.get('closedate','?')[:10] if p.get('closedate') else 'N/A'}"
                )
            return "\n".join(lines)


class CreateContactTool(BaseTool):
    name = "hubspot_create_contact"
    description = "Create a new contact in HubSpot CRM"
    software = "hubspot"
    parameters = {
        "email": {"type": "string", "description": "Contact email address", "required": True},
        "firstname": {"type": "string", "description": "First name", "required": False},
        "lastname": {"type": "string", "description": "Last name", "required": False},
        "company": {"type": "string", "description": "Company name", "required": False},
        "phone": {"type": "string", "description": "Phone number", "required": False},
    }

    async def execute(self, email: str, firstname: str = "", lastname: str = "", company: str = "", phone: str = ""):
        props = {"email": email}
        if firstname: props["firstname"] = firstname
        if lastname:  props["lastname"] = lastname
        if company:   props["company"] = company
        if phone:     props["phone"] = phone

        async with httpx.AsyncClient() as client:
            r = await client.post(f"{BASE}/crm/v3/objects/contacts", headers=HEADERS(), json={"properties": props})
            r.raise_for_status()
            data = r.json()
            return f"Contact created successfully. ID: {data['id']} | {firstname} {lastname} <{email}>"


class UpdateDealStageTool(BaseTool):
    name = "hubspot_update_deal_stage"
    description = "Move a HubSpot deal to a different pipeline stage"
    software = "hubspot"
    parameters = {
        "deal_id": {"type": "string", "description": "HubSpot deal ID", "required": True},
        "stage": {"type": "string", "description": "New stage: closedwon, closedlost, appointmentscheduled, etc.", "required": True},
    }

    async def execute(self, deal_id: str, stage: str):
        async with httpx.AsyncClient() as client:
            r = await client.patch(
                f"{BASE}/crm/v3/objects/deals/{deal_id}",
                headers=HEADERS(),
                json={"properties": {"dealstage": stage}}
            )
            r.raise_for_status()
            return f"Deal {deal_id} moved to stage '{stage}' successfully."


class PipelineSummaryTool(BaseTool):
    name = "hubspot_pipeline_summary"
    description = "Get CRM pipeline summary — deal counts and values by stage"
    software = "hubspot"
    parameters = {}

    async def execute(self):
        async with httpx.AsyncClient() as client:
            r = await client.post(f"{BASE}/crm/v3/objects/deals/search", headers=HEADERS(), json={
                "properties": ["dealstage", "amount"],
                "limit": 100
            })
            r.raise_for_status()
            results = r.json().get("results", [])

        stage_data: dict[str, dict] = {}
        for deal in results:
            p = deal["properties"]
            stage = p.get("dealstage", "unknown")
            amt = float(p.get("amount") or 0)
            if stage not in stage_data:
                stage_data[stage] = {"count": 0, "total": 0.0}
            stage_data[stage]["count"] += 1
            stage_data[stage]["total"] += amt

        lines = ["Pipeline Summary:\n"]
        grand_total = 0
        for stage, info in sorted(stage_data.items()):
            lines.append(f"  {stage:30s} | {info['count']:>3} deals | ${info['total']:>12,.0f}")
            grand_total += info["total"]
        lines.append(f"\n  {'TOTAL':30s} | {sum(v['count'] for v in stage_data.values()):>3} deals | ${grand_total:>12,.0f}")
        return "\n".join(lines)


TOOLS = [SearchContactsTool, GetDealsTool, CreateContactTool, UpdateDealStageTool, PipelineSummaryTool]
