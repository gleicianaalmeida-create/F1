import pytest

from f1.exceptions import ExtractionError, F1Error, LoadError, TransformError


@pytest.mark.parametrize("error", [ExtractionError, TransformError, LoadError])
def test_domain_errors_inherit_from_f1_error(error):
    assert issubclass(error, F1Error)
