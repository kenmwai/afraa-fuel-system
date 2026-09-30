from django.core.management.base import BaseCommand
from procurement.airport_importer import fetch_and_import_global_airports

class Command(BaseCommand):
    help = "Imports world airports from OpenFlights / OurAirports global aviation database."

    def add_arguments(self, parser):
        parser.add_argument(
            '--url',
            type=str,
            help="Custom source URL for OpenFlights CSV dataset."
        )

    def handle(self, *args, **options):
        self.stdout.write(self.style.NOTICE("Fetching global airport dataset from authoritative source..."))
        try:
            kwargs = {}
            if options.get('url'):
                kwargs['source_url'] = options['url']
            stats = fetch_and_import_global_airports(**kwargs)
            self.stdout.write(self.style.SUCCESS(
                f"Global Airport Import Complete! Created: {stats['created']}, "
                f"Updated: {stats['updated']}, Total Processed: {stats['total']}"
            ))
        except Exception as e:
            self.stdout.write(self.style.ERROR(f"Import failed: {str(e)}"))
