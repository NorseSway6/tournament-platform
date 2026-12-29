from io import StringIO

import pytest
from django.core.management import call_command


@pytest.fixture
def seed_demo():
    def run(**options):
        call_command("seed_demo", stdout=StringIO(), **options)

    return run
