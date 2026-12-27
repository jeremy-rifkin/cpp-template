"""
Sets up Conan in a venv, installs dependencies, configures CMake, and builds.
Normally run through the justfile: `just build`, `just test`, `just run main -n 10`, ...
"""

import argparse
import hashlib
import json
import os
import re
import shlex
import shutil
import signal
import subprocess
import sys
from datetime import datetime, timedelta, timezone
from pathlib import Path
from typing import NamedTuple

PROJECT_ROOT = Path(__file__).resolve().parent
BUILD_DIRECTORY = Path("build")
VENV_DIRECTORY = Path(".venv")
CONANFILE = Path("conanfile.py")
LOCKFILE = Path("conan.lock")
LOCKFILE_SECTIONS = ["requires", "build_requires", "python_requires", "config_requires"]
CXX_COMPILERS = {"gcc": "g++", "clang": "clang++"}
DOTTED_NUMBERS = r"\d+(?:\.\d+)*"
PINNED_REQUIREMENT = re.compile(rf'requires\("(?P<name>[^/"]+)/(?P<version>{DOTTED_NUMBERS})"')

DEPENDENCY_COOLDOWN = timedelta(days=7)
# The venv's own pip installs this one and cannot filter by upload date, hence an exact version instead of a cooldown.
# 26.0.1 is the newest pip that still runs on Python 3.9.
PIP_WITH_UPLOAD_DATE_FILTER = "pip==26.0.1"


class BuildType(NamedTuple):
    cmake_build_type: str
    extra_flags: list
    description: str


BUILD_TYPES = {
    "debug": BuildType("Debug", [], "debug build (default)"),
    "release": BuildType("Release", [], "optimized build"),
    "trace": BuildType(
        "Release",
        ["-fno-omit-frame-pointer"],
        "optimized build that keeps frame pointers, for profilers",
    ),
    "asan": BuildType("Debug", ["-fsanitize=address,undefined"], "debug build with sanitizers"),
}


def run(*command, stdout=None):
    command = [str(part) for part in command]
    print("$", shlex.join(command), flush=True)
    try:
        return subprocess.run(command, stdout=stdout, text=True)
    except FileNotFoundError:
        sys.exit(f"error: {command[0]} was not found")


def execute(*command, stdout=None):
    completed_process = run(*command, stdout=stdout)
    if completed_process.returncode != 0:
        sys.exit(completed_process.returncode)
    return completed_process


def remove_directory(directory):
    if directory.exists():
        shutil.rmtree(directory)


def compiler_directory(compiler=None):
    folder_name = re.sub(r"[^\w.+-]+", "-", compiler).strip("-") if compiler else "default"
    return BUILD_DIRECTORY / folder_name


def conan_directory(compiler):
    return compiler_directory(compiler) / "conan"


def use_compiler(compiler):
    c_compiler = Path(compiler)
    family, dash, version = c_compiler.name.partition("-")
    if family not in CXX_COMPILERS:
        sys.exit(
            "error: --compiler takes gcc or clang, optionally with a version or as an absolute path:"
            " gcc-14, /opt/homebrew/opt/llvm/bin/clang"
        )
    os.environ["CC"] = compiler
    os.environ["CXX"] = str(c_compiler.with_name(CXX_COMPILERS[family] + dash + version))


def find_in_venv(program):
    posix_and_windows_script_directories = [VENV_DIRECTORY / "bin", VENV_DIRECTORY / "Scripts"]
    return shutil.which(program, path=os.pathsep.join(map(str, posix_and_windows_script_directories)))


def cooldown_cutoff():
    return datetime.now(timezone.utc) - DEPENDENCY_COOLDOWN


def ensure_conan():
    if find_in_venv("conan") is None:
        execute(sys.executable, "-m", "venv", VENV_DIRECTORY)
        venv_python = find_in_venv("python")
        execute(venv_python, "-m", "pip", "install", PIP_WITH_UPLOAD_DATE_FILTER)
        execute(
            venv_python,
            "-m",
            "pip",
            "install",
            f"--uploaded-prior-to={cooldown_cutoff().isoformat()}",
            "conan>=2,<3",
        )
    return find_in_venv("conan")


