"""
SAP tools — connects via SAP OData REST API (works with S/4HANA Cloud, SAP ECC with Gateway)
Also supports SAP Business One Service Layer.

Setup:
  SAP_URL=https://yourcompany.s4hana.ondemand.com
  SAP_USER=your_sap_user
  SAP_PASS=your_sap_password
"""

import os
import httpx
import base64
from tools.registry import BaseTool

SAP_URL  = os.getenv("SAP_URL", "")
SAP_USER = os.getenv("SAP_USER", "")
SAP_PASS = os.getenv("SAP_PASS", "")

def _headers():
    creds = base64.b64encode(f"{SAP_USER}:{SAP_PASS}".encode()).decode()
    return {
        "Authorization": f"Basic {creds}",
        "Accept": "application/json",
        "Content-Type": "application/json",
    }

async def _get_csrf_token() -> str:
    """SAP OData requires a CSRF token for write operations."""
    async with httpx.AsyncClient(verify=False) as client:
        r = await client.get(f"{SAP_URL}/sap/opu/odata/sap/API_SALESORDER_SRV", 
                             headers={**_headers(), "x-csrf-token": "Fetch"})
        return r.headers.get("x-csrf-token", "")


class GetSalesOrdersTool(BaseTool):
    name = "sap_get_sales_orders"
    description = "Fetch sales orders from SAP S/4HANA with optional filters"
    software = "sap"
    parameters = {
        "customer_id": {"type": "string", "description": "SAP customer number to filter by", "required": False},
        "status": {"type": "string", "description": "Order status: A (open), B (in processing), C (delivered)", "required": False},
        "top": {"type": "integer", "description": "Number of orders to return (default 10)", "required": False},
    }

    async def execute(self, customer_id: str = None, status: str = None, top: int = 10):
        params = {
            "$top": top,
            "$select": "SalesOrder,SoldToParty,SalesOrderDate,TotalNetAmount,TransactionCurrency,OverallDeliveryStatus",
            "$format": "json",
        }
        filters = []
        if customer_id:
            filters.append(f"SoldToParty eq '{customer_id}'")
        if status:
            filters.append(f"OverallDeliveryStatus eq '{status}'")
        if filters:
            params["$filter"] = " and ".join(filters)

        async with httpx.AsyncClient(verify=False) as client:
            r = await client.get(
                f"{SAP_URL}/sap/opu/odata/sap/API_SALESORDER_SRV/A_SalesOrder",
                headers=_headers(), params=params
            )
            r.raise_for_status()
            orders = r.json().get("d", {}).get("results", [])

        if not orders:
            return "No sales orders found matching the criteria."
        lines = [f"Found {len(orders)} sales order(s):\n"]
        for o in orders:
            lines.append(
                f"• Order {o.get('SalesOrder')} | Customer: {o.get('SoldToParty')} | "
                f"Amount: {o.get('TotalNetAmount')} {o.get('TransactionCurrency')} | "
                f"Date: {o.get('SalesOrderDate','?')} | Status: {o.get('OverallDeliveryStatus','?')}"
            )
        return "\n".join(lines)


class GetMaterialStockTool(BaseTool):
    name = "sap_get_material_stock"
    description = "Check material/inventory stock levels in SAP"
    software = "sap"
    parameters = {
        "material": {"type": "string", "description": "SAP material number", "required": True},
        "plant": {"type": "string", "description": "Plant code (optional)", "required": False},
    }

    async def execute(self, material: str, plant: str = None):
        params = {
            "$filter": f"Material eq '{material}'" + (f" and Plant eq '{plant}'" if plant else ""),
            "$select": "Material,Plant,StorageLocation,UnrestrictedQty,QualityInspectionQty,BlockedQty,Unit",
            "$format": "json",
        }
        async with httpx.AsyncClient(verify=False) as client:
            r = await client.get(
                f"{SAP_URL}/sap/opu/odata/sap/API_MATERIAL_STOCK_SRV/A_MaterialStockView",
                headers=_headers(), params=params
            )
            r.raise_for_status()
            stocks = r.json().get("d", {}).get("results", [])

        if not stocks:
            return f"No stock data found for material {material}."
        lines = [f"Stock levels for material {material}:\n"]
        for s in stocks:
            lines.append(
                f"• Plant: {s.get('Plant')} | Location: {s.get('StorageLocation')} | "
                f"Unrestricted: {s.get('UnrestrictedQty')} {s.get('Unit')} | "
                f"In QI: {s.get('QualityInspectionQty')} | Blocked: {s.get('BlockedQty')}"
            )
        return "\n".join(lines)


class GetPurchaseOrdersTool(BaseTool):
    name = "sap_get_purchase_orders"
    description = "Fetch purchase orders from SAP procurement module"
    software = "sap"
    parameters = {
        "vendor": {"type": "string", "description": "Vendor number to filter by", "required": False},
        "top": {"type": "integer", "description": "Number of POs to return", "required": False},
    }

    async def execute(self, vendor: str = None, top: int = 10):
        params = {
            "$top": top,
            "$select": "PurchaseOrder,Supplier,PurchaseOrderDate,DocumentCurrency,PurchaseOrderNetAmount",
            "$format": "json",
        }
        if vendor:
            params["$filter"] = f"Supplier eq '{vendor}'"

        async with httpx.AsyncClient(verify=False) as client:
            r = await client.get(
                f"{SAP_URL}/sap/opu/odata/sap/API_PURCHASEORDER_PROCESS_SRV/A_PurchaseOrder",
                headers=_headers(), params=params
            )
            r.raise_for_status()
            pos = r.json().get("d", {}).get("results", [])

        if not pos:
            return "No purchase orders found."
        lines = [f"Found {len(pos)} PO(s):\n"]
        for p in pos:
            lines.append(
                f"• PO {p.get('PurchaseOrder')} | Vendor: {p.get('Supplier')} | "
                f"Amount: {p.get('PurchaseOrderNetAmount')} {p.get('DocumentCurrency')} | "
                f"Date: {p.get('PurchaseOrderDate','?')}"
            )
        return "\n".join(lines)


TOOLS = [GetSalesOrdersTool, GetMaterialStockTool, GetPurchaseOrdersTool]
