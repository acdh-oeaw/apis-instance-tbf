"""
Compare existing Person instances with TBit data and assign TBit translator IDs
to Persons who are identifiable as TBit translators.

Persons are matched by comparing the GND and Wikidate Uris associated with them
with the "gnd" values set for Thomas Bernhard in translation translators (which
were used to create these Uris in the first place during the initial import of
TBit data). As a fallback, a name-based comparison is performed.
"""

import logging

from apis_core.uris.models import Uri
from django.core.management.base import BaseCommand
from simple_history.exceptions import NotHistoricalModelError
from simple_history.utils import update_change_reason

from apis_ontology.management.commands.utils import (
    TBIT_TRANSLATORS,
    tbit_split_translator_name,
)
from apis_ontology.models import Person, PersonIsTranslatorOfExpression
from apis_ontology.utils import get_ct, load_json_file

logger = logging.getLogger(__name__)


class Command(BaseCommand):
    help = (
        "Assign TBit IDs to existing Person instances which can be "
        "matched to TBit translators based on GND or Wikidata identifiers, "
        "or, as fallback, their names."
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

        change_reason = "set tbit_pid for TBit translator Persons"

        translators_raw = load_json_file(TBIT_TRANSLATORS)
        translators_sorted = sorted(translators_raw, key=lambda x: int(x["id"]))

        skipped_count = 0
        updated_count = 0
        update_err_count = 0
        translators_wo_name = []
        missing_person_obj = []
        change_reason_err_count = 0

        # get IDs for all Persons with valid/"active" translator relations
        translator_person_ids = (
            PersonIsTranslatorOfExpression.objects.exclude(obj_object_id__isnull=True)
            .exclude(subj_object_id__isnull=True)
            .values_list("subj_object_id", flat=True)
            .distinct()
            .order_by()
        )
        translating_persons = Person.objects.filter(
            id__in=translator_person_ids,
        ).order_by("id")

        for ts in translators_sorted:
            tbit_pid = int(ts["id"])
            t_gnd = ts["gnd"] or ""
            t_name = ts["name"] or ""

            t_name = t_name.strip()
            surname, forename = tbit_split_translator_name(t_name)

            person = None

            if Person.objects.filter(tbit_pid=tbit_pid).exists():
                skipped_count += 1
                continue

            if not surname and not forename:
                translators_wo_name.append(tbit_pid)
                continue

            # query based on existing/"active" GND/Wikidata Uris first (as these are unique identifiers)
            if t_gnd and not person:
                uri = Uri.objects.filter(
                    uri__endswith=t_gnd,
                    content_type=get_ct(Person),
                    object_id__isnull=False,
                )
                if uri.exists():
                    person = Person.objects.get(id=uri[0].object_id)

            # if there is no GND/Wikidata info, look up translator Persons by translator name
            if t_name and not person:
                named_translator = translating_persons.filter(
                    surname=surname,
                    forename=forename,
                    tbit_pid__isnull=True,
                ).order_by("id")
                if named_translator.exists():
                    person = named_translator.first()
                else:
                    # look up surname, forename as above, but do not limit the
                    # QuerySet to translator Persons; instead look at all Personsno translator is not found, try to find Persons
                    named_person = Person.objects.filter(
                        surname=surname,
                        forename=forename,
                        tbit_pid__isnull=True,
                    ).order_by("id")
                    if named_person.exists():
                        person = named_person.first()

            if person:
                if apply_changes:
                    try:
                        person.tbit_pid = tbit_pid
                        person.save()
                        try:
                            update_change_reason(person, change_reason)
                        except NotHistoricalModelError as e:
                            logger.debug(e)
                        except Exception as e:
                            change_reason_err_count += 1
                            logger.warning(
                                f"Could not update change reason for Person ID {person.id}: {e}"
                            )
                            self.stdout.write(
                                self.style.WARNING(
                                    f"Could not update change reason for Person ID {person.id}: {e}"
                                )
                            )
                        updated_count += 1
                        logger.debug(
                            f"Updated Person '{person.forename} {person.surname}' "
                            f"(ID {person.id}) with tbit_pid: {tbit_pid}"
                        )
                    except Exception as e:
                        update_err_count += 1
                        logger.error(
                            f"Error updating Person '{person.forename} {person.surname}' "
                            f"(ID {person.id}): {e}"
                        )
                        self.stdout.write(
                            self.style.ERROR(
                                f"Error updating Person '{person.forename} {person.surname}' "
                                f"(ID {person.id}): {e}"
                            )
                        )
                else:
                    updated_count += 1
                    logger.debug(
                        f"[DRY RUN] Would update Person '{person.forename} {person.surname}' "
                        f"(ID {person.id}) with tbit_pid: {tbit_pid}"
                    )
            else:
                missing_person_obj.append(tbit_pid)
                logger.warning(
                    f"No Person instance found for TBit translator "
                    f"{t_name} (translator ID {tbit_pid})"
                )
                self.stdout.write(
                    self.style.WARNING(
                        f"No Person instance found for TBit translator "
                        f"{t_name} (translator ID {tbit_pid})"
                    )
                )

        # summary
        self.stdout.write(self.style.SUCCESS("\n" + "=" * 60))
        if not apply_changes:
            self.stdout.write(self.style.WARNING("DRY RUN Summary:"))
        else:
            self.stdout.write(self.style.SUCCESS("Summary:"))

        msg_total = f"Total translators: {len(translators_sorted)}"
        msg_skipped = f"Skipped:    {skipped_count} Persons with tbit_pid set"

        msg_update_success = f"Updated:    {updated_count} Persons"
        msg_update_failed = (
            f"Failed:     {update_err_count} Person updates with tbit_pid"
        )

        msg_list_ids = "  TBit translator IDs "
        msg_skipped_wo_name = (
            f"Skipped:    {len(translators_wo_name)} translators without name"
        )
        msg_missing_person_obj = (
            f"Missing:    {len(missing_person_obj)} "
            f"translators whose names match no Person"
        )

        msg_change_reason = (
            f"Failed:  {change_reason_err_count} history change reason update"
        )

        self.stdout.write(msg_total)

        if skipped_count > 0:
            self.stdout.write(msg_skipped)

        self.stdout.write(self.style.SUCCESS(msg_update_success))

        if update_err_count > 0:
            self.stdout.write(self.style.ERROR(msg_update_failed))

        if len(translators_wo_name) > 0:
            self.stdout.write(self.style.WARNING(msg_skipped_wo_name))
            self.stdout.write(msg_list_ids + str(translators_wo_name))

        if len(missing_person_obj) > 0:
            self.stdout.write(self.style.WARNING(msg_missing_person_obj))
            self.stdout.write(msg_list_ids + str(missing_person_obj))

        if change_reason_err_count > 0:
            self.stdout.write(self.style.WARNING(msg_change_reason))

        self.stdout.write(self.style.SUCCESS("=" * 60))