def was_published_before(locked_reference, cutoff):
    _, _, published_timestamp = locked_reference.partition("%")
    if not published_timestamp:
        return False
    return datetime.fromtimestamp(float(published_timestamp), timezone.utc) < cutoff


def locked_references(lockfile_text):
    lockfile = json.loads(lockfile_text)
    return [reference for section in LOCKFILE_SECTIONS for reference in lockfile.get(section, [])]


def locked_packages(lockfile_text):
    return {reference.partition("%")[0] for reference in locked_references(lockfile_text)}


def packages_inside_cooldown(lockfile_text):
    cutoff = cooldown_cutoff()
    return [reference for reference in locked_references(lockfile_text) if not was_published_before(reference, cutoff)]


def cooldown_refusal(packages):
    return (
        f"refusing packages that are not known to be published more than {DEPENDENCY_COOLDOWN.days} days ago:\n  "
        + "\n  ".join(packages)
    )


def dependencies_fingerprint():
    lockfile_contents = LOCKFILE.read_bytes() if LOCKFILE.exists() else b""
    return hashlib.sha256(CONANFILE.read_bytes() + lockfile_contents).hexdigest()


def ensure_conan_profile(conan, compiler=None):
    # Absolute, because conan looks for a plain name in its own home folder
    conan_profile = (compiler_directory(compiler) / "conan-profile").resolve()
    if not conan_profile.exists():
        execute(conan, "profile", "detect", "--name", conan_profile)
        detected_settings = conan_profile.read_text()
        if "compiler=" not in detected_settings:
            conan_profile.unlink()
            sys.exit("error: conan could not detect the compiler, see its output above")
        # MSVC defaults to C++14, which the gtest and libassert packages refuse
        conan_profile.write_text(detected_settings.replace("compiler.cppstd=14", "compiler.cppstd=17"))
    return conan_profile


def ensure_dependencies(compiler, cmake_build_type):
    fingerprint_file = conan_directory(compiler) / f"{cmake_build_type}.fingerprint"
    if fingerprint_file.exists() and fingerprint_file.read_text() == dependencies_fingerprint():
        return
    conan = ensure_conan()
    profile_argument = f"--profile:all={ensure_conan_profile(conan, compiler)}"
    update_lockfile_arguments = ["--lockfile-partial", f"--lockfile-out={LOCKFILE}"]
    # For clang, conan activates a Visual Studio toolset it guesses, which may not be installed.
    # clang finds Visual Studio by itself, and gcc does not use it.
    without_visual_studio_activation = ["-c", "tools.microsoft.msbuild:installation_path="] if compiler else []
    with open(compiler_directory(compiler) / "conangraph.html", "w") as graph_file:
        execute(
            conan,
            "graph",
            "info",
            CONANFILE,
            "--format=html",
            profile_argument,
            *update_lockfile_arguments,
            stdout=graph_file,
        )
    inside_cooldown = packages_inside_cooldown(LOCKFILE.read_text())
    if inside_cooldown:
        sys.exit(f"error: {cooldown_refusal(inside_cooldown)}")
    execute(
        conan,
        "install",
        ".",
        "--build=missing",
        "-s",
        f"build_type={cmake_build_type}",
        "-of",
        conan_directory(compiler),
        "-c",
        "tools.cmake.cmaketoolchain:generator=Ninja",
        *without_visual_studio_activation,
        profile_argument,
        *update_lockfile_arguments,
    )
    fingerprint_file.write_text(dependencies_fingerprint())


def load_visual_studio_environment(generators_directory):
    activation_script = generators_directory / "conanvcvars.bat"
    if activation_script.exists():
        variables = subprocess.check_output(f"{activation_script} > nul && set", shell=True, encoding="oem")
        os.environ.update(line.split("=", 1) for line in variables.splitlines() if "=" in line)


