import pathlib

from apis_core.apis_entities.models import AbstractEntity
from apis_core.entities.abc import E21_Person, E53_Place, E74_Group, Entity
from apis_core.generic.abc import GenericModel
from apis_core.history.models import VersionMixin
from apis_core.relations.models import Relation
from apis_core.utils.rdf import load_uri_using_path
from django.core.validators import MaxValueValidator, MinValueValidator
from django.db import models
from django.utils.translation import gettext_lazy as _
from django.utils.translation import pgettext_lazy
from django_interval.fields import FuzzyDateParserField

from .rdf_configs import event, work


class EventTypes(models.TextChoices):
    EXHIBITION = "Ausstellung", _("exhibition")
    BOOK_PRESENTATION = "Buchpräsentation", _("book presentation")
    CONFERENCE = "Konferenz", _("conference")
    BOOK_READING = "Lesung", _("book reading")
    SCREENING = "Videovorführung", _("screening")
    LECTURE = "Vortrag", _("lecture")


class TBitCategories(models.TextChoices):
    """
    Categorisation of Works by Thomas Bernhard in translation website.

    TextChoices values are set to German short names since the working
    language is assumed to be German. Full names used by TBit are
    stored in (translatable) labels (partially modified to include
    super categories/labels as quasi prefix).
    """

    NOVELS = ("Romane", pgettext_lazy("TBit category", "prose: novels"))
    NOVELLAS = (
        "Novellen",
        pgettext_lazy("TBit category", "prose: novellas & short prose"),
    )
    AUTOBIOGRAPHY = (
        "Autobiografie",
        pgettext_lazy("TBit category", "prose: autobiography"),
    )
    DRAMA = "Drama", pgettext_lazy("TBit category", "drama & libretti")
    POETRY = "Lyrik", pgettext_lazy("TBit category", "poetry")
    OTHER = (
        "Sonstiges",
        pgettext_lazy(
            "TBit category",
            "other: letters, speeches, interviews & other writings",
        ),
    )
    ADAPTATIONS = (
        "Adaptionen",
        pgettext_lazy("TBit category", "adaptations"),
    )
    FRAGMENTS = "Fragmente", pgettext_lazy("TBit category", "fragments")


class LanguageCodes(models.TextChoices):
    """
    ISO 639 codes for languages.

    Covers all languages found in TBit data (see publications.json),
    which use ISO 639-1 codes, but may in future be extended to
    other languages, including ones which use 3-letter codes (in lieu
    of 2-letter codes).
    """

    ARABIC = "ar", _("Arabic")
    AZERBAIJANI = "az", _("Azerbaijani")
    BULGARIAN = "bg", _("Bulgarian")
    CATALAN = "ca", _("Catalan")
    CZECH = "cs", _("Czech")
    DANISH = "da", _("Danish")
    GERMAN = "de", _("German")
    GREEK = "el", _("Greek")
    ENGLISH = "en", _("English")
    SPANISH = "es", _("Spanish")
    ESTONIAN = "et", _("Estonian")
    BASQUE = "eu", _("Basque")
    PERSIAN = "fa", _("Persian")
    FINNISH = "fi", _("Finnish")
    FRENCH = "fr", _("French")
    GALICIAN = "gl", _("Galician")
    HEBREW = "he", _("Hebrew")
    CROATIAN = "hr", _("Croatian")
    HUNGARIAN = "hu", _("Hungarian")
    ICELANDIC = "is", _("Icelandic")
    ITALIAN = "it", _("Italian")
    JAPANESE = "ja", _("Japanese")
    GEORGIAN = "ka", _("Georgian")
    KOREAN = "ko", _("Korean")
    LITHUANIAN = "lt", _("Lithuanian")
    MACEDONIAN = "mk", _("Macedonian")
    DUTCH = "nl", _("Dutch")
    NORWEGIAN = "no", _("Norwegian")
    POLISH = "pl", _("Polish")
    PORTUGUESE = "pt", _("Portuguese")
    ROMANIAN = "ro", _("Romanian")
    RUSSIAN = "ru", _("Russian")
    SLOVAK = "sk", _("Slovak")
    SLOVENIAN = "sl", _("Slovenian")
    ALBANIAN = "sq", _("Albanian")
    SERBIAN = "sr", _("Serbian")
    SWEDISH = "sv", _("Swedish")
    TURKISH = "tr", _("Turkish")
    UKRAINIAN = "uk", _("Ukrainian")
    URDU = "ur", _("Urdu")
    VIETNAMESE = "vi", _("Vietnamese")
    CHINESE = "zh", _("Chinese")


