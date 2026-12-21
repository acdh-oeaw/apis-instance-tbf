""" """

import logging

from django.core.management.base import BaseCommand
from simple_history.exceptions import NotHistoricalModelError
from simple_history.utils import update_change_reason

from apis_ontology.models import Expression, PersonIsTranslatorOfExpression

logger = logging.getLogger(__name__)


class Command(BaseCommand):
    help = "Set expression_type 'T' for Expression instances with relations to translators."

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

        change_reason = "set expression_type for translation Expressions"
        expression_type = "T"

        updated_count = 0
        error_count = 0
        warning_count = 0

        # query PersonIsTranslatorOfExpression for valid/active relations
        # and retrieve all Expression IDs
        expressions_with_translators = (
            PersonIsTranslatorOfExpression.objects.exclude(obj_object_id__isnull=True)
            .exclude(subj_object_id__isnull=True)
            .values_list("obj_object_id", flat=True)
        )

        # fetch Expressions whose IDs match
        translation_expressions = Expression.objects.filter(
            id__in=expressions_with_translators,
        ).order_by("id")
        logger.debug(
            f"Found {translation_expressions.count()} translation Expression "
            f"objects with associated translator data."
        )

        for exp in translation_expressions:
            exp_id = exp.id
            exp_title = exp.title
            exp_type = exp.expression_type

            if exp_type:
                continue

            if apply_changes:
                try:
                    exp.expression_type = expression_type
                    exp.save()
                    try:
                        update_change_reason(exp, change_reason)
                    except NotHistoricalModelError as e:
                        logger.debug(e)
                    except Exception as e:
                        warning_count += 1
                        logger.warning(
                            f"Could not update change reason for Expression ID {exp_id}: {e}"
                        )
                        self.stdout.write(
                            self.style.WARNING(
                                f"Could not update change reason for Expression ID {exp_id}: {e}"
                            )
                        )
                    updated_count += 1
                    logger.debug(f"Updated Expression ID {exp_id} ('{exp_title}')")
                except Exception as e:
                    error_count += 1
                    logger.error(
                        f"Error updating Expression ID {exp_id} ('{exp_title}'): {e}"
                    )
                    self.stdout.write(
                        self.style.ERROR(
                            f"Error updating Expression ID {exp_id} "
                            f"('{exp_title}'): {e}"
                        )
                    )
            else:
                updated_count += 1
                logger.debug(
                    f"[DRY RUN] Would update Expression ID {exp_id} ('{exp_title}')"
                )

        # summary
        self.stdout.write(self.style.SUCCESS("\n" + "=" * 60))

        if not apply_changes:
            self.stdout.write(self.style.WARNING("DRY RUN Summary:"))
        else:
            self.stdout.write(self.style.SUCCESS("Summary:"))

        self.stdout.write(
            self.style.SUCCESS(f"  Updated:  {updated_count} Expressions")
        )

        if error_count > 0:
            self.stdout.write(self.style.ERROR(f"  Update errors:   {error_count}"))
        if warning_count > 0:
            self.stdout.write(
                self.style.WARNING(f"  Additional warnings: {warning_count}")
            )
        self.stdout.write(self.style.SUCCESS("=" * 60))
