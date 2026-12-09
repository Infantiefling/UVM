"""Проверки ассемблера УВМ для варианта №25."""

import unittest
from pathlib import Path

from src.assembler import assemble


SPECIFICATION = Path(__file__).with_name("specification.asm")


class AssemblerTests(unittest.TestCase):
    """Проверки трансляции программы и ошибок входных данных."""

    def test_specification(self):
        """Проверить все пары полей и значений из методички."""
        source = SPECIFICATION.read_text(encoding="utf-8")
        self.assertEqual(assemble(source), [
            {"A": 184, "B": 162},
            {"A": 31},
            {"A": 180, "B": 575},
            {"A": 153, "B": 148},
        ])

    def test_boundaries(self):
        """Проверить обе границы каждого поля B."""
        cases = (
            ("push({})", 184, 511),
            ("mem[{}] = pop()", 180, 2047),
            ("mem[pop()] = mem[pop() + {}] ^ pop()", 153, 255),
        )
        for command, opcode, maximum in cases:
            for value in (0, maximum):
                with self.subTest(command=command, value=value):
                    self.assertEqual(assemble(command.format(value)), [
                        {"A": opcode, "B": value},
                    ])

    def test_out_of_range(self):
        """Проверить выход за нижнюю и верхнюю границы с номером строки."""
        cases = (
            ("push({})", 512),
            ("mem[{}] = pop()", 2048),
            ("mem[pop()] = mem[pop() + {}] ^ pop()", 256),
        )
        for command, above_maximum in cases:
            for value in (-1, above_maximum):
                with self.subTest(command=command, value=value):
                    source = "# комментарий\n\n" + command.format(value)
                    with self.assertRaisesRegex(ValueError, "Строка 3: поле B"):
                        assemble(source)

    def test_invalid_syntax(self):
        """Проверить ошибки в имени команды, операнде и конце строки."""
        for line in ("pull(1)", "push(foo)", "push(1) push(2)"):
            with self.subTest(line=line):
                with self.assertRaisesRegex(ValueError, "Строка 2:"):
                    assemble(f"push(1)\n{line}")

    def test_whitespace_and_comments(self):
        """Проверить пропуск пустых строк и комментариев."""
        source = "\n # пример\n\tpush ( 007 ) # константа\n\n"
        source += " push ( mem [ pop ( ) ] ) \t\n"
        self.assertEqual(assemble(source), [{"A": 184, "B": 7}, {"A": 31}])
        self.assertEqual(assemble("\n# комментарий\n"), [])
