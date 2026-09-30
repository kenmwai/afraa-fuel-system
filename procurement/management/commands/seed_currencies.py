from django.core.management.base import BaseCommand
from procurement.airport_importer import seed_major_currencies

class Command(BaseCommand):
    help = "Seeds major world and African aviation currencies with baseline USD exchange rates."

    def handle(self, *args, **options):
        self.stdout.write(self.style.NOTICE("Seeding major global and African aviation currencies..."))
        try:
            stats = seed_major_currencies()
            self.stdout.write(self.style.SUCCESS(
                f"Currencies Seeding Complete! Created: {stats['created']}, "
                f"Updated: {stats['updated']}, Total: {stats['total']}"
            ))
        except Exception as e:
            self.stdout.write(self.style.ERROR(f"Seeding failed: {str(e)}"))
