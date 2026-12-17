"""Tekee tietokannasta johdonmukaisen kopion käytön aikana: python manage.py varmuuskopio"""
import sqlite3
from datetime import datetime, timezone
from pathlib import Path

from django.conf import settings
from django.core.management.base import BaseCommand


class Command(BaseCommand):
    help = "Kopioi SQLite-tietokannan hakemistoon DATA_DIR/varmuuskopiot ja poistaa vanhimmat."

    def add_arguments(self, parser):
        parser.add_argument("--sailyta", type=int, default=14, help="Säilytettävien kopioiden määrä (oletus 14)")

    def handle(self, *args, sailyta, **opts):
        lahde = Path(settings.DATABASES["default"]["NAME"])
        kohdehakemisto = Path(settings.DATA_DIR) / "varmuuskopiot"
        kohdehakemisto.mkdir(parents=True, exist_ok=True)
        kohde = kohdehakemisto / f"lokipalvelu-{datetime.now(timezone.utc):%Y%m%d-%H%M%S}.sqlite3"
        with sqlite3.connect(lahde) as a, sqlite3.connect(kohde) as b:
            a.backup(b)
        kopiot = sorted(kohdehakemisto.glob("lokipalvelu-*.sqlite3"))
        for vanha in kopiot[:-sailyta]:
            vanha.unlink()
        self.stdout.write(self.style.SUCCESS(f"Varmuuskopio: {kohde}"))
