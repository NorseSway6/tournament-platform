"""Создаёт демонстрационный набор данных для разработки."""

from django.conf import settings
from django.core.management.base import BaseCommand, CommandError

from bootstrap.container import seed_demo
from devtools.application.fixtures import ORG_SLUG, USERS
from devtools.application.ports import DemoDataError


class Command(BaseCommand):
    help = "Создаёт демо-организацию, турнир, команды, матчи и пользователей для фронтенда."

    def add_arguments(self, parser):
        parser.add_argument(
            "--force",
            action="store_true",
            help="Разрешить запуск при DEBUG=false (по умолчанию команда работает только в DEBUG).",
        )
        parser.add_argument(
            "--reset-protocol",
            action="store_true",
            help="Очистить только протоколы существующего демо-турнира и записать их заново.",
        )

    def handle(self, *args, **options):
        if not settings.DEBUG and not options["force"]:
            raise CommandError("seed_demo работает только при DJANGO_DEBUG=true (или с --force).")
        try:
            result = seed_demo.execute(reset_protocol=options["reset_protocol"])
        except DemoDataError as error:
            raise CommandError(str(error)) from error
        if result.status == "existing":
            self.stdout.write("Демо-данные уже есть, ничего не делаю.")
        elif result.status == "reset":
            self.stdout.write(self.style.SUCCESS("Протоколы демо-матчей обновлены."))
        else:
            self._print_summary(result.data)

    def _print_summary(self, data):
        self.stdout.write(self.style.SUCCESS("Демо-данные созданы."))
        self.stdout.write(
            "Учётные данные демо-аккаунтов заданы в devtools/application/fixtures.py."
        )
        for username, display_name, _ in USERS:
            self.stdout.write(f"  {username:<11} {display_name}")
        self.stdout.write(f"Организация id={data.organization_id} slug={ORG_SLUG}")
        self.stdout.write(f"Турнир id={data.tournament_id} slug=demo-cup")
        labels = ["подтверждён", "подтверждён", "подтверждён", "идёт сейчас", "скоро", "скоро"]
        for match_id, label in zip(data.match_ids, labels, strict=True):
            self.stdout.write(f"  матч id={match_id} ({label})")
