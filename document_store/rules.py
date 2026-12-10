"""Which documents a claim is expected to have. Plain code, no model.

These rules are an assumption for the capstone; confirm them with the client.
"""
from .schemas import DocumentKind as K

BY_LOSS_TYPE = {
    "collision": (K.POLICE_REPORT, K.PHOTO, K.REPAIR_ESTIMATE),
    "theft": (K.POLICE_REPORT,),
    "glass": (K.PHOTO, K.REPAIR_ESTIMATE),
    "weather": (K.PHOTO, K.REPAIR_ESTIMATE),
    "comprehensive": (K.PHOTO, K.REPAIR_ESTIMATE),
    "other": (K.PHOTO, K.REPAIR_ESTIMATE),
}


def missing_kinds(loss_type: str, injury_reported: bool, present: set[str]) -> list[K]:
    expected = list(BY_LOSS_TYPE.get(loss_type, BY_LOSS_TYPE["other"]))
    if injury_reported:
        expected.append(K.MEDICAL_NOTE)
    return [kind for kind in expected if kind.value not in present]
