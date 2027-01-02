# Every target is a few plain commands that can also be run by hand.
#   make          Python environment (.venv) and the C++ module walkersim._core
#   make debug    the same module without optimisation and with asserts; `make` switches back
#   make gpu      also walkersim._gpu, which needs OpenCL (docs/gpu.md); `make check PRESET=gpu` tests it
#   make test     build, then the tests
#   make format   format Python and C++
#   make lint     check style, formatting and what src/core/physics includes
#   make check    lint and test: what CI runs
#   make benchmark  build, then measure how fast it is: docs/performance.md
#   make clean    remove the compiled module and its build folder
# A wheel: uv build

PRESET ?= release
RUN = uv run --no-sync
PYTHON_FILES = src tests tools
CPP_FILES = $(shell find src/core -name '*.cpp' -o -name '*.hpp' -o -name '*.cl')

.PHONY: build environment debug gpu test format lint check benchmark clean

build: environment
	@test -f build/$(PRESET)/build.ninja || $(RUN) cmake --preset $(PRESET)
	$(RUN) cmake --build --preset $(PRESET)
	@rm -f src/walkersim/_gpu*.so
	@$(RUN) cmake --install build/$(PRESET)

environment:
	uv sync

debug:
	$(MAKE) build PRESET=debug

gpu:
	$(MAKE) build PRESET=gpu

test: build
	$(RUN) pytest

format: environment
	$(RUN) ruff check --fix-only $(PYTHON_FILES)
	$(RUN) ruff format $(PYTHON_FILES)
	$(RUN) clang-format -i $(CPP_FILES)

lint: environment
	$(RUN) ruff check $(PYTHON_FILES)
	$(RUN) ruff format --check $(PYTHON_FILES)
	$(RUN) clang-format --dry-run -Werror $(CPP_FILES)
	$(RUN) python tools/check_physics_includes.py
	@# A merge that was committed with its conflict markers once reached this branch in a document.
	@! git grep -n -E '^(<<<<<<<|>>>>>>>)( |$$)' -- . ':!third_party' || (echo 'conflict markers left in the files above'; exit 1)

check: lint test

benchmark: build
	$(RUN) python -m tools.benchmark run

clean:
	rm -rf build src/walkersim/_core*.so src/walkersim/_gpu*.so