def ensure_configured(build_type_name, compiler):
    if compiler:
        use_compiler(compiler)
    build_type = BUILD_TYPES[build_type_name]
    ensure_dependencies(compiler, build_type.cmake_build_type)
    build_directory = compiler_directory(compiler) / build_type_name
    generators_directory = conan_directory(compiler) / "build" / build_type.cmake_build_type / "generators"
    load_visual_studio_environment(generators_directory)
    configure_command = [
        "cmake",
        "-S",
        ".",
        "-B",
        str(build_directory),
        "-GNinja",
        f"-DCMAKE_BUILD_TYPE={build_type.cmake_build_type}",
        f"-DCMAKE_TOOLCHAIN_FILE={generators_directory / 'conan_toolchain.cmake'}",
        "-DCMAKE_EXPORT_COMPILE_COMMANDS=On",
        f"-DBUILD_TYPE_FLAGS={';'.join(build_type.extra_flags)}",
    ]
    configured_with = build_directory / "configure-command"
    # Ninja reruns cmake when CMakeLists.txt or the files conan generates change, but not when this command changes
    if not configured_with.exists() or configured_with.read_text() != shlex.join(configure_command):
        remove_directory(build_directory)
        execute(*configure_command)
        configured_with.write_text(shlex.join(configure_command))
    return build_directory


def build(build_type_name, compiler, target=None):
    build_directory = ensure_configured(build_type_name, compiler)
    target_arguments = ["--target", target] if target else []
    execute("cmake", "--build", build_directory, *target_arguments)
    return build_directory


def command_build(arguments):
    build(arguments.build_type, arguments.compiler)


def command_test(arguments):
    build_directory = build(arguments.build_type, arguments.compiler, target="all_tests")
    execute("ctest", "--test-dir", build_directory, "--output-on-failure")


def command_benchmark(arguments):
    build("release", arguments.compiler, target="run_benchmarks")


def command_run(arguments):
    build_directory = build(arguments.build_type, arguments.compiler, target=arguments.target)
    execute(*shlex.split(arguments.wrap), build_directory / arguments.target, *arguments.target_arguments)


class Bump(NamedTuple):
    pinned_reference: str
    newest_reference: str


def version_numbers(version):
    return tuple(int(number) for number in version.split("."))


def newest_version(conan, name, pinned_version):
    listing = execute(conan, "list", f"{name}/*", "--remote=*", "--format=json", stdout=subprocess.PIPE).stdout
    listed_versions = {
        reference.partition("/")[2] for references in json.loads(listing).values() for reference in references
    }
    versions_written_like_the_pin = [
        version
        for version in listed_versions
        if re.fullmatch(DOTTED_NUMBERS, version) and version.count(".") == pinned_version.count(".")
    ]
    return max([pinned_version, *versions_written_like_the_pin], key=version_numbers)


def available_bumps(conan, conanfile_text):
    bumps = []
    for requirement in PINNED_REQUIREMENT.finditer(conanfile_text):
        name = requirement["name"]
        pinned_version = requirement["version"]
        newest = newest_version(conan, name, pinned_version)
        if newest != pinned_version:
            bumps.append(Bump(f"{name}/{pinned_version}", f"{name}/{newest}"))
    return bumps


def apply_bumps(conanfile_text, bumps):
    for bump in bumps:
        conanfile_text = conanfile_text.replace(f'"{bump.pinned_reference}"', f'"{bump.newest_reference}"')
    return conanfile_text


def lock_dependencies(conan, conanfile_text):
    bump_directory = compiler_directory() / "bump-deps"
    candidate_conanfile = bump_directory / CONANFILE
    candidate_lockfile = bump_directory / LOCKFILE
    ignore_existing_lockfile = "--lockfile="
    bump_directory.mkdir(parents=True, exist_ok=True)
    candidate_conanfile.write_text(conanfile_text)
    lock_creation = run(
        conan,
        "lock",
        "create",
        candidate_conanfile,
        "--update",
        ignore_existing_lockfile,
        f"--lockfile-out={candidate_lockfile}",
        f"--profile:all={ensure_conan_profile(conan)}",
    )
    if lock_creation.returncode != 0:
        return None
    lockfile_text = candidate_lockfile.read_text()
    inside_cooldown = packages_inside_cooldown(lockfile_text)
    if inside_cooldown:
        print(cooldown_refusal(inside_cooldown), flush=True)
        return None
    return lockfile_text


