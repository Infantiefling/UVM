push(12)
mem[101] = pop()

push(200)
push(10)
push(100)
mem[pop()] = mem[pop() + 1] ^ pop()
