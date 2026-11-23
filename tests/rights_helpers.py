from apps.rights.terms import POLICY_VERSION


def declaration():
    return {
        "policy_version": POLICY_VERSION,
        "accepted": True,
        "answers": {
            "composition_basis": "original_work",
            "master_basis": "original_recording",
            "artwork_basis": "none",
            "performer_clearance_acknowledged": True,
            "producer_clearance_acknowledged": True,
            "third_party_material_acknowledged": True,
        },
    }


def attest_current(api, track_url):
    current = api.get(track_url + "rights/").data["record"]
    result = api.post(
        track_url + "rights/",
        {**declaration(), "expected_record": current["id"] if current else None},
        format="json",
    )
    assert result.status_code == 200, result.data
