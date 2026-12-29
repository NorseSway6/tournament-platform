from uuid import uuid4

import pytest

from apps.audit.application.public import CorrectionRecord


@pytest.fixture
def correction_record():
    def create(*, replace=False):
        return CorrectionRecord(
            1, uuid4(), uuid4(), uuid4() if replace else None, 2, 3, "Wrong event"
        )

    return create
