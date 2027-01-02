#!/usr/bin/env python3
"""Generate the tables in README.md from filters.toml.

Usage: generate.py [--check]
"""

import re
import sys
import tomllib
from itertools import product
from pathlib import Path

ROOT = Path(__file__).resolve().parent
TAG_SECTIONS = ("objective", "status", "action", "keeper")
BUILT_IN_TAGS = {"remote trade"}

# Every search term used here. Add to this when a filter needs a new one.
KEYWORDS = {
    "@special", "adventureeffect", "background", "costume", "evolvenew",
    "favorite", "gigantamax", "legendary", "lucky", "mythical", "shadow",
    "shiny", "ultra beasts", "xl", "xxl",
}
PATTERN = re.compile(
    r"[0-4]\*"                             # appraisal stars
    r"|[0-4](attack|defense|hp)"           # single IVs
    r"|(cp|count|buddy|mega)\d*(-\d*)?"    # numbers and ranges
    r"|\d{1,4}"                            # Pokédex number
)


class FilterError(Exception):
    pass


def fill_lists(search, lists):
    """Replace {name} with the Pokédex numbers of that list, and !{name} with
    none of them."""

    def numbers(match):
        negated, name = match.groups()
        if name not in lists:
            raise FilterError(f"unknown list {match[0]}")
        if negated:
            return "&".join(f"!{number}" for number in lists[name])
        return ",".join(lists[name])

    return re.sub(r"(!?)\{(\w+)\}", numbers, search)


def check_term(term, tags):
    name = term.removeprefix("!").lower()
    if name.startswith("#"):
        if name != "#" and name[1:] not in tags:
            raise FilterError(f"unknown tag {term!r}")
    elif term.startswith("!") and re.fullmatch(r"[0-4](attack|defense|hp)", name):
        raise FilterError(f"the game does not support {term!r}, list the other values")
    elif name not in KEYWORDS and not PATTERN.fullmatch(name):
        raise FilterError(f"unknown search term {term!r}")


def expand(search, tags):
    """Rewrite a search string without brackets.

    The result is a list of clauses: AND between clauses, OR inside them. That
    is the only shape the game understands.
    """
    tokens = re.findall(r"[&,()]|[^&,()]+", search)

    def parse_and():
        clauses = parse_or()
        while tokens and tokens[0] == "&":
            tokens.pop(0)
            clauses = clauses + parse_or()
        return clauses

    def parse_or():
        options = [parse_term()]
        while tokens and tokens[0] == ",":
            tokens.pop(0)
            options.append(parse_term())
        # (a&b),c is the same as (a,c)&(b,c)
        return [
            list(dict.fromkeys(term for clause in combination for term in clause))
            for combination in product(*options)
        ]

    def parse_term():
        token = tokens.pop(0) if tokens else "end of string"
        if token == "(":
            clauses = parse_and()
            if not tokens or tokens.pop(0) != ")":
                raise FilterError("missing closing bracket")
            return clauses
        check_term(token, tags)
        return [[token]]

    clauses = parse_and()
    if tokens:
        raise FilterError(f"unexpected {tokens[0]!r}")
    for clause in clauses:
        if sum(term.startswith("!") for term in clause) > 1:
            raise FilterError(f'the game misreads several "!" in one OR: {",".join(clause)}')
    return "&".join(",".join(clause) for clause in clauses).lower()


def table(header, rows):
    widths = [max(map(len, column)) for column in zip(header, *rows)]

    def line(cells):
        return "| " + " | ".join(c.ljust(w) for c, w in zip(cells, widths)) + " |"

    divider = "|" + "|".join(":" + "-" * (w + 1) for w in widths) + "|"
    return "\n".join([line(header), divider, *map(line, rows)])


def render(data):
    """Return the table for each section."""
    lists = data["lists"]
    tags = BUILT_IN_TAGS | {t["name"].lower() for s in TAG_SECTIONS for t in data[s]}
    tables = {}

    for section in (*TAG_SECTIONS, "inbox", "mistagged"):
        rows = []
        for entry in data[section]:
            name, search = entry["name"], entry.get("search", "")
            try:
                if "|" in search + entry["description"]:
                    raise FilterError('"|" would break the table')
                filled = fill_lists(search, lists)
                expanded = expand(filled, tags) if filled else ""
            except FilterError as error:
                raise FilterError(f"{name}: {error}") from None

            row = [f"**{name}**", entry["description"]]
            if section == "inbox":
                same = "(" not in filled
                row += [f"`{filled}`", "Same as compact" if same else f"`{expanded}`"]
            else:
                if "(" in filled:
                    raise FilterError(f"{name}: brackets only work in [[inbox]]")
                row.append(f"`{filled}`" if filled else "")
            rows.append(row)

        if section == "inbox":
            header = ["Name", "Description", "Compact Search String",
                      "Expanded Search String (Usable in Pokémon GO)"]
        else:
            header = ["Check" if section == "mistagged" else "Tag",
                      "Description", "Search String"]
        tables[section] = table(header, rows)
    return tables


def update(readme, tables):
    for section, content in tables.items():
        pattern = rf"(<!-- BEGIN {section} .*?-->\n).*?(<!-- END {section} -->)"
        readme, count = re.subn(
            pattern, lambda m: f"{m[1]}\n{content}\n\n{m[2]}", readme, flags=re.DOTALL
        )
        if count != 1:
            raise FilterError(f"README.md needs exactly one {section} table")
    return readme


def main():
    path = ROOT / "README.md"
    current = path.read_text(encoding="utf-8")
    try:
        data = tomllib.loads((ROOT / "filters.toml").read_text(encoding="utf-8"))
        updated = update(current, render(data))
    except (FilterError, tomllib.TOMLDecodeError) as error:
        sys.exit(f"filters.toml: {error}")

    if "--check" in sys.argv[1:]:
        if updated != current:
            sys.exit("README.md is out of date, run: python3 generate.py")
    else:
        path.write_text(updated, encoding="utf-8")


if __name__ == "__main__":
    main()
