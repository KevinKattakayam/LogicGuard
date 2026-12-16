"""Adapter for separately versioned refund property set; no release-gate connection."""
from backend.app.experimental.cross_domain.refund_terminal import check_refund_v2

def check_refund_delta_properties(contract,operations,observations):
    return check_refund_v2(contract,operations,observations)
