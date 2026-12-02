# Real Estate API
# real_estate/api is a package, so a sibling api.py module can never be imported:
# the portal endpoint lives in api/portal.py and is re-exported here.
from real_estate.api.notifications import get_upcoming_installments_for_popup
from real_estate.api.portal import create_lead_from_portal
