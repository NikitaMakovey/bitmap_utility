CC      ?= cc
CFLAGS  ?= -std=c99 -O2 -Wall -Wextra -Wpedantic
PYTHON  ?= python3
BIN     := bitmap_utility

.PHONY: all test demo clean

all: $(BIN)

$(BIN): main.c
	$(CC) $(CFLAGS) -o $@ $<

test: $(BIN)
	$(PYTHON) tests/test_mirror.py ./$(BIN)

demo: $(BIN)
	./$(BIN) examples/sample.bmp examples/sample_mirrored.bmp
	@echo "wrote examples/sample_mirrored.bmp"

clean:
	rm -f $(BIN) output.bmp examples/sample_mirrored.bmp