def print_bump_report(bumps, bumped_conanfile, previous_lockfile, lockfile):
    print(f"\n{CONANFILE}:")
    for bump in bumps:
        if f'"{bump.newest_reference}"' in bumped_conanfile:
            print(f"  {bump.pinned_reference} -> {bump.newest_reference}")
        else:
            print(f"  {bump.pinned_reference} stays, {bump.newest_reference} was refused above")
    if not bumps:
        print("  every pinned version is the newest")

    removed_packages = locked_packages(previous_lockfile) - locked_packages(lockfile)
    added_packages = locked_packages(lockfile) - locked_packages(previous_lockfile)
    print(f"{LOCKFILE}:")
    for package in sorted(removed_packages):
        print("  -", package)
    for package in sorted(added_packages):
        print("  +", package)
    if not removed_packages and not added_packages:
        print("  no changes")


def command_bump_dependencies(arguments):
    conan = ensure_conan()
    original_conanfile = CONANFILE.read_text()
    previous_lockfile = LOCKFILE.read_text() if LOCKFILE.exists() else "{}"
    bumps = available_bumps(conan, original_conanfile)

    bumped_conanfile = original_conanfile
    lockfile = None
    one_at_a_time = [[bump] for bump in bumps] if len(bumps) > 1 else []
    for attempted_bumps in [bumps, *one_at_a_time]:
        candidate_conanfile = apply_bumps(bumped_conanfile, attempted_bumps)
        if candidate_conanfile == bumped_conanfile:
            continue
        candidate_lockfile = lock_dependencies(conan, candidate_conanfile)
        if candidate_lockfile is not None:
            bumped_conanfile = candidate_conanfile
            lockfile = candidate_lockfile
    if lockfile is None:
        lockfile = lock_dependencies(conan, original_conanfile)
    if lockfile is None:
        sys.exit(f"error: the dependencies in {CONANFILE} could not be locked")

    print_bump_report(bumps, bumped_conanfile, previous_lockfile, lockfile)
    CONANFILE.write_text(bumped_conanfile)
    LOCKFILE.write_text(lockfile)


def command_clean(arguments):
    remove_directory(BUILD_DIRECTORY)


def command_clean_all(arguments):
    remove_directory(BUILD_DIRECTORY)
    remove_directory(VENV_DIRECTORY)


COMMANDS = {
    "build": command_build,
    "test": command_test,
    "benchmark": command_benchmark,
    "run": command_run,
    "bump-deps": command_bump_dependencies,
    "clean": command_clean,
    "clean-all": command_clean_all,
}


def parse_arguments():
    compiler_options = argparse.ArgumentParser(add_help=False)
    compiler_options.add_argument(
        "--compiler",
        metavar="NAME",
        help="gcc or clang instead of the system default, optionally with a version or as an absolute path",
    )

    build_type_options = argparse.ArgumentParser(add_help=False, parents=[compiler_options])
    exclusive_build_types = build_type_options.add_mutually_exclusive_group()
    for name, build_type in BUILD_TYPES.items():
        exclusive_build_types.add_argument(
            f"--{name}",
            dest="build_type",
            action="store_const",
            const=name,
            default="debug",
            help=build_type.description,
        )

    parser = argparse.ArgumentParser(description="Build, test, benchmark, and run the project.")
    commands = parser.add_subparsers(dest="command", metavar="command", required=True)
    commands.add_parser("build", parents=[build_type_options], help="build everything")
    commands.add_parser("test", parents=[build_type_options], help="build and run the tests")
    commands.add_parser("benchmark", parents=[compiler_options], help="build and run the benchmarks in release mode")
    run_parser = commands.add_parser("run", parents=[build_type_options], help="build and run one target")
    run_parser.add_argument("--wrap", default="", metavar="COMMAND", help='run under a tool, e.g. "gdb --args"')
    run_parser.add_argument("target", help="target to build and run, e.g. main")
    run_parser.add_argument("target_arguments", nargs=argparse.REMAINDER, help="arguments passed to the target")
    commands.add_parser("bump-deps", help="bump the versions pinned in conanfile.py and recreate conan.lock")
    commands.add_parser("clean", help="remove the build folder")
    commands.add_parser("clean-all", help="remove the build folder and the venv")
    return parser.parse_args()


def main():
    arguments = parse_arguments()
    os.chdir(PROJECT_ROOT)
    try:
        COMMANDS[arguments.command](arguments)
    except KeyboardInterrupt:
        sys.exit(128 + signal.SIGINT)


if __name__ == "__main__":
    main()
