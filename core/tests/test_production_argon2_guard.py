"""Production refuses an Argon2 cost below OWASP's minimums.

See docs/deploy.md#capacity.
"""

from __future__ import annotations

import pytest
from django.core.exceptions import ImproperlyConfigured

from config.settings.guards import assert_production_argon2
from core.tests.production_settings import SettingsRefusedError
from core.tests.production_settings import load_production_settings


@pytest.mark.parametrize(
    ("memory_cost_kib", "time_cost"),
    [(47_104, 1), (19_456, 2), (12_288, 3), (9_216, 4), (7_168, 5)],
)
def test_each_owasp_minimum_is_accepted(memory_cost_kib: int, time_cost: int) -> None:
    assert_production_argon2(
        time_cost=time_cost, memory_cost_kib=memory_cost_kib, parallelism=1
    )


@pytest.mark.parametrize(
    ("memory_cost_kib", "time_cost"),
    [(47_103, 1), (19_455, 2), (12_287, 3), (9_215, 4), (7_167, 5), (102_400, 0)],
)
def test_a_cost_below_every_minimum_is_refused(
    memory_cost_kib: int, time_cost: int
) -> None:
    with pytest.raises(ImproperlyConfigured, match="OWASP's minimum"):
        assert_production_argon2(
            time_cost=time_cost, memory_cost_kib=memory_cost_kib, parallelism=1
        )


def test_every_lane_needs_eight_kib_of_memory() -> None:
    assert_production_argon2(time_cost=5, memory_cost_kib=7_168, parallelism=896)
    with pytest.raises(ImproperlyConfigured, match="DJANGO_ARGON2_PARALLELISM"):
        assert_production_argon2(time_cost=5, memory_cost_kib=7_168, parallelism=897)
    with pytest.raises(ImproperlyConfigured, match="DJANGO_ARGON2_PARALLELISM"):
        assert_production_argon2(time_cost=2, memory_cost_kib=19_456, parallelism=0)


def test_production_refuses_a_weak_argon2_cost_at_startup() -> None:
    with pytest.raises(SettingsRefusedError) as excinfo:
        load_production_settings(
            "ARGON2_MEMORY_COST_KIB", env={"DJANGO_ARGON2_MEMORY_COST_KIB": "8"}
        )
    assert "DJANGO_ARGON2_MEMORY_COST_KIB" in excinfo.value.stderr
