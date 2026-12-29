import pytest

from apps.media_assets.domain.policies import AvatarPolicy


@pytest.fixture
def avatar_policy():
    return AvatarPolicy()
