from langchain_core.tools import tool

@tool
def get_shipment_status(tracking_id: str) -> str:
    """Looks up shipment status using a tracking ID."""
    fake_db = {
        "MSK1234": "In Transit - Port of Singapore, ETA 3 days",
        "MSK5678": "Delivered on 2026-06-15",
    }
    return fake_db.get(tracking_id, "Tracking ID not found.")