"""Коды операций и пределы полей УВМ, вариант №25."""

INSTRUCTION_SIZE = 3
B_SHIFT = 8

PUSH_CONST = 184
READ_MEMORY = 31
WRITE_MEMORY = 180
XOR = 153

MIN_OPERAND = 0
MAX_CONSTANT = (1 << 9) - 1
MAX_ADDRESS = (1 << 11) - 1
MAX_OFFSET = (1 << 8) - 1
