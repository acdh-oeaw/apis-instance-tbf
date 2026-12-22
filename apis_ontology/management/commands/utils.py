"""
Utility/helper functions specific to management commands.
"""

import logging

logger = logging.getLogger(__name__)

GND_URL = "https://d-nb.info/gnd/"
WIKIDATA_URL = "http://www.wikidata.org/entity/"

TB_GND_ID = "118509861"  # GND ID for Thomas Bernhard
TB_WD_ID = "Q44336"  # Wikidata ID for Thomas Bernhard

OPENREFINE_POSTERS_EXPORT = "data/posters/FTB_posters_initial_catalogue_refined.json"

TBIT_PUBLICATIONS = "data/translations/publications.json"
TBIT_TRANSLATIONS = "data/translations/translations.json"
TBIT_TRANSLATORS = "data/translations/translators.json"
TBIT_WORKS = "data/translations/works.json"


def tbit_construct_external_uris(external_id=None):
    """
    Construct GND and Wikidata URIs from "gnd" values in TBit data.

    "gnd" typically contains a single ID, which is a GND ID if it
    starts with a number, or a Wikidata ID if it starts with "Q".

    A single value is not guaranteed, however, and "gnd" may also be null.
    If there is more than one value, a slash is expected as separator.

    :param external_id: a string representing the ID of an object hosted
                        by an external data provider, like the GND or Wikidata
    :type external_id: str or None
    :return: a list containing the constructed URLs, or an empty list
    :rtype: list
    """
    identifiers = uris = []

    if not external_id or not isinstance(external_id, str):
        return uris

    external_id = external_id.strip()

    if multiple_ids := external_id.split("/"):
        for i in multiple_ids:
            i = i.strip()
            if i:
                identifiers.append(i)
    else:
        identifiers.append(external_id)

    uris.append(
        [WIKIDATA_URL + i if i.startswith("Q") else GND_URL + i for i in identifiers]
    )

    return uris


def tbit_normalise_years(year):
    """
    Normalise Thomas Bernhard in translation values for years.

    Return a string representing the year in TBit publication data.

    :param year: a four-digit number, most likely an integer or string,
                 or None if no year is given
    :type year: int, str, None or unknown type
    :return: year as a string, or an empty string if conversion from integer
             is unsuccessful
    :rtype: str
    """
    year = year or ""

    if year and isinstance(year, int):
        year = str(year)
    elif year and not isinstance(year, str):
        logger.warning(f"Year '{year}' is of unknown data type.")
        year = ""

    return year


def tbit_split_language_tag(full_language_tag):
    """
    Split TBit language information into a primary language and its variety
    where applicable.

    Primary languages are represented by ISO 639-1 two-letter codes.
    Varieties can be either region subtags using ISO 3166-1 alpha-2 codes,
    or script subtags using ISO 15924 codes.

    In TBit, primary languages and varieties are typically separated by an
    underscore instead of a hyphen, and all characters are lowercased.

    :param tbit_language_tag: a TBit language tag, e.g. "fr" or "pt_br" or "zh_hans"
    :type tbit_language_tag: str
    :return: a tuple containing strings for the primary language and variety,
             or empty strings if the input is empty or invalid
    :rtype: tuple
    """
    if not full_language_tag:
        return "", ""

    parts = full_language_tag.lower().split("_")

    primary_language = parts[0] if len(parts) > 0 else ""
    variety = parts[1] if len(parts) > 1 else ""

    return primary_language, variety


def tbit_split_publication_details(input_string: str):
    """
    Split Thomas Bernhard in translation publications'
    "publication_details" contents into "other_title_information" and
    "pages".

    The TBit key "publication_details" may contain information about
    issues/volumes and/or page references. With both present, additional
    title information appears to always come first, followed by a page
    reference (or references), separated by comma.

    Issues or volumes are usually referenced via numbers and/or years and/or
    titles. Occasionally, a full date is given.

    Page references are always prefixed with at least one "S." for "Seiten"
    and can be individual pages or page ranges. Multiple page references are
    separated from one another via slashes; typically (though not reliably),
    subsequent page references are each individually prefixed with "S.".
    Examples: S. 5-8 / 27-84
              36-37, S. 209
              337/5, S. 6-7 / S. 8-11
              7: »Correction«, S. 107-126
    """
    other_title_information = ""
    pages = ""

    if isinstance(input_string, str):
        combined_info = input_string.split("S.")
        other_title_information = combined_info[0].strip(" ,")

        page_refs = []
        for page_ref in combined_info[1:]:
            # clean up stray slashes and whitespace
            page_ref = page_ref.strip(" /")
            if multiple_refs := page_ref.split("/"):
                # page refs not prefixed with "S." need further splitting up
                for ref in multiple_refs:
                    ref = ref.strip()
                    if ref:
                        page_refs.append(ref)

        pages = "; ".join(page_refs)

    return other_title_information, pages


def tbit_split_translator_name(translator_name: str):
    """
    Split a given Thomas Bernhard in translation translator's name into
    surname and forename.

    TBit translator names follow the format "Surname, Forename" when more
    than a single name is given.

    Note:
    This function does not attempt to identify or deal with multiple surnames
    or forenames. If a comma is found, everything before it is considered part
    of the surname; everything after it is considered part of the forename.
    If there is no comma, the entire name is considered the surname and the
    forename is left empty.

    :param translator_name: a string containing a TBit translator name
    :type translator_name: str
    :return: a tuple containing the surname and forename as strings,
             or empty strings if the input is empty or not a string
    :rtype: tuple
    """
    surname = ""
    forename = ""

    if not isinstance(translator_name, str):
        return surname, forename

    name_parts = translator_name.strip().split(",", 1)

    surname = name_parts[0].strip()

    if len(name_parts) > 1:
        forename = name_parts[1].strip()

    return surname, forename