class PortugueseVarietyCodes(models.TextChoices):
    """
    ISO 3166-1 alpha-2 codes for Portuguese language varieties.
    """

    BRAZIL = "BR", _("Brazil")
    PORTUGAL = "PT", _("Portugal")


class ChineseVarietyCodes(models.TextChoices):
    """
    ISO 15924 codes for Chinese script varieties.
    """

    SIMPLIFIED = "Hans", pgettext_lazy("Chinese script varieties", "Han simplified")
    TRADITIONAL = "Hant", pgettext_lazy("Chinese script varieties", "Han traditional")


class ExpressionType(models.TextChoices):
    """
    Differentiate between types of Expression.
    """

    WORK = "W", pgettext_lazy("expression type name", "work")
    TRANSLATION = "T", pgettext_lazy("expression type name", "translation")


class ImagePath(VersionMixin, GenericModel):
    """
    Container for a path to an image on the imageproxy server.
    """

    path = models.CharField(
        max_length=4096, verbose_name=_("path"), unique=True, null=False
    )
    comment = models.TextField(blank=True, default="", verbose_name=_("comment"))
    height = models.PositiveIntegerField(
        blank=True,
        default=1,
        help_text=_("unit: px"),
        verbose_name=_("height"),
    )
    width = models.PositiveIntegerField(
        blank=True,
        default=1,
        help_text=_("unit: px"),
        verbose_name=_("width"),
    )

    class Meta:
        verbose_name = _("image path")
        verbose_name_plural = _("image paths")

    def __str__(self):
        img_path = pathlib.Path(self.path)
        img_filename = img_path.name
        return img_filename


class BaseEntity(VersionMixin, Entity, AbstractEntity):
    """
    Base class for all entities.
    """

    class Meta:
        abstract = True
        ordering = ["id"]


def _get_combined_language_variety_choices():
    """
    Helper function to combine choices from classes for language variety codes.
    """
    combined = []
    for choice_class in [PortugueseVarietyCodes, ChineseVarietyCodes]:
        for member in choice_class:
            combined.append((member.value, member.label))
    return combined


class BaseRelation(VersionMixin, Relation):
    """
    Base class for all relations.
    """

    subj_model = None
    obj_model = None

    class Meta:
        abstract = True
        ordering = ["id"]


class TitlesMixin(models.Model):
    """
    Mixin for fields shared between work-like entities.
    """

    title = models.CharField(
        max_length=1024,
        blank=True,
        default="",
        verbose_name=_("title"),
    )

    subtitle = models.CharField(
        max_length=1024,
        blank=True,
        default="",
        verbose_name=_("subtitle"),
    )

    # for additional/supplemental information provided in/with titles, e.g.
    # data stored in rdau:P60493 elements, issue/volume identifiers etc.
    other_title_information = models.CharField(
        max_length=1024,
        blank=True,
        default="",
        verbose_name=_("other title information"),
    )

    class Meta:
        abstract = True
        ordering = ["title"]

    def __str__(self):
        return self.title


class LanguageMixin(models.Model):
    """
    Mixin for adding language information to entities based on
    (simplified version of) IETF BCP 47 standard for language tags.

    Allows to define language varieties.
    Available fields include "primary_language" for the IETF BCP 47
    primary language subtag (mandatory), based on ISO 639-1/3) and
    "language_variety", which combines (optional) region and script subtags
    which are based on ISO 3166-1 alpha-2 and ISO 15924, respectively.

    See: https://www.rfc-editor.org/info/bcp47/
         https://en.wikipedia.org/wiki/IETF_language_tag
    """

    # mapping of primary language codes to relevant language variety code choices
    LANGUAGE_VARIETIES_MAPPING = {
        "pt": PortugueseVarietyCodes,
        "zh": ChineseVarietyCodes,
    }

    primary_language = models.CharField(
        max_length=3,
        choices=LanguageCodes,
        blank=True,
        default="",
        verbose_name=_("language"),
    )

    language_variety = models.CharField(
        blank=True,
        default="",
        max_length=4,
        choices=_get_combined_language_variety_choices(),
        verbose_name=_("language variety"),
        help_text=_(
            "Regional variant, dialect or script type. "
            "Available options depend on the language selected."
        ),
    )

    class Meta:
        abstract = True


