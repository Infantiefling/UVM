"""Проверки ассемблера УВМ для варианта №25."""

import subprocess
import sys
import unittest
from pathlib import Path
from tempfile import TemporaryDirectory

from src.assembler import assemble, encode


SPECIFICATION = Path(__file__).with_name("specification.asm")
SPECIFICATION_CODE = bytes.fromhex("B8 A2 00 1F 00 00 B4 3F 02 99 94 00")


class AssemblerTests(unittest.TestCase):
    """Проверки трансляции, машинного кода и ошибок входных данных."""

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

    def test_encode_specification(self):
        """Сравнить байты всех четырёх команд с методичкой."""
        source = SPECIFICATION.read_text(encoding="utf-8")
        self.assertEqual(encode(assemble(source)), SPECIFICATION_CODE)

    def test_encode_maximum_operands(self):
        """Проверить кодирование максимальных значений полей B."""
        source = "push(511)\nmem[2047] = pop()\n"
        source += "mem[pop()] = mem[pop() + 255] ^ pop()\n"
        expected = bytes.fromhex("B8 FF 01 B4 FF 07 99 FF 00")
        self.assertEqual(encode(assemble(source)), expected)

    def test_cli_writes_binary(self):
        """Проверить файл, размер и вывод CLI в обоих режимах."""
        root = SPECIFICATION.resolve().parent.parent
        script = root / "src" / "assembler.py"
        size_message = "Размер двоичного файла: 12 байт\n"
        hex_output = (
            "0xB8, 0xA2, 0x00\n"
            "0x1F, 0x00, 0x00\n"
            "0xB4, 0x3F, 0x02\n"
            "0x99, 0x94, 0x00\n"
        )
        modes = (([], size_message), (["--test"], hex_output + size_message))
        for flags, expected in modes:
            with self.subTest(flags=flags), TemporaryDirectory(dir=root) as tmp:
                output = Path(tmp) / "program.bin"
                args = [
                    sys.executable, "-B", "-X", "utf8", str(script),
                    "--input", str(SPECIFICATION), "--output", str(output),
                ]
                result = subprocess.run(
                    args + flags, check=True, capture_output=True,
                    encoding="utf-8",
                )
                self.assertEqual(output.read_bytes(), SPECIFICATION_CODE)
                self.assertEqual(output.stat().st_size, len(SPECIFICATION_CODE))
                self.assertEqual(result.stdout, expected)
