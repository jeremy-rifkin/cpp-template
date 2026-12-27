from conan import ConanFile
from conan.tools.cmake import cmake_layout

class Package(ConanFile):
    settings = "os", "arch", "compiler", "build_type"
    generators = "CMakeDeps", "CMakeToolchain"

    def requirements(self):
        # Core dependencies
        self.requires("fmt/12.1.0") # the version spdlog requires
        self.requires("spdlog/1.17.0")
        self.requires("lyra/1.8.0")
        self.requires("cpptrace/1.0.4")
        self.requires("libassert/2.2.1")

        # Conflicts:
        ## handle conflicts here with self.requires("package/version", override=True)

    def build_requirements(self):
        self.test_requires("gtest/1.18.0")
        self.test_requires("benchmark/1.10.0")

    def layout(self):
        cmake_layout(self)