class Work(TitlesMixin, BaseEntity):
    """
    Distinct intellectual ideas conveyed in artistic and intellectual
    creations.

    A Work is the outcome of an intellectual process of one or more persons.
    It exists in a recognisable realisations the form of one or more
    Expressions (whether finished or partial).
    Examples: Agatha Christie’s "Murder on the Orient Express" [novel],
    Alfred Hitchcock's "Psycho" [movie], John Lennon and Paul McCartney's
    "I want to hold your hand" [song].

    Based on LRMoo class F1 Work:
    https://www.cidoc-crm.org/extensions/lrmoo/html/LRMoo_v1.0.html#F1
    """

    tbit_category = models.CharField(
        max_length=1024,
        choices=TBitCategories,
        blank=True,
        default="",
        verbose_name=_('"TB in translation" category'),
        help_text=_(
            'Used by "Thomas Bernhard in translation" to group works by '
            "genre and/or type."
        ),
    )

    class Meta(TitlesMixin.Meta):
        verbose_name = _("work")
        verbose_name_plural = _("works")

    import_definitions = {
        "https://d-nb.info/*|/.*.rdf": lambda x: load_uri_using_path(
            x, work.WorkFromGND
        ),
    }


class Expression(LanguageMixin, TitlesMixin, BaseEntity):
    """
    Intellectual or artistic realisations of Works in the form of identifiable
    immaterial objects.

    Expressions can be texts, poems, jokes, musical notations, images,
    multimedia objects etc. as well as combinations of such objects.
    Examples: the original English text by Agatha Christie for her novel
    "Murder on the Orient Express"; the German text of "Murder on the Orient
    Express" as translated by Elisabeth van Bebber and published with the
    title "Mord im Orientexpress".

    Based on LRMoo class F2 Expression:
    https://www.cidoc-crm.org/extensions/lrmoo/html/LRMoo_v1.0.html#F2
    """

    expression_type = models.CharField(
        max_length=1024,
        choices=ExpressionType,
        blank=False,
        default="",
        verbose_name=_("expression type"),
    )

    tbit_id = models.PositiveSmallIntegerField(
        blank=True,
        null=True,
        unique=True,
        verbose_name=_("TBit ID"),
        help_text=_('ID of "Thomas Bernhard in translation" translation'),
        validators=[MinValueValidator(0), MaxValueValidator(1434)],
    )

    class Meta(TitlesMixin.Meta):
        verbose_name = _("expression")
        verbose_name_plural = _("expressions")


class Manifestation(LanguageMixin, TitlesMixin, BaseEntity):
    """
    Products rendering one or more Expressions.

    Often the outcome of a publication process during which Expressions are
    prepared for public dissemination (with Manifestations typically
    incorporating one or more Expressions). Different publishing formats,
    e.g. hard-cover vs. paperback editions, equal distinct instances
    of Manifestations.
    Example: the publication "Murder on the Orient Express / Agatha Christie",
    published by Collins Crime Club in 1934.

    Based on LRMoo class F3 Manifestation:
    https://cidoc-crm.org//extensions/lrmoo/html/LRMoo_v1.0.html#F3
    """

    isbn = models.CharField(
        blank=True,
        default="",
        max_length=17,
        verbose_name="ISBN",
        help_text=_(
            "Use hyphens or spaces to separate the individual parts of the "
            "ISBN or enter it as one continuous sequence. Ex. 978-3-518-06505-1"
        ),
    )

    relevant_pages = models.CharField(
        blank=True,
        default="",
        max_length=255,
        verbose_name=_("relevant pages"),
        help_text=_(
            "Use semicolons to separate multiple pages or page ranges "
            "from one another. Ex. 7; 31-42; 185-210"
        ),
    )

    publication_date = FuzzyDateParserField(
        null=True,
        blank=True,
        verbose_name=_("publication date"),
        help_text=_(
            "Can be a full or partial date and also accepts (partial) date "
            "ranges to cover uncertain or unclear dates. A full date may be "
            "entered in DD.MM.YYYY or YYYY-MM-DD format, a partial date can "
            "be a full year YYYY or may otherwise be formatted MM.YYYY or "
            "YYYY-MM. "
            "Date ranges need to entered with keywords 'ab' ('from') and 'bis' "
            "('to') to mark their (exact or approximate) start and end dates. "
            "Ex. 1989. Ex. 1971-05. Ex. ab 1990-03-26 bis 1990-03-27."
        ),
    )

    tbit_shelfmark = models.CharField(
        blank=True,
        default="",
        max_length=50,
        verbose_name=_("TBit shelfmark"),
        help_text=_('Shelfmark of "Thomas Bernhard in translation" publication'),
    )

    class Meta(TitlesMixin.Meta):
        verbose_name = _("manifestation")
        verbose_name_plural = _("manifestations")


