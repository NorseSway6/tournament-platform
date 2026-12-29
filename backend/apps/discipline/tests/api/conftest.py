import pytest


@pytest.fixture
def caution(event_factory):
    def create(sequence=1, **fields):
        return event_factory(
            sequence,
            type="yellow",
            shot_outcome=None,
            goal_kind=None,
            **({"reason_code": "dissent"} | fields),
        )

    return create
