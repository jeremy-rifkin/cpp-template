A basic C++ template for a project using CMake, ninja, and conan.

Philosophy: It should be as easy as `just build`.

## Usage

```sh
just build                   # debug build, into build/default/debug
just build --release         # optimized build, into build/default/release
just build --compiler clang  # build with another compiler, into build/clang/debug
just test                    # build and run the tests (also takes --release)
just benchmark               # build and run the benchmarks, always in release mode
just run main -n 10          # build and run a target, everything after the name goes to the program
just bump-deps               # bump the versions in conanfile.py and recreate conan.lock
just clean                   # remove build/
just clean-all               # remove build/ and the venv
```

Python environment setup, conan setup, cmake configuration, etc are all handled automatically.

Run `just` to see a list of all commands.

Build types:

| Flag        | Folder                  | What                                                               |
| ----------- | ----------------------- | ------------------------------------------------------------------ |
| `--debug`   | `build/default/debug`   | The default                                                        |
| `--release` | `build/default/release` | `-O3 -march=native`, LTO                                           |
| `--trace`   | `build/default/trace`   | Release plus `-fno-omit-frame-pointer`, for perf, magic-trace, etc |
| `--asan`    | `build/default/asan`    | Debug plus the address and undefined behaviour sanitizers          |

Debug symbols are always generated (`-g`, or `/Zi` and `/DEBUG` with MSVC). `just run` can run a target under another
tool with `--wrap`:

```sh
just run --wrap "gdb --args" main -n 10
just run --trace --wrap "perf record -g" main -n 10
```

Other notes:

- `ccache` is used if available
- `mold` is used if available (linux only)
- `just` only forwards to `build.py`, which also works on its own: `python3 build.py build --release`

## Build configurations

- To add or change a build type, edit the `BUILD_TYPES` table in `build.py`. Each line is a name, the `Debug` or
  `Release` build it is based on, extra compile and link flags, and a description. For example, this is the line
  that adds `--asan` to `just build`, `just test`, and `just run`, building into `build/default/asan`:

  ```python
  "asan": BuildType("Debug", ["-fsanitize=address,undefined"], "debug build with sanitizers"),
  ```

- To change what `Debug` and `Release` mean, edit the presets section of the top-level `CMakeLists.txt`.
- To use another compiler, pass `--compiler gcc` or `--compiler clang`, optionally with a version (`gcc-14`) or as an
  absolute path (`/opt/homebrew/opt/llvm/bin/clang`). Each compiler builds into its own folder under `build/`.

The extra flags of a build type only apply to this project's code, not to the conan packages. A build type whose line
changed is reconfigured and rebuilt on the next build.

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

In case of conan dependency conflicts, the conan dependency graph is rendered to `build/default/conangraph.html`.

## Prerequisites

- [just](https://github.com/casey/just)
- Python 3.9+
- CMake 3.20+
- Ninja
- A C++ compiler

On Windows, `just` also needs `sh`, which Git for Windows provides. The compiler can be Visual Studio (or its Build
Tools), which is used by default, LLVM with `--compiler clang`, or MinGW-w64 with `--compiler gcc`.