class Item(TitlesMixin, BaseEntity):
    """
    Physical objects which were produced by an industrial process
    involving a specific Manifestation.

    Items include printed books, sheet music, CDs, DVDs etc.
    All instances of an Item associated with a particular Manifestation
    are expected to be identical (leaving aside any defects resulting from
    accidents during the production process or subsequent alterations
    or degradations).
    Example: the bronze statue of Auguste Rodin's "The Thinker", cast at the
    Fonderie Alexis Rudier in 1904, held at the Musée Rodin in Paris, France,
    since 1922.

    Based on LRMoo class F5 Item:
    https://cidoc-crm.org//extensions/lrmoo/html/LRMoo_v1.0.html#F5
    """

    class Meta(TitlesMixin.Meta):
        verbose_name = _("item")
        verbose_name_plural = _("items")


class Person(BaseEntity, E21_Person):
    """
    Real persons who live or are assumed to have lived.

    Based on CIDOC CRM class E21 Person:
    https://www.cidoc-crm.org/html/cidoc_crm_v7.1.3.html#E21
    """

    tbit_pid = models.PositiveSmallIntegerField(
        blank=True,
        null=True,
        unique=True,
        verbose_name=_("TBit ID"),
        help_text=_('ID of "Thomas Bernhard in translation" translator'),
        validators=[MinValueValidator(0), MaxValueValidator(440)],
    )

    class Meta(E21_Person.Meta):
        pass

    def __str__(self):
        return self.full_name()

    def import_data(self, data):
        super().import_data(data)
        # sometimes, GND dates are incomplete, e.g. only the year is given
        # but our date fields expect YYYY-MM-DD formatted strings
        if dob := data.get("date_of_birth", []):
            if len(dob[0]) < 10 or len(dob[0]) > 10:
                del data["date_of_birth"]
        if dod := data.get("date_of_death", []):
            if len(dod[0]) < 10 or len(dod[0]) > 10:
                del data["date_of_death"]

    def full_name(self):
        """
        Combine a Person's forename and surname (where available) into
        their full name following the format "Forename Surname".

        :return: a Person's full name
        :rtype: str
        """
        full_name = ""
        surname = self.surname
        forename = self.forename

        if forename != "" and surname != "":
            full_name = f"{forename} {surname}"
        elif surname != "":
            full_name = surname
        elif forename != "":
            full_name = forename
        else:
            pass

        return full_name


class Place(BaseEntity, E53_Place):
    """
    Extents in the natural space where people live, in particular
    on the surface of the Earth.

    Usually determined by reference to the position of "immobile" objects
    such as buildings, cities, mountains, rivers etc. or identifiable by
    global coordinates or absolute reference systems.

    Based on CIDOC CRM class E53 Place:
    https://www.cidoc-crm.org/html/cidoc_crm_v7.1.3.html#E53
    """

    class Meta(E53_Place.Meta):
        pass


