import pytest


@pytest.fixture(autouse=True)
def _record_markers(request, record_property):
    """Store each test's markers in the junit file, for summarize.py."""
    record_property(
        "markers", ",".join(sorted(m.name for m in request.node.iter_markers() if m.name != "parametrize"))
    )
