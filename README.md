A basic C++ template for a project using CMake, ninja, and conan.

Philosophy: It should be as easy as `just build`.

## Usage

```sh
just build               # debug build, into build/debug
just build --release     # optimized build, into build/release
just test                # build and run the tests (also takes --release)
just benchmark           # build and run the benchmarks, always in release mode
just run main -n 10      # build and run a target, everything after the name goes to the program
just bump-deps           # bump the versions in conanfile.py and recreate conan.lock
just clean               # remove build/
just clean-all           # remove build/ and the venv
```

Python environment setup, conan setup, cmake configuration, etc are all handled automatically.

Run `just` to see a list of all commands.

Build types:

| Flag        | Folder          | What                                                              |
| ----------- | --------------- | ----------------------------------------------------------------- |
| `--debug`   | `build/debug`   | The default                                                       |
| `--release` | `build/release` | `-O3 -march=native`, LTO                                          |
| `--trace`   | `build/trace`   | Release plus `-fno-omit-frame-pointer`, for perf, magic-trace, etc |

`-g` is used always. `just run` can run a target under another tool with `--wrap`:

```sh
just run --wrap "gdb --args" main -n 10
just run --trace --wrap "perf record -g" main -n 10
```

Other notes:

- `ccache` is used if available
- `mold` is used if available (linux only)
- `just build --profile <name>` uses a different conan profile, the default is `default`
- `just` only forwards to `build.py`, which also works on its own: `python3 build.py build --release`

## Layout

- `src/core/`: Core library for binaries, tests, and benchmarks to link against
- `src/main/`: Anything with a `main()` gets its own folder under `src/`, with a `main.cpp`
- `test/`: Tests, using gtest
- `benchmark/`: Benchmarks, using google benchmark

Targets are declared with a few helpers: `library()` and `binary()` from the top-level `CMakeLists.txt`, `test()` from
`test/CMakeLists.txt`, and `benchmark()` from `benchmark/CMakeLists.txt`. They all take `SOURCES`, `LIBS`, `FLAGS`, and
`DEFS`.

To start a project from this template, change `projectname` in the top-level `CMakeLists.txt`.

## Dependencies

To add a dependency:

1. Add it to `conanfile.py`
2. Add a `find_package` and an entry in `COMMON_LIBS` in the top-level `CMakeLists.txt`
3. `just build`

`conan.lock` pins the exact version of every package and should be committed. Packages added to `conanfile.py` are
added to the lock file automatically.

To update dependencies, run `just bump-deps`. It raises each version pinned in `conanfile.py` to the newest one on the
conan remotes, recreates the lock file, and prints what changed. A bump that conan cannot resolve, for example because
another package requires the old version, is left alone and reported. Only plain versions like `1.2.3` are bumped, and
only to versions with the same number of parts, so snapshot versions like `cci.20210126` are never picked. Pins with a
revision or a version range are not touched.

As a guard against freshly published malicious packages, a 7 dependency cooldown is used (see `DEPENDENCY_COOLDOWN` in
`build.py`).

In case of conan dependency conflicts, the conan dependency graph is rendered to `build/conangraph.html`.

## Prerequisites

- [just](https://github.com/casey/just)
- Python 3.9+
- CMake 3.20+
- Ninja
- A C++ compiler
