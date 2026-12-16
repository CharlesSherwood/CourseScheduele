"""Schedule: dictionary-backed collection of ScheduleItem objects."""

import csv

from schedule_item import ScheduleItem

REQUIRED_COLUMNS = [
    "Subject", "Catalog", "Section", "Component", "Session",
    "Units", "TotEnrl", "CapEnrl", "Instructor",
]


class Schedule:
    """Stores sections in a dict keyed by (subject, catalog, section).

    Each normalized key maps to exactly one ScheduleItem. A repeated key in
    the input is a data-quality problem (not a hash collision): the later
    record is skipped and a warning is recorded.
    """

    def __init__(self):
        self._entries = {}
        self.warnings = []

    def __len__(self):
        return len(self._entries)

    def add_entry(self, item):
        """Store item under its key unless that key already exists.

        Returns:
            True if stored, False if skipped as a duplicate (a warning
            is added to self.warnings; the existing record is kept).
        """
        key = item.get_key()
        if key in self._entries:
            self.warnings.append(
                f"Duplicate key {key} skipped; the first record was kept."
            )
            return False
        self._entries[key] = item
        return True

    def load_csv(self, path):
        """Load sections from a CSV file.

        Malformed rows (blank key field or non-integer Units/TotEnrl/
        CapEnrl) are SKIPPED and reported in self.warnings with their
        line number; loading continues. Nothing is lost silently.

        Returns:
            The number of sections stored by this call.

        Raises:
            FileNotFoundError: If path does not exist.
            ValueError: If a required column is missing from the header.
        """
        loaded = 0
        with open(path, newline="", encoding="utf-8-sig") as file:
            reader = csv.DictReader(file)
            missing = [c for c in REQUIRED_COLUMNS if c not in (reader.fieldnames or [])]
            if missing:
                raise ValueError(f"CSV is missing required column(s): {', '.join(missing)}")

            for row in reader:
                line = reader.line_num
                try:
                    item = self._row_to_item(row)
                except ValueError as error:
                    self.warnings.append(f"Line {line} skipped: {error}")
                    continue
                if self.add_entry(item):
                    loaded += 1
                else:
                    self.warnings[-1] = f"Line {line}: {self.warnings[-1]}"
        return loaded

    @staticmethod
    def _row_to_item(row):
        """Convert one DictReader row to a ScheduleItem or raise ValueError."""
        for column in ("Subject", "Catalog", "Section"):
            if not (row.get(column) or "").strip():
                raise ValueError(f"blank {column}")
        try:
            units = int(row["Units"])
            tot_enrl = int(row["TotEnrl"])
            cap_enrl = int(row["CapEnrl"])
        except (TypeError, ValueError):
            raise ValueError("Units, TotEnrl and CapEnrl must be whole numbers")
        return ScheduleItem(
            subject=row["Subject"].strip(),
            catalog=row["Catalog"].strip(),
            section=row["Section"].strip(),
            component=(row["Component"] or "").strip(),
            session=(row["Session"] or "").strip(),
            units=units,
            tot_enrl=tot_enrl,
            cap_enrl=cap_enrl,
            instructor=(row["Instructor"] or "").strip(),
        )

    def get_section(self, subject, catalog, section):
        """Return the item for a complete key, or None. Average O(1)."""
        key = (subject.strip().upper(), catalog.strip(), section.strip().upper())
        return self._entries.get(key)

    def search(self, subject="", catalog="", section="", surname=""):
        """Return matching sections, sorted. Blank criteria are ignored.

        All supplied criteria must match (logical AND) by equality, not
        prefix. Subject, section and surname are case-insensitive.
        A complete key uses the dictionary; anything else scans all
        entries, which is O(N).

        Raises:
            ValueError: If every criterion is blank.
        """
        subject = subject.strip().upper()
        catalog = catalog.strip()
        section = section.strip().upper()
        surname = surname.strip().casefold()

        if not (subject or catalog or section or surname):
            raise ValueError("Enter at least one search criterion.")

        if subject and catalog and section:
            item = self._entries.get((subject, catalog, section))
            candidates = [item] if item else []
        else:
            candidates = list(self._entries.values())

        matches = []
        for item in candidates:
            key_subject, key_catalog, key_section = item.get_key()
            if subject and key_subject != subject:
                continue
            if catalog and key_catalog != catalog:
                continue
            if section and key_section != section:
                continue
            if surname and item.instructor_surname() != surname:
                continue
            matches.append(item)
        return self._sorted(matches)

    def get_all(self):
        """Return every section sorted by subject, catalog, section, instructor."""
        return self._sorted(self._entries.values())

    @staticmethod
    def _sorted(items):
        """Sort items; numeric catalogs sort by value (60 before 101)."""
        def sort_key(item):
            subject, catalog, section = item.get_key()
            catalog_key = (0, int(catalog), "") if catalog.isdigit() else (1, 0, catalog)
            return (subject, catalog_key, section, item.instructor.casefold())
        return sorted(items, key=sort_key)
