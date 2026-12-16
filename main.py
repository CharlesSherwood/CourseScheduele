"""Console menu for the Course Schedule System.

Run with:  python main.py          (loads courses.csv next to this file)
           python main.py other.csv
"""

import sys
from pathlib import Path

from schedule import Schedule
from schedule_item import ScheduleItem

MENU = """
COURSE SCHEDULE SYSTEM
1. Display the full schedule
2. Find a course section by full key
3. Search by any combination of key fields
4. Search by instructor surname
5. Search by key fields AND instructor surname
0. Exit"""


def show_items(items):
    """Print a header, aligned rows, and a result count."""
    if not items:
        print("No matching courses found.")
        return
    print(ScheduleItem.header_row())
    print("-" * 70)
    for item in items:
        print(item.format_row())
    print(f"\nTotal results: {len(items)}")


def ask(label):
    """Prompt for one value; blank is allowed."""
    return input(f"{label}: ").strip()


def run_search(schedule, use_key, use_surname):
    """Gather criteria, search, and display; report blank searches."""
    subject = catalog = section = surname = ""
    if use_key:
        print("Leave a field blank to ignore it.")
        subject = ask("Subject (e.g. BIO)")
        catalog = ask("Catalog (e.g. 141)")
        section = ask("Section (e.g. D01)")
    if use_surname:
        surname = ask("Instructor surname")
    try:
        show_items(schedule.search(subject, catalog, section, surname))
    except ValueError as error:
        print(error)


def run_full_key_lookup(schedule):
    """Menu option 2: all three key parts are required."""
    subject = ask("Subject (e.g. BIO)")
    catalog = ask("Catalog (e.g. 141)")
    section = ask("Section (e.g. D01)")
    if not (subject and catalog and section):
        print("Subject, catalog and section are all required for this lookup.")
        return
    item = schedule.get_section(subject, catalog, section)
    show_items([item] if item else [])


def run_menu(schedule):
    """Show the menu until the user chooses 0."""
    while True:
        print(MENU)
        choice = input("Enter your choice: ").strip()
        if choice == "1":
            show_items(schedule.get_all())
        elif choice == "2":
            run_full_key_lookup(schedule)
        elif choice == "3":
            run_search(schedule, use_key=True, use_surname=False)
        elif choice == "4":
            run_search(schedule, use_key=False, use_surname=True)
        elif choice == "5":
            run_search(schedule, use_key=True, use_surname=True)
        elif choice == "0":
            print("Goodbye.")
            return
        else:
            print(f"'{choice}' is not a valid choice. Enter 0-5.")


def main():
    """Load the CSV and start the menu."""
    if len(sys.argv) > 1:
        path = Path(sys.argv[1])
    else:
        path = Path(__file__).resolve().parent / "courses.csv"

    schedule = Schedule()
    try:
        count = schedule.load_csv(path)
    except FileNotFoundError:
        print(f"Could not find the schedule file: {path}")
        print("Place courses.csv next to main.py or pass a file path.")
        return
    except ValueError as error:
        print(f"Could not read the schedule file: {error}")
        return

    print(f"Loaded {count} course sections from {path.name}.")
    for warning in schedule.warnings:
        print(f"WARNING: {warning}")
    run_menu(schedule)


if __name__ == "__main__":
    main()
