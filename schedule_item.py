"""ScheduleItem: one course section from the schedule file."""

from dataclasses import dataclass


@dataclass
class ScheduleItem:
    """One course section.

    Attributes:
        subject: Subject code, e.g. "BIO".
        catalog: Catalog number kept as text, e.g. "141".
        section: Section code, e.g. "D01" or "D01L".
        component: Component, e.g. "DED", "LAB", "LEC".
        session: Session, e.g. "8W1" or "DYN".
        units: Credit units.
        tot_enrl: Total enrolled students.
        cap_enrl: Enrollment capacity.
        instructor: Instructor as "Surname,Given name(s)".
    """

    subject: str
    catalog: str
    section: str
    component: str
    session: str
    units: int
    tot_enrl: int
    cap_enrl: int
    instructor: str

    def get_key(self):
        """Return the normalized (subject, catalog, section) key tuple.

        Subject and section are stripped and upper-cased. Catalog is only
        stripped and stays a string. Original field values are unchanged.
        """
        return (
            self.subject.strip().upper(),
            self.catalog.strip(),
            self.section.strip().upper(),
        )

    def instructor_surname(self):
        """Return the normalized surname (text before the first comma)."""
        return self.instructor.split(",", 1)[0].strip().casefold()

    @staticmethod
    def header_row():
        """Return the column header line matching format_row()."""
        return (
            f"{'Subject':<8}{'Catalog':<9}{'Section':<9}{'Comp':<6}"
            f"{'Session':<9}{'Units':>5}  {'Enrl/Cap':<9}Instructor"
        )

    def format_row(self):
        """Return this section as one aligned line of text."""
        enrollment = f"{self.tot_enrl}/{self.cap_enrl}"
        return (
            f"{self.subject:<8}{self.catalog:<9}{self.section:<9}"
            f"{self.component:<6}{self.session:<9}{self.units:>5}  "
            f"{enrollment:<9}{self.instructor}"
        )
