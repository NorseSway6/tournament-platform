from django.db import transaction

from apps.matches.application.public import MatchesOperations
from devtools.application.seed_demo import SeedDemo
from devtools.infrastructure.demo_repository import DjangoDemoRepository


def build_seed_demo(matches: MatchesOperations) -> SeedDemo:
    return SeedDemo(DjangoDemoRepository(), matches, transaction.atomic)