class Group(BaseEntity, E74_Group):
    """
    Any gatherings or organizations of human individuals or groups that act
    collectively or in a similar way.

    A gathering of people becomes an instance of Group when it exhibits
    organisational characteristics (e.g. ideas or beliefs held in common, or
    actions performed together).

    Based on CIDOC CRM class E74 Group:
    https://www.cidoc-crm.org/html/cidoc_crm_v7.1.3.html#E74
    """

    class Meta(E74_Group.Meta):
        pass


class Event(BaseEntity):
    """
    Processes and interactions of a material nature, in cultural, social or
    physical systems.

    Typical examples are meetings, births, deaths, actions of decision taking,
    making or inventing things, but also more complex and extended ones
    such as conferences, elections, building of a castle, or battles.

    Based on CIDOC CRM class E5 Event:
    https://cidoc-crm.org/html/cidoc_crm_v7.1.3.html#E5
    """

    label = models.CharField(
        blank=True,
        default="",
        max_length=4096,
        verbose_name=pgettext_lazy(
            "verbose_name for Event class field 'label'", "label"
        ),
    )

    event_type = models.CharField(
        max_length=1024,
        choices=EventTypes,
        blank=True,
        default="",
        verbose_name=_("event type"),
    )

    date_range = FuzzyDateParserField(
        blank=True,
        default="",
        verbose_name=_("date range"),
        help_text=_(
            'Input has to be formatted "ab YYYY-MM-DD bis YYYY-MM-DD" for '
            "from and to date, though either date is optional and dates may "
            "also remain incomplete. Ex. ab 1982-02 bis 1982-03"
        ),
    )

    class Meta:
        verbose_name = _("event")
        verbose_name_plural = _("events")
        ordering = ["label"]

    def __str__(self):
        return self.label

    import_definitions = {
        "https://d-nb.info/*|/.*.rdf": lambda x: load_uri_using_path(
            x, event.EventFromGND
        ),
    }


class Performance(BaseEntity):
    """
    Activities presenting or communicating Works directly or indirectly
    to an audience.

    Performances include theatre plays, musical works, choreographic works etc.
    They are always associated with a single Work, but may consist of other
    Performances as parts (e.g. a piano concerto with multiple movements)
    or cover a complete run of equivalent performances of the same work.
    They may be based on specific Expressions (e,g. translations), be created
    according to specific staging directions or be influenced by or include
    elements of other works.

    Example: the performance of Verdi's "La Traviata" at the Salzburg Festival
    in 2005, staged by Willy Decker, directed by Brian Large and featuring
    Anna Netrebko and Rolando Villazón.

    Based on LRMoo property F31 Performance:
    https://cidoc-crm.org//extensions/lrmoo/html/LRMoo_v1.0.html#F31
    """

    label = models.CharField(
        blank=True,
        default="",
        max_length=4096,
        verbose_name=pgettext_lazy(
            "verbose_name for Performance class field 'label'", "label"
        ),
    )

    date_range = FuzzyDateParserField(
        blank=True,
        default="",
        verbose_name=_("date range"),
        help_text=_(
            'Input has to be formatted "ab YYYY-MM-DD bis YYYY-MM-DD" for '
            "from and to date, though either date is optional and dates may "
            "also remain incomplete. Ex. ab 1982-02 bis 1982-03"
        ),
    )

    class Meta:
        verbose_name = _("performance")
        verbose_name_plural = _("performances")
        ordering = ["label"]

    def __str__(self):
        return self.label


class Poster(LanguageMixin, BaseEntity):
    """
    A physical object conveying information about an Event.

    Typically used for a print product affixed to a vertical surface
    which advertises an upcoming event which may be of interest to
    viewers/readers/the public.
    """

    title = models.CharField(
        blank=True,
        default="",
        max_length=4096,
        verbose_name=pgettext_lazy("verbose_name for Poster designation", "title"),
    )

    signature = models.CharField(
        blank=True,
        default="",
        max_length=20,
        verbose_name=_("signature"),
    )

    storage_location = models.CharField(
        blank=True,
        default="",
        max_length=1024,
        verbose_name=_("storage location"),
    )

    status = models.CharField(
        blank=True,
        default="",
        max_length=255,
        verbose_name=_("status"),
    )

    country = models.CharField(
        blank=True,
        default="",
        max_length=2,
        verbose_name=_("country"),
    )

    year = models.CharField(
        blank=True,
        default="",
        max_length=4,
        verbose_name=_("year"),
    )

    notes = models.TextField(
        blank=True,
        default="",
        max_length=1024,
        verbose_name=_("notes"),
    )

    height = models.IntegerField(
        blank=True,
        null=True,
        verbose_name=_("height"),
        help_text=_("unit: mm"),
    )

    width = models.IntegerField(
        blank=True,
        null=True,
        verbose_name=_("width"),
        help_text=_("unit: mm"),
    )

    quantity = models.PositiveSmallIntegerField(
        default=1,
        verbose_name=_("quantity"),
    )

    class Meta:
        verbose_name = _("poster")
        verbose_name_plural = _("posters")
        ordering = ["title"]

    def __str__(self):
        return self.title


