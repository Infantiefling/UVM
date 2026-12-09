"""Трансляция ассемблера УВМ в промежуточное представление."""

import argparse
import re
from pathlib import Path

if __package__:
    from . import instruction_set as isa
else:
    import instruction_set as isa


COMMANDS = (
    (re.compile(r"push\s*\(\s*(-?[0-9]+)\s*\)"),
     isa.PUSH_CONST, isa.MAX_CONSTANT),
    (re.compile(r"push\s*\(\s*mem\s*\[\s*pop\s*\(\s*\)\s*\]\s*\)"),
     isa.READ_MEMORY, None),
    (re.compile(r"mem\s*\[\s*(-?[0-9]+)\s*\]\s*=\s*pop\s*\(\s*\)"),
     isa.WRITE_MEMORY, isa.MAX_ADDRESS),
    (re.compile(
        r"mem\s*\[\s*pop\s*\(\s*\)\s*\]\s*=\s*"
        r"mem\s*\[\s*pop\s*\(\s*\)\s*\+\s*(-?[0-9]+)\s*\]\s*"
        r"\^\s*pop\s*\(\s*\)"
    ), isa.XOR, isa.MAX_OFFSET),
)


def parse_operand(literal, maximum):
    """Разобрать десятичное значение поля B и проверить диапазон."""
    value = int(literal)
    if isa.MIN_OPERAND <= value <= maximum:
        return value
    raise ValueError(
        f"поле B должно быть в диапазоне {isa.MIN_OPERAND}–{maximum}"
    )


def parse_instruction(line):
    """Преобразовать одну команду в словарь полей УВМ."""
    for pattern, opcode, maximum in COMMANDS:
        match = pattern.fullmatch(line)
        if match is None:
            continue
        if maximum is None:
            return {"A": opcode}
        return {"A": opcode, "B": parse_operand(match[1], maximum)}
    raise ValueError("некорректная команда")


def assemble(source):
    """Преобразовать текст программы в список команд в исходном порядке."""
    program = []
    for line_number, raw_line in enumerate(source.splitlines(), start=1):
        line = raw_line.partition("#")[0].strip()
        if not line:
            continue
        try:
            program.append(parse_instruction(line))
        except ValueError as error:
            raise ValueError(f"Строка {line_number}: {error}") from error
    return program


def main():
    """Прочитать программу и вывести поля команд в режиме тестирования."""
    parser = argparse.ArgumentParser(description="Ассемблер УВМ, вариант №25.")
    parser.add_argument("--input", required=True, type=Path,
                        help="путь к исходной программе")
    parser.add_argument("--output", required=True, type=Path,
                        help="путь к двоичному файлу для следующего этапа")
    parser.add_argument("--test", action="store_true",
                        help="вывести промежуточное представление")
    args = parser.parse_args()

    try:
        program = assemble(args.input.read_text(encoding="utf-8-sig"))
    except (OSError, ValueError) as error:
        parser.error(str(error))

    if args.test:
        for instruction in program:
            fields = ", ".join(
                f"{name}={value}" for name, value in instruction.items()
            )
            print(fields)


if __name__ == "__main__":
    main()
