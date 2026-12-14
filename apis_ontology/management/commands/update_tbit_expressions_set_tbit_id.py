"""
Compare existing Expression objects with Thomas Bernhard in translations data
and assign TBit translation IDs to existing Expressions with translators
and matching titles.
"""

import logging

from django.core.exceptions import MultipleObjectsReturned, ObjectDoesNotExist
from django.core.management.base import BaseCommand
from simple_history.exceptions import NotHistoricalModelError
from simple_history.utils import update_change_reason

from apis_ontology.management.commands.utils import (
    TBIT_TRANSLATIONS,
)
from apis_ontology.models import Expression, Person, PersonIsTranslatorOfExpression
from apis_ontology.utils import load_json_file

logger = logging.getLogger(__name__)


class Command(BaseCommand):
    help = "Assign TBit IDs to existing Expressions with relations to translators."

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

        change_reason = "set tbit_id for TBit Expressions"

        translations_raw = load_json_file(TBIT_TRANSLATIONS)
        translations_sorted = sorted(translations_raw, key=lambda x: int(x["id"]))

        total_transl_count = len(translations_sorted)

        skipped_count = 0
        updated_count = 0
        update_err_count = 0
        notfound_count = 0
        translations_wo_title = []
        multiple_titles_count = 0
        missing_translator_relation = []
        change_reason_err_count = 0

        # query PersonIsTranslatorOfExpression for valid/active relations
        # and retrieve all Expression IDs

        # get IDs for all Expressions with valid/"active" tranlator relations
        expressions_with_translators = (
            PersonIsTranslatorOfExpression.objects.exclude(obj_object_id__isnull=True)
            .exclude(subj_object_id__isnull=True)
            .values_list("obj_object_id", flat=True)
            .distinct("obj_object_id")
            .order_by()
        )
        # only consider Expressions with expression_type "T" set and without
        # existing tbit_id suitable
        translation_expressions = Expression.objects.filter(
            expression_type__exact="T",
            id__in=expressions_with_translators,
            tbit_id__isnull=True,
        ).order_by("id")

        for t in translations_sorted:
            tbit_id = int(t["id"])
            t_title = t["title"] or ""
            t_translator_ids = t["translators"]

            t_title = t_title.strip()

            if Expression.objects.filter(tbit_id=tbit_id).exists():
                skipped_count += 1
                continue

            # skip translations without title as they cannot reliably be matched
            # to (equally title-less) Expressions
            if not t_title:
                translations_wo_title.append(tbit_id)
                continue

            try:
                exp = translation_expressions.get(title=t_title)
                exp_id = exp.id
                exp_title = exp.title
                count_missing_rel = 0

                persons_with_matching_tbit_pids = Person.objects.filter(
                    tbit_pid__in=t_translator_ids
                )

                for person in persons_with_matching_tbit_pids:
                    try:
                        PersonIsTranslatorOfExpression.objects.get(
                            subj_object_id=person.id, obj_object_id=exp_id
                        )
                    except ObjectDoesNotExist:
                        missing_translator_relation.append(exp_id)
                        count_missing_rel += 1

                        logger.warning(
                            f"Expression '{exp_title}' (ID {exp_id}) has no translator "
                            f"relation to Person {person.forename} {person.surname} "
                            f"(ID {person.id})"
                        )
                        self.stdout.write(
                            self.style.WARNING(
                                f"Expression '{exp_title}' (ID {exp_id}) has no translator "
                                f"relation to Person {person.forename} {person.surname} "
                                f"(ID {person.id})"
                            )
                        )

                # set tbit_id for Expression if it has relations with all translators
                # it should have relations with
                if count_missing_rel == 0:
                    if apply_changes:
                        try:
                            exp.tbit_id = tbit_id
                            exp.save()
                            try:
                                update_change_reason(exp, change_reason)
                            except NotHistoricalModelError as e:
                                logger.debug(e)
                            except Exception as e:
                                change_reason_err_count += 1
                                logger.warning(
                                    f"Could not update change reason for Expression ID {exp_id}: {e}"
                                )
                                self.stdout.write(
                                    self.style.WARNING(
                                        f"Could not update change reason for Expression ID {exp_id}: {e}"
                                    )
                                )
                            updated_count += 1
                            logger.debug(
                                f"Updated Expression ID {exp_id} ('{exp_title}')"
                            )
                        except Exception as e:
                            update_err_count += 1
                            logger.error(
                                f"Error updating Expression '{exp_title}' (ID {exp_id}): {e}"
                            )
                            self.stdout.write(
                                self.style.ERROR(
                                    f"Error updating Expression '{exp_title}' (ID {exp_id}): {e}"
                                )
                            )
                    else:
                        updated_count += 1
                        logger.debug(
                            f"[DRY RUN] Would update Expression '{exp_title}' (ID {exp_id}) "
                            f"with tbit_id: {tbit_id}"
                        )
                        translation_expressions = translation_expressions.exclude(
                            id=exp_id
                        )

            except ObjectDoesNotExist:
                notfound_count += 1
                logger.warning(
                    f"No Expression matching title '{t_title}' of translation ID {tbit_id}"
                )
                self.stdout.write(
                    self.style.WARNING(
                        f"No Expression matching title '{t_title}' of translation ID {tbit_id}"
                    )
                )
            except MultipleObjectsReturned:
                multiple_titles_count += 1
                logger.warning(
                    f"Found more than one Expression matching title "
                    f"'{t_title}' of translation {tbit_id}"
                )
                self.stdout.write(
                    self.style.WARNING(
                        f"Found more than one Expression matching title "
                        f"'{t_title}' of translation {tbit_id}"
                    )
                )

        # summary
        self.stdout.write(self.style.SUCCESS("\n" + "=" * 60))
        if not apply_changes:
            self.stdout.write(self.style.WARNING("DRY RUN Summary:"))
        else:
            self.stdout.write(self.style.SUCCESS("Summary:"))

        msg_total = f"Total translations: {total_transl_count}"
        msg_skipped = f"Skipped:    {skipped_count} Expressions with tbit_id set"

        msg_exp_notfound = (
            f"Not found:  {notfound_count} translation titles (no matching Expressions)"
        )

        msg_update_success = f"Updated:    {updated_count} Expressions"
        msg_update_failed = (
            f"Failed:     {update_err_count} Expression updates with tbit_id"
        )

        msg_duplicate_expression = (
            f"Duplicate:  {multiple_titles_count} Expression titles"
        )
        msg_list_skipped_wo_title = (
            f"Skipped {len(translations_wo_title)} translations without title"
        )

        msg_list_ids = "  Expression IDs "
        msg_missing_relations = f"Skipped:    {len(missing_translator_relation)} Expressions with missing translator relations"
        msg_change_reason = (
            f"Failed:  {change_reason_err_count} history change reason update"
        )

        self.stdout.write(msg_total)

        if skipped_count > 0:
            self.stdout.write(msg_skipped)

        if notfound_count > 0:
            self.stdout.write(self.style.WARNING(msg_exp_notfound))

        self.stdout.write(self.style.SUCCESS(msg_update_success))

        if update_err_count > 0:
            self.stdout.write(self.style.ERROR(msg_update_failed))

        if multiple_titles_count > 0:
            self.stdout.write(self.style.WARNING(msg_duplicate_expression))
            self.stdout.write(msg_list_ids + str(multiple_titles_count))

        if len(translations_wo_title) > 0:
            self.stdout.write(self.style.WARNING(msg_list_skipped_wo_title))
            self.stdout.write(msg_list_ids + str(translations_wo_title))

        if len(missing_translator_relation) > 0:
            self.stdout.write(self.style.WARNING(msg_missing_relations))
            self.stdout.write(msg_list_ids + str(missing_translator_relation))

        if change_reason_err_count > 0:
            self.stdout.write(self.style.WARNING(msg_change_reason))

        self.stdout.write(self.style.SUCCESS("=" * 60))