class WorkIsRealisedInExpression(BaseRelation):
    """
    Work is realised in Expression.

    Property for the association between a Work and an Expression which
    conveys the Work.
    E.g. Agatha Christie's work "Murder on the Orient Express" is realised
    in the original text written by the author for the novel. The same work
    is also realised in the German translation by Elisabeth van Bebber as well
    as the narration of the English text by David Suchet.

    Based on LRMoo property R3 is realised in (realises):
    https://cidoc-crm.org//extensions/lrmoo/html/LRMoo_v1.0.html#R3
    """

    subj_model = Work
    obj_model = Expression

    @classmethod
    def name(cls) -> str:
        return "is realised in"

    @classmethod
    def reverse_name(cls) -> str:
        return "realises"


class ManifestationEmbodiesExpression(BaseRelation):
    """
    Manifestation embodies Expression.

    Property which associates a Manifestation with one or more Expressions
    which are rendered by the Manifestation.
    E.g. a novel N published by publisher P in year YYYY embodies the
    original text by author A. The German translation of the same novel, ND,
    published by publisher PD in a different year embodies the German
    translation by translator T.

    Based on LRMoo property R4 embodies (is embodied in):
    https://cidoc-crm.org//extensions/lrmoo/html/LRMoo_v1.0.html#R4
    """

    subj_model = Manifestation
    obj_model = Expression

    @classmethod
    def name(cls) -> str:
        return "embodies"

    @classmethod
    def reverse_name(cls) -> str:
        return "is embodied in"


class ItemExemplifiesManifestation(BaseRelation):
    """
    Item exemplifies Manifestation relation.

    Property which associate a Manifestation with an Item which is its
    exemplar.
    E.g. a particular book in a library with an inventory number
    exemplifies a certain publication (Manifestation) of a written work.

    Based on LRMoo property R7 exemplifies (is exemplified by):
    https://cidoc-crm.org//extensions/lrmoo/html/LRMoo_v1.0.html#R7
    """

    subj_model = Item
    obj_model = Manifestation

    @classmethod
    def name(cls) -> str:
        return "exemplifies"

    @classmethod
    def reverse_name(cls) -> str:
        return "is exemplified by"


class ItemHasKeeperGroup(BaseRelation):
    """
    Item "has keeper" Group relation.

    Property which associates an Item with a Group which acts as the item's
    custodian. E.g. a physical copy of a book which is stored at a particular
    library.

    Based on CIDOC CRM property P50 has current keeper (is current keeper of):
    https://cidoc-crm.org/html/cidoc_crm_v7.1.3.html#P50
    """

    subj_model = Item
    obj_model = Group

    @classmethod
    def name(cls) -> str:
        return "has keeper"

    @classmethod
    def reverse_name(cls) -> str:
        return "is keeper of"


class PersonIsAuthorOfWork(BaseRelation):
    """
    Person is author of Work relation.
    """

    subj_model = Person
    obj_model = Work

    @classmethod
    def name(cls) -> str:
        return "is author of"

    @classmethod
    def reverse_name(cls) -> str:
        return "has author"


class PersonIsTranslatorOfExpression(BaseRelation):
    """
    Person is translator of Expression relation.
    """

    subj_model = Person
    obj_model = Expression

    @classmethod
    def name(cls) -> str:
        return "is translator of"

    @classmethod
    def reverse_name(cls) -> str:
        return "has translator"


