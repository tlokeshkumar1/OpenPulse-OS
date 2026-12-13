CC ?= cc
FLAGS := -std=c11 -Wall -Wextra -Werror -Wconversion -pedantic -Iinclude
CORE := src/core.c src/display.c
HEADERS := include/pulse.h
.PHONY: all test sanitize
all: build/op-sim

build:
	mkdir -p $@

build/op-sim: $(CORE) sim/main.c $(HEADERS) Makefile | build
	$(CC) $(FLAGS) -Os $(CORE) sim/main.c -o $@

build/test: $(CORE) tests/test.c $(HEADERS) Makefile | build
	$(CC) $(FLAGS) -O2 $(CORE) tests/test.c -o $@

build/sanitize: $(CORE) tests/test.c $(HEADERS) Makefile | build
	$(CC) $(FLAGS) -O1 -g -fno-omit-frame-pointer -fsanitize=address,undefined -fno-sanitize-recover=all -no-pie $(CORE) tests/test.c -o $@

test: build/test
	./build/test
sanitize: build/sanitize
	./build/sanitize

# Object inspection only. No startup files, linker script, device transport or image.
.PHONY: freestanding
freestanding: build/core.o build/display.o
	size $^
	nm -u $^

build/%.o: src/%.c $(HEADERS) Makefile | build
	$(CC) $(FLAGS) -Os -ffreestanding -fno-builtin -fstack-usage -c $< -o $@
