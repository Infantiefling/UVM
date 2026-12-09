"""Интерпретатор УВМ, вариант №25."""

import argparse
import json
from pathlib import Path

if __package__:
    from . import instruction_set as isa
else:
    import instruction_set as isa


XOR_STACK_ITEMS = 3
OPERAND_MASKS = {
    isa.PUSH_CONST: isa.MAX_CONSTANT,
    isa.READ_MEMORY: None,
    isa.WRITE_MEMORY: isa.MAX_ADDRESS,
    isa.XOR: isa.MAX_OFFSET,
}


def decode(word):
    """Извлечь поля A и B из машинной команды."""
    opcode = word & isa.OPCODE_MASK
    if opcode not in OPERAND_MASKS:
        raise ValueError(f"неизвестный код операции {opcode}")

    instruction = {"A": opcode}
    mask = OPERAND_MASKS[opcode]
    if mask is not None:
        instruction["B"] = (word >> isa.B_SHIFT) & mask
    return instruction


def load_memory(code):
    """Загрузить команды в общую память и вернуть их количество."""
    if len(code) % isa.INSTRUCTION_SIZE:
        raise ValueError("размер программы не кратен размеру команды")

    count = len(code) // isa.INSTRUCTION_SIZE
    if count > isa.MEMORY_SIZE:
        raise ValueError("программа не помещается в память")

    memory = [0] * isa.MEMORY_SIZE
    for pc in range(count):
        start = pc * isa.INSTRUCTION_SIZE
        command = code[start:start + isa.INSTRUCTION_SIZE]
        memory[pc] = int.from_bytes(command, "little")
    return memory, count


def check_address(address):
    """Проверить, что адрес входит в диапазон памяти УВМ."""
    if not isa.MIN_OPERAND <= address <= isa.MAX_ADDRESS:
        raise ValueError(f"недопустимый адрес памяти {address}")


def execute_xor(offset, memory, stack):
    """Вычислить XOR и записать результат по адресу из стека."""
    if len(stack) < XOR_STACK_ITEMS:
        raise ValueError("недостаточно элементов в стеке для XOR")

    source = stack.pop() + offset
    check_address(source)
    left = memory[source]
    right = stack.pop()
    destination = stack.pop()
    check_address(destination)
    memory[destination] = left ^ right


def execute(instruction, memory, stack):
    """Выполнить одну декодированную команду."""
    opcode = instruction["A"]
    if opcode == isa.PUSH_CONST:
        stack.append(instruction["B"])
        return
    if opcode == isa.XOR:
        execute_xor(instruction["B"], memory, stack)
        return
    if not stack:
        raise ValueError("недостаточно элементов в стеке")

    if opcode == isa.READ_MEMORY:
        address = stack.pop()
        check_address(address)
        stack.append(memory[address])
    else:
        address = instruction["B"]
        check_address(address)
        memory[address] = stack.pop()


def interpret(code):
    """Выполнить загруженную программу и вернуть итоговую память."""
    memory, count = load_memory(code)
    stack = []
    for pc in range(count):
        try:
            instruction = decode(memory[pc])
            execute(instruction, memory, stack)
        except ValueError as error:
            raise ValueError(f"Команда по адресу {pc}: {error}") from error
    return memory


def memory_dump(memory, start, end):
    """Собрать значения памяти от start до end включительно."""
    if not isa.MIN_OPERAND <= start <= end <= isa.MAX_ADDRESS:
        raise ValueError(
            f"некорректный диапазон дампа {start}–{end}. "
            f"Допустимые адреса {isa.MIN_OPERAND}–{isa.MAX_ADDRESS}"
        )
    return {address: memory[address] for address in range(start, end + 1)}


def main():
    """Выполнить бинарную программу и записать JSON-дамп памяти."""
    parser = argparse.ArgumentParser(description="Интерпретатор УВМ.")
    parser.add_argument("--input", required=True, type=Path,
                        help="путь к бинарной программе")
    parser.add_argument("--output", required=True, type=Path,
                        help="путь к JSON-файлу с дампом памяти")
    parser.add_argument("--range", required=True, nargs=2, type=int,
                        metavar=("START", "END"),
                        help="начальный и конечный адреса дампа включительно")
    args = parser.parse_args()

    try:
        memory = interpret(args.input.read_bytes())
        dump = memory_dump(memory, *args.range)
        args.output.write_text(json.dumps(dump, indent=4) + "\n",
                               encoding="utf-8")
    except (OSError, ValueError) as error:
        parser.error(str(error))


if __name__ == "__main__":
    main()
