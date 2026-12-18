"""
Go through relations between TBit Manifestations and publisher Groups and
remove any relations which are not consistent with TBit data.

Thomas Bernhard in translation publication data provides one publisher name
per publication. If Manifestations created from TBit data (i.e. ones which
have tbit_shelfmark set) are related to more publishers than the one declared
by TBit, those additional relations ought to be deleted.
"""

import logging

from django.core.management.base import BaseCommand
from simple_history.exceptions import NotHistoricalModelError
from simple_history.utils import update_change_reason

from apis_ontology.management.commands.utils import TBIT_PUBLICATIONS
from apis_ontology.models import Group, GroupIsPublisherOfManifestation, Manifestation
from apis_ontology.utils import load_json_file

logger = logging.getLogger(__name__)


class Command(BaseCommand):
    help = (
        "Delete relations between Manifestations and publisher Groups they "
        "sshould not be connected to (according to the original TBit data)"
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

        change_reason = "delete invalid publisher relations for TBit Manifestations"

        pub_raw = load_json_file(TBIT_PUBLICATIONS)
        pub_sorted = sorted(pub_raw, key=lambda x: int(x["id"]))

        total_pub_count = len(pub_sorted)
        manif_count = 0
        deleted_count = 0

        warn_manif_notexists_count = 0
        warn_group_notexists_count = 0
        warn_multiple_groups_count = 0
        err_failed_del_count = 0
        manif_wo_rel = []

        for pub in pub_sorted:
            p_id = pub["id"]
            p_title = (pub.get("title", "") or "").strip()
            p_signatur = (pub.get("signatur", "") or "").strip()
            p_publisher = (pub.get("publisher", "") or "").strip()

            try:
                m = Manifestation.objects.get(tbit_shelfmark=p_signatur)
                manif_count += 1

                # there should only be one publisher per publication
                if p_publisher:
                    # filter for Group objects with the same label as the publisher name in TBit
                    groups = Group.objects.filter(label=p_publisher).order_by("id")

                    if not groups:
                        warn_group_notexists_count += 1
                        logger.warning(
                            f"No Group named '{p_publisher}' found for TBit publisher info for "
                            f"publication signatur/shelfmark {p_signatur}"
                        )
                        self.stdout.write(
                            self.style.WARNING(
                                f"No Group named '{p_publisher}' found for TBit publisher info for "
                                f"publication signatur/shelfmark {p_signatur}"
                            )
                        )
                    else:
                        if groups.count() > 1:
                            warn_multiple_groups_count += 1
                            logger.warning(
                                f"Found more than one Group named '{p_publisher}' which matches "
                                f"TBit publisher info for publication signatur/shelfmark {p_signatur}: "
                                f"{[g.id for g in groups]}"
                            )
                            self.stdout.write(
                                self.style.WARNING(
                                    f"Found more than one Group named '{p_publisher}' which matches "
                                    f"TBit publisher info for publication signatur/shelfmark {p_signatur}: "
                                    f"{[g.id for g in groups]}"
                                )
                            )

                        group = groups.first()  # use the first group if multiple found

                        # get all (active) publisher relations for the Manifestation
                        active_publisher_relations = (
                            GroupIsPublisherOfManifestation.objects.filter(
                                subj_object_id__isnull=False,
                                obj_object_id=m.id,
                            )
                        )
                        # log Manifestations with no active publisher relations at all
                        if active_publisher_relations.count() < 1:
                            manif_wo_rel.append(m.id)
                            logger.warning(
                                f"No publisher relations found for Manifestation '{m.title}' "
                                f"(ID {m.id}, shelfmark {p_signatur})"
                            )
                            self.stdout.write(
                                self.style.WARNING(
                                    f"No active publisher relations found for Manifestation '{m.title}' "
                                    f"(ID {m.id}, shelfmark {p_signatur})"
                                )
                            )

                        # exlude all valid relations
                        unrelated_publishers = active_publisher_relations.exclude(
                            subj_object_id=group.id
                        )
                        for rel in unrelated_publishers:
                            invalid_publisher = Group.objects.get(id=rel.subj_object_id)
                            if apply_changes:
                                try:
                                    rel.delete()
                                    try:
                                        update_change_reason(rel, change_reason)
                                    except NotHistoricalModelError as e:
                                        logger.debug(e)
                                    except Exception as e:
                                        logger.warning(
                                            f"Could not update change reason for deletion of "
                                            f"GroupIsPublisherOfManifestation relation {rel.id}: {e}"
                                        )
                                        self.stdout.write(
                                            self.style.WARNING(
                                                f"Could not update change reason for deletion of "
                                                f"GroupIsPublisherOfManifestation relation {rel.id}: {e}"
                                            )
                                        )

                                    deleted_count += 1
                                    logger.debug(
                                        f"Deleted GroupIsPublisherOfManifestation relation {rel.id} "
                                        f"for publisher {invalid_publisher.label} (ID {invalid_publisher.id}) "
                                        f"for Manifestation '{m.title}' (ID {m.id})"
                                    )

                                except Exception:
                                    err_failed_del_count += 1
                                    logger.error(
                                        f"Error deleting GroupIsPublisherOfManifestation relation {rel.id} "
                                        f"for publisher {invalid_publisher.label} (ID {invalid_publisher.id}) "
                                        f"for Manifestation '{m.title}' (ID {m.id})"
                                    )
                                    self.stdout.write(
                                        self.style.ERROR(
                                            f"Error deleting GroupIsPublisherOfManifestation relation {rel.id} "
                                            f"for publisher {invalid_publisher.label} (ID {invalid_publisher.id}) "
                                            f"for Manifestation '{m.title}' (ID {m.id})"
                                        )
                                    )

                            else:
                                deleted_count += 1
                                logger.debug(
                                    f"[DRY RUN] Would delete GroupIsPublisherOfManifestation relation {rel.id} "
                                    f"for publisher {invalid_publisher.label} (ID {invalid_publisher.id}) "
                                    f"for Manifestation '{m.title}' (ID {m.id})"
                                )

            except Manifestation.DoesNotExist:
                warn_manif_notexists_count += 1
                logger.warning(
                    f"Could not retrieve Manifestation object with tbit_shelfmark "
                    f"{p_signatur} for TBit publication '{p_title}' (ID {p_id})"
                )
                self.stdout.write(
                    self.style.WARNING(
                        f"Could not retrieve Manifestation object with tbit_shelfmark "
                        f"{p_signatur} for TBit publication '{p_title}' (ID {p_id})"
                    )
                )

        # summary
        self.stdout.write(self.style.SUCCESS("\n" + "=" * 60))
        if not apply_changes:
            self.stdout.write(self.style.WARNING("DRY RUN Summary:"))
        else:
            self.stdout.write(self.style.SUCCESS("Summary:"))

        msg_total = f"Total publications: {total_pub_count}"
        msg_found = f"  Found:      {manif_count} Manifestations"
        msg_manif_not_found = (
            f"  Not found:  {warn_manif_notexists_count} Manifestations"
        )

        msg_deleted = f"  Deleted:    {deleted_count} publisher relations"
        msg_failed_deletion = f"  Failed:     {err_failed_del_count} relation deletions"

        msg_warn_no_group = f"  Group not found:   {warn_group_notexists_count}"
        msg_warn_duplicate_groups = f"  Group not unique:  {warn_multiple_groups_count}"

        msg_warn_no_relations = (
            f"  Manifestations without publisher relations:  {manif_wo_rel}"
        )

        self.stdout.write(msg_total)

        self.stdout.write(self.style.SUCCESS(msg_found))
        if warn_manif_notexists_count > 0:
            self.stdout.write(self.style.WARNING(msg_manif_not_found))

        self.stdout.write(self.style.SUCCESS(msg_deleted))
        if err_failed_del_count > 0:
            self.stdout.write(self.style.ERROR(msg_failed_deletion))

        if warn_group_notexists_count > 0:
            self.stdout.write(self.style.WARNING(msg_warn_no_group))
        if warn_multiple_groups_count > 0:
            self.stdout.write(self.style.WARNING(msg_warn_duplicate_groups))

        if len(manif_wo_rel) > 0:
            self.stdout.write(self.style.WARNING(msg_warn_no_relations))

        self.stdout.write(self.style.SUCCESS("=" * 60))
