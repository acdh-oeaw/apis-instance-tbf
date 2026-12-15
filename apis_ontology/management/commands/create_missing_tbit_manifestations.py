"""
Create new Manifestation instances from TBit publications which have not
yet been imported.

Compares Thomas Bernhard in translation publication signature values with
existing Manifestation tbit_shelfmark values to determine which publications
are already present in the database and which objects were missed during the
initial import. New instances are created without any relations to other
entities to keep the management command simple and focussed.
"""

import logging

from django.core.management.base import BaseCommand
from simple_history.exceptions import NotHistoricalModelError
from simple_history.utils import update_change_reason

from apis_ontology.models import Manifestation
from apis_ontology.utils import (
    get_matching_language_variety_code,
    get_matching_primary_language_code,
    load_json_file,
)

from .utils import (
    TBIT_PUBLICATIONS,
    tbit_split_language_tag,
    tbit_split_publication_details,
)

logger = logging.getLogger(__name__)


class Command(BaseCommand):
    help = (
        "Reingest TBit publication data and create new Manifestation instances "
        "for every publication whose signature has not yet been set as "
        "tbit_shelfmark value."
    )

    def add_arguments(self, parser):
        parser.add_argument(
            "--apply",
            action="store_true",
            help="Write changes. Without this option, only report planned changes.",
        )

    def handle(self, *args, **options):
        apply_changes = options["apply"]

        if not apply_changes:
            self.stdout.write(
                self.style.WARNING("DRY RUN MODE - No changes will be saved")
            )

        change_reason = "create missing TBit Manifestations"

        pub_raw = load_json_file(TBIT_PUBLICATIONS)
        pub_sorted = sorted(pub_raw, key=lambda x: int(x["id"]))
        total_pub_count = len(pub_sorted)

        created_count = 0
        skipped_count = 0
        skipped_pub_count = 0
        error_count = 0
        warning_count = 0

        for pub in pub_sorted:
            p_title = (pub.get("title", "") or "").strip()
            p_signatur = (pub.get("signatur", "") or "").strip()

            try:
                m = Manifestation.objects.get(tbit_shelfmark=p_signatur)
                skipped_count += 1
                logger.debug(
                    f"Manifestation with tbit_shelfmark {m.tbit_shelfmark} "
                    f"already exists (ID {m.id}, '{m.title}'). Skipping."
                )

            except Manifestation.DoesNotExist:
                # model instance with this shelfmark does not yet exist in
                # database -> create new object with data from TBit publication
                logger.debug(
                    f"No Manifestation with tbit_shelfmark {p_signatur} "
                    f"found. Creating."
                )

                # language needs special handling
                p_language = (pub.get("language", "") or "").strip()
                # publication details needs special handling
                p_pub_details = (pub.get("publication_details", "") or "").strip()
                # short title needs special handling
                p_short_title = (pub.get("short_title", "") or "").strip()
                p_year_display = (pub.get("year_display", "") or "").strip()

                # split up language information
                language_raw, variety_raw = tbit_split_language_tag(p_language)
                if not language_raw:
                    logger.error(
                        f"Could not parse language '{p_language}' for {p_signatur}"
                    )
                    error_count += 1
                    continue
                primary_language = get_matching_primary_language_code(language_raw)
                language_variety = (
                    get_matching_language_variety_code(variety_raw)
                    if variety_raw
                    else ""
                )
                if variety_raw and not language_variety:
                    logger.warning(
                        f"Could not find matching language variety for '{variety_raw}'"
                    )
                    warning_count += 1
                    continue

                # extract pages from publication_details, store rest in other_title_information
                other_title_information = ""
                relevant_pages = ""
                if p_pub_details:
                    other_title_information, relevant_pages = (
                        tbit_split_publication_details(p_pub_details)
                    )

                # store short title info in other_title_information (if not already present)
                if p_short_title and p_short_title not in other_title_information:
                    other_title_information += f" (short title: {p_short_title})"
                    other_title_information.strip()
                    logger.debug(
                        f"TBit publication short_title '{p_short_title}' "
                        f"added to other_title_information"
                    )

                if apply_changes:
                    try:
                        new_man = Manifestation.objects.create(
                            title=p_title,
                            tbit_shelfmark=p_signatur,
                            primary_language=primary_language,
                            language_variety=language_variety,
                            other_title_information=other_title_information,
                            publication_date=p_year_display,
                            relevant_pages=relevant_pages,
                        )
                        if change_reason:
                            try:
                                update_change_reason(new_man, change_reason)
                            except NotHistoricalModelError as e:
                                logger.debug(e)
                            except Exception as e:
                                warning_count += 1
                                logger.warning(
                                    f"Could not update change reason for "
                                    f"Manifestation ID {new_man.id}: {e}"
                                )
                                self.stdout.write(
                                    self.style.WARNING(
                                        f"Could not update change reason for "
                                        f"Manifestation ID {new_man.id}: {e}"
                                    )
                                )
                        created_count += 1
                        logger.debug(
                            f"Created new Manifestation '{p_title}' (ID {new_man.id}) "
                            f"with tbit_shelfmark {p_signatur}"
                        )
                    except Exception as e:
                        error_count += 1
                        logger.error(
                            f"Failed to create new Manifestation with "
                            f"tbit_shelfmark {p_signatur}: {e}"
                        )
                        self.stdout.write(
                            self.style.ERROR(
                                f"Failed to create new Manifestation with "
                                f"tbit_shelfmark {p_signatur}: {e}"
                            )
                        )

                else:
                    created_count += 1
                    logger.debug(
                        f"[DRY RUN] Would create new Manifestation '{p_title}' "
                        f"with tbit_shelfmark {p_signatur}"
                    )

        # summary
        self.stdout.write(self.style.SUCCESS("\n" + "=" * 60))
        if not apply_changes:
            self.stdout.write(self.style.WARNING("DRY RUN Summary:"))
        else:
            self.stdout.write(self.style.SUCCESS("Summary:"))

        msg_created = f"  Created:  {created_count} Manifestations"
        msg_skipped = f"  Skipped:  {skipped_count} Manifestations (tbit_shelfmark already exists)"
        msg_pub_skipped = f"  Skipped:  {skipped_pub_count} TBit publication"

        msg_errors = f"  Errors warnings: {error_count}"
        msg_warnings = f"  Other warnings: {warning_count}"

        self.stdout.write(f"  Total publications: {total_pub_count}")
        self.stdout.write(self.style.SUCCESS(msg_created))
        self.stdout.write(self.style.SUCCESS(msg_skipped))

        if skipped_pub_count > 0:
            self.style.WARNING(msg_pub_skipped)
        if error_count > 0:
            self.stdout.write(self.style.ERROR(msg_errors))
        if warning_count > 0:
            self.stdout.write(self.style.WARNING(msg_warnings))

        self.stdout.write(self.style.SUCCESS("=" * 60))
