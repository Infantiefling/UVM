"""Проверки интерпретатора УВМ для варианта №25."""

import json
import subprocess
import sys
import unittest
from pathlib import Path
from tempfile import TemporaryDirectory

from src import instruction_set as isa
from src.assembler import assemble, encode
from src.interpreter import decode, execute, interpret, memory_dump


COPY_ARRAY = Path(__file__).with_name("copy_array.asm")


class InterpreterTests(unittest.TestCase):
    """Проверки декодирования, исполнения и дампа УВМ."""

    def test_decode_specification(self):
        """Декодировать четыре байтовые последовательности из методички."""
        cases = (
            ("B8 A2 00", {"A": 184, "B": 162}),
            ("1F 00 00", {"A": 31}),
            ("B4 3F 02", {"A": 180, "B": 575}),
            ("99 94 00", {"A": 153, "B": 148}),
        )
        for hex_code, expected in cases:
            with self.subTest(command=hex_code):
                word = int.from_bytes(bytes.fromhex(hex_code), "little")
                self.assertEqual(decode(word), expected)

    def test_base_commands(self):
        """Выполнить загрузку, чтение ячейки команды и запись данных."""
        source = "push(0)\npush(mem[pop()])\nmem[2047] = pop()"
        memory = interpret(encode(assemble(source)))

        self.assertEqual(len(memory), 2048)
        self.assertEqual(memory[2047], 184)
        self.assertEqual(memory[2046], 0)

    def test_copy_array(self):
        """Скопировать массив и проверить сохранность исходных значений."""
        code = encode(assemble(COPY_ARRAY.read_text(encoding="utf-8")))
        memory = interpret(code)

        self.assertEqual(memory[100:103], [10, 20, 30])
        self.assertEqual(memory[200:203], [10, 20, 30])

    def test_fetch_from_shared_memory(self):
        """Исполнить команду, которую программа переписала в общей памяти."""
        source = "push(184)\nmem[3] = pop()\npush(99)\npush(1)\n"
        source += "mem[100] = pop()\nmem[101] = pop()"
        memory = interpret(encode(assemble(source)))

        self.assertEqual(memory[3], 184)
        self.assertEqual(memory[100:102], [0, 99])

    def test_invalid_binary(self):
        """Отклонить неполный код, переполнение памяти и неизвестный код."""
        cases = (
            (b"\x1F", "размер программы не кратен"),
            (bytes((isa.MEMORY_SIZE + 1) * isa.INSTRUCTION_SIZE),
             "программа не помещается"),
            (bytes(isa.INSTRUCTION_SIZE), "неизвестный код операции"),
        )
        for code, message in cases:
            with self.subTest(error=message):
                with self.assertRaisesRegex(ValueError, message):
                    interpret(code)

    def test_execution_errors(self):
        """Отклонить нехватку стека и неверный адрес памяти."""
        cases = (
            ("push(mem[pop()])", "недостаточно элементов"),
            ("mem[100] = pop()", "недостаточно элементов"),
            ("push(3)\npush(mem[pop()])\npush(mem[pop()])\npush(511)",
             "недопустимый адрес памяти"),
        )
        for source, message in cases:
            with self.subTest(source=source):
                with self.assertRaisesRegex(ValueError, message):
                    interpret(encode(assemble(source)))

        with self.assertRaisesRegex(ValueError, "недопустимый адрес памяти -1"):
            execute({"A": isa.READ_MEMORY}, [0] * isa.MEMORY_SIZE, [-1])

    def test_xor_with_offset(self):
        """Исполнить программу XOR со смещением и сверить обе ячейки."""
        source = COPY_ARRAY.with_name("xor.asm").read_text(encoding="utf-8")
        memory = interpret(encode(assemble(source)))

        self.assertEqual(memory[200], 6)
        self.assertEqual(memory[101], 12)

    def test_xor_with_zero_offset(self):
        """Проверить порядок снятия элементов при нулевом смещении."""
        memory = [0] * isa.MEMORY_SIZE
        memory[2047] = 11
        stack = [99, 0, 3, 2047]

        execute({"A": isa.XOR, "B": 0}, memory, stack)

        self.assertEqual(memory[0], 8)
        self.assertEqual(memory[2047], 11)
        self.assertEqual(stack, [99])

    def test_xor_stack_underflow(self):
        """Проверить, что короткий стек отклоняется до извлечения."""
        memory = [0] * isa.MEMORY_SIZE
        for values in ([], [200], [200, 10]):
            with self.subTest(values=values):
                stack = values.copy()
                with self.assertRaisesRegex(ValueError, "недостаточно"):
                    execute({"A": isa.XOR, "B": 1}, memory, stack)
                self.assertEqual(stack, values)

    def test_xor_invalid_addresses(self):
        """Отклонить выход за нижнюю и верхнюю границы для обоих адресов."""
        memory = [0] * isa.MEMORY_SIZE
        cases = (
            (200, -2, -1),
            (200, isa.MAX_ADDRESS, isa.MEMORY_SIZE),
            (-1, 100, -1),
            (isa.MEMORY_SIZE, 100, isa.MEMORY_SIZE),
        )
        for destination, base, invalid in cases:
            with self.subTest(destination=destination, base=base):
                message = f"недопустимый адрес памяти {invalid}$"
                with self.assertRaisesRegex(ValueError, message):
                    execute({"A": isa.XOR, "B": 1}, memory,
                            [destination, 10, base])

    def test_invalid_dump_range(self):
        """Отклонить обратный диапазон и адреса за границами памяти."""
        memory = [0] * isa.MEMORY_SIZE
        for start, end in ((2, 1), (-1, 0), (2047, 2048)):
            with self.subTest(start=start, end=end):
                with self.assertRaisesRegex(ValueError, "диапазон дампа"):
                    memory_dump(memory, start, end)

    def test_cli_dump(self):
        """Проверить запись JSON с включительными границами и нулями."""
        root = COPY_ARRAY.resolve().parent.parent
        script = root / "src" / "interpreter.py"
        code = encode(assemble(COPY_ARRAY.read_text(encoding="utf-8")))
        with TemporaryDirectory(dir=root) as tmp:
            program = Path(tmp) / "copy_array.bin"
            output = Path(tmp) / "dump.json"
            program.write_bytes(code)
            subprocess.run(
                [
                    sys.executable, "-B", str(script),
                    "--input", str(program), "--output", str(output),
                    "--range", "199", "203",
                ],
                check=True, capture_output=True,
            )
            dump = json.loads(output.read_text(encoding="utf-8"))

        self.assertEqual(dump, {
            "199": 0, "200": 10, "201": 20, "202": 30, "203": 0,
        })

    def check_vector_xor(self, example, vector):
        """Сверить исходный вектор и JSON-дамп результата."""
        source = COPY_ARRAY.with_name(f"vector_xor_{example}.asm").resolve()
        src = source.parent.parent / "src"
        python = [sys.executable, "-B"]
        expected = {
            str(address): value ^ 142
            for address, value in enumerate(vector, start=200)
        }

        with TemporaryDirectory(dir=src.parent) as tmp:
            program = Path(tmp) / "vector.bin"
            output = Path(tmp) / "dump.json"
            subprocess.run(
                python + [
                    str(src / "assembler.py"), "--input", str(source),
                    "--output", str(program),
                ],
                check=True, capture_output=True,
            )
            memory = interpret(program.read_bytes())
            self.assertEqual(memory[100:109], vector)

            subprocess.run(
                python + [
                    str(src / "interpreter.py"), "--input", str(program),
                    "--output", str(output), "--range", "200", "208",
                ],
                check=True, capture_output=True,
            )
            self.assertEqual(
                json.loads(output.read_text(encoding="utf-8")), expected
            )

    def test_vector_xor_1(self):
        """Проверить XOR для последовательности от 1 до 9."""
        self.check_vector_xor(1, [1, 2, 3, 4, 5, 6, 7, 8, 9])

    def test_vector_xor_2(self):
        """Проверить XOR для нуля, числа 142 и граничных значений."""
        self.check_vector_xor(2, [0, 142, 255, 256, 511, 128, 127, 1, 254])

    def test_vector_xor_3(self):
        """Проверить XOR для третьего набора данных."""
        self.check_vector_xor(3, [42, 17, 93, 200, 15, 73, 100, 250, 300])