class GroupIsPublisherOfManifestation(BaseRelation):
    """
    Group is publisher of Manifestation relation.
    """

    subj_model = Group
    obj_model = Manifestation

    @classmethod
    def name(cls) -> str:
        return "is publisher of"

    @classmethod
    def reverse_name(cls) -> str:
        return "has publisher"


class EventWasMotivatedByWork(BaseRelation):
    """
    Event was motivated by Work relation.

    Describes Works regarded as reason for carrying out an Event.

    Based on CIDOC CRM property P17 was motivated by (motivated):
    https://cidoc-crm.org/html/cidoc_crm_v7.1.3.html#P17
    """

    subj_model = Event
    obj_model = Work

    @classmethod
    def name(cls) -> str:
        return "was motivated by"

    @classmethod
    def reverse_name(cls) -> str:
        return "motivated"


class EventHadParticipantPerson(BaseRelation):
    """
    Event had (not further specified) participant Person relation.

    Based on CIDOC CRM property P11 had participant (participated in):
    https://cidoc-crm.org/html/cidoc_crm_v7.1.3.html#P11
    """

    subj_model = Event
    obj_model = Person

    @classmethod
    def name(cls) -> str:
        return "had participant"

    @classmethod
    def reverse_name(cls) -> str:
        return "participated in"


class EventHadParticipantGroup(BaseRelation):
    """
    Event had (not further specified) participant Group relation.

    Group could be the host, an organizer, advertiser,...

    Based on CIDOC CRM property P11 had participant (participated in):
    https://cidoc-crm.org/html/cidoc_crm_v7.1.3.html#P11
    """

    subj_model = Event
    obj_model = Group

    @classmethod
    def name(cls) -> str:
        return "had participant"

    @classmethod
    def reverse_name(cls) -> str:
        return "participated in"


class PerformancePerformedWork(BaseRelation):
    """
    Performance performed Work relation.

    Based on LRMoo property R80 performed (is performed in):
    https://cidoc-crm.org//extensions/lrmoo/html/LRMoo_v1.0.html#R80
    """

    subj_model = Performance
    obj_model = Work

    @classmethod
    def name(cls) -> str:
        return "performed"

    @classmethod
    def reverse_name(cls) -> str:
        return "is performed in"


class PerformanceHadDirectorPerson(BaseRelation):
    """
    Performance had director Person relation.

    Modelled after CIDOC CRM property P11 had participant.
    """

    subj_model = Performance
    obj_model = Person

    @classmethod
    def name(cls) -> str:
        return "had director"

    @classmethod
    def reverse_name(cls) -> str:
        return "directed"


class PerformanceHadParticipantPerson(BaseRelation):
    """
    Performance had (not further specified) participant Person relation.

    Based on CIDOC CRM property P11 had participant (participated in):
    https://cidoc-crm.org/html/cidoc_crm_v7.1.3.html#P11
    """

    subj_model = Performance
    obj_model = Person

    @classmethod
    def name(cls) -> str:
        return "had participant"

    @classmethod
    def reverse_name(cls) -> str:
        return "participated in"


class PerformanceHadParticipantGroup(BaseRelation):
    """
    Performance had (not further specified) participant Group relation.

    Group could be the host, an organizer, advertiser,...

    Based on CIDOC CRM property P11 had participant (participated in):
    https://cidoc-crm.org/html/cidoc_crm_v7.1.3.html#P11
    """

    subj_model = Performance
    obj_model = Group

    @classmethod
    def name(cls) -> str:
        return "had participant"

    @classmethod
    def reverse_name(cls) -> str:
        return "participated in"


class PosterPromotedEvent(BaseRelation):
    """
    Poster promoted (advertised, announced,...) Event relation.
    """

    subj_model = Poster
    obj_model = Event

    @classmethod
    def name(cls) -> str:
        return "promoted"

    @classmethod
    def reverse_name(cls) -> str:
        return "was promoted by"


class PosterPromotedPerformance(BaseRelation):
    """
    Poster promoted (advertised, announced,...) Performance relation.
    """

    subj_model = Poster
    obj_model = Performance

    @classmethod
    def name(cls) -> str:
        return "promoted"

    @classmethod
    def reverse_name(cls) -> str:
        return "was promoted by"
