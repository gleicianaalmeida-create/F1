from f1.config.endpoints import ENDPOINTS, SESSION_ENDPOINTS
from f1.transform.schemas import SCHEMAS


def test_every_endpoint_has_a_schema():
    assert set(ENDPOINTS) == set(SCHEMAS)


def test_session_endpoints_are_partitioned_by_session():
    for name in SESSION_ENDPOINTS:
        assert ENDPOINTS[name].partition_key == "session_key"


def test_natural_key_columns_exist_in_schema():
    for name, spec in ENDPOINTS.items():
        assert set(spec.natural_key) <= set(SCHEMAS[name]), name


def test_deprecated_fields_are_not_in_schema():
    for name, spec in ENDPOINTS.items():
        assert not set(spec.deprecated_fields) & set(SCHEMAS[name]), name
