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

JARVIS := core/runtime.c services/virtual.c storage/prefs.c apps/apps.c graphics/paint.c watchfaces/faces.c ui/screens.c
JHEAD := include/jarvis.h include/paint.h include/pulse.h ui/cards.inc Makefile
JFLAGS := $(FLAGS) $(CPPFLAGS)
SDL_CFLAGS ?= $(shell pkg-config --cflags sdl2)
SDL_LIBS ?= $(shell pkg-config --libs sdl2)
.PHONY: desktop smoke
desktop: build/jarvis
build/jarvis: $(JARVIS) $(JHEAD) ../simulator/main.c | build
	$(CC) $(JFLAGS) -O2 $(SDL_CFLAGS) $(JARVIS) ../simulator/main.c $(SDL_LIBS) -o $@
smoke: desktop
	SDL_VIDEODRIVER=dummy ./build/jarvis --smoke

.PHONY: jarvis-test jarvis-sanitize
build/jarvis-test: $(JARVIS) $(JHEAD) tests/jarvis.c | build
	$(CC) $(JFLAGS) -O2 $(JARVIS) tests/jarvis.c -o $@
build/jarvis-sanitize: $(JARVIS) $(JHEAD) tests/jarvis.c | build
	$(CC) $(JFLAGS) -O1 -g -fno-omit-frame-pointer -fsanitize=address,undefined -fno-sanitize-recover=all -no-pie $(JARVIS) tests/jarvis.c -o $@
jarvis-test: build/jarvis-test
	./build/jarvis-test
jarvis-sanitize: build/jarvis-sanitize
	./build/jarvis-sanitize
