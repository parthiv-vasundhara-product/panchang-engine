from app.config import ENGINE_VERSION, cache_version


def test_cache_key_includes_convention_and_version():
    base = cache_version("drik-v1", "1")
    assert base == f"{ENGINE_VERSION}+drik-v1@1"
    assert cache_version("drik-v1", "2") != base
    assert cache_version("astronomical", "1") != base


def test_cache_key_rejects_missing_convention_identity():
    import pytest

    with pytest.raises(ValueError):
        cache_version("", "1")
    with pytest.raises(ValueError):
        cache_version("drik-v1", "")
