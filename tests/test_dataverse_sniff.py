"""Unit tests for Dataverse JSON auto-detection in dartfx.crosswalk.sniff."""

from __future__ import annotations

from dartfx.crosswalk.sniff import detect_spec

_DV_NATIVE_ENVELOPE = {
    "status": "OK",
    "data": {
        "protocol": "doi",
        "authority": "10.7910",
        "identifier": "DVN/ABC123",
        "latestVersion": {
            "metadataBlocks": {
                "citation": {
                    "fields": [{"typeName": "title", "value": "Example Dataverse Dataset"}],
                }
            }
        },
    },
}

_DV_EXPORT_JSON = {
    "datasetVersion": {
        "metadataBlocks": {
            "citation": {
                "fields": [{"typeName": "title", "value": "Exported Dataverse Dataset"}],
            }
        }
    }
}


def test_detect_dataverse_native_envelope() -> None:
    ref = detect_spec(_DV_NATIVE_ENVELOPE)
    assert ref.spec == "dataverse"
    assert ref.version == "6.0"


def test_detect_dataverse_export_json() -> None:
    ref = detect_spec(_DV_EXPORT_JSON)
    assert ref.spec == "dataverse"
    assert ref.version == "6.0"
