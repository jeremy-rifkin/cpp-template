set positional-arguments

python := if os_family() == "windows" { "python" } else { "python3" }

_default:
    @just --list

# Build everything: just build [--release], see `just build --help` for all build types
[no-exit-message]
build *arguments:
    @{{ python }} build.py build "$@"

# Build and run the tests: just test [--release]
[no-exit-message]
test *arguments:
    @{{ python }} build.py test "$@"

# Build and run the benchmarks, always in release mode
[no-exit-message]
benchmark *arguments:
    @{{ python }} build.py benchmark "$@"

# Build and run one target: just run [--release] main -n 10
[no-exit-message]
run *arguments:
    @{{ python }} build.py run "$@"

# Bump the versions pinned in conanfile.py and recreate conan.lock
[no-exit-message]
bump-deps *arguments:
    @{{ python }} build.py bump-deps "$@"

# Remove the build folder
clean:
    @{{ python }} build.py clean

# Remove the build folder and the venv
clean-all:
    @{{ python }} build.py clean-all
