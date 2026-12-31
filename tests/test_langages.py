"""Un vrai petit projet par langage : ses tests sont trouves, passent, puis echouent quand le code est casse.

Sans l'outil du langage sur la machine, le cas est saute. ECO_RESEAU=1 ajoute ceux qui telechargent des paquets (Maven, Gradle, PHP, Ruby, Dart).
"""
import os, shutil, subprocess, sys, time
from pathlib import Path
import pytest

ROOT = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(ROOT / "kit"), str(ROOT / "kit/.github/eco")]
import detecter, eco, installer  # noqa: E402

POM = """<project xmlns="http://maven.apache.org/POM/4.0.0"><modelVersion>4.0.0</modelVersion><groupId>x</groupId><artifactId>calc</artifactId><version>1</version>
<properties><maven.compiler.source>17</maven.compiler.source><maven.compiler.target>17</maven.compiler.target><project.build.sourceEncoding>UTF-8</project.build.sourceEncoding></properties>
<dependencies><dependency><groupId>org.junit.jupiter</groupId><artifactId>junit-jupiter</artifactId><version>5.11.4</version><scope>test</scope></dependency></dependencies>
<build><plugins><plugin><artifactId>maven-surefire-plugin</artifactId><version>3.5.2</version></plugin></plugins></build></project>"""
JAVA = "public class Calc { static int add(int a, int b) { return a + b; } }\n"
JTEST = "import org.junit.jupiter.api.*;\nclass CalcTest {\n  @Test\n  void addsTwoNumbers() { Assertions.assertEquals(5, Calc.add(2, 3)); }\n}\n"

# nom : (outil, telecharge ?, fichiers, fichier a casser, bon texte, texte casse, ce que l'echec doit montrer, fichier de test)
CASES = {
    "go": ("go", False, {"go.mod": "module calc\n\ngo 1.20\n", "calc.go": "package calc\n\nfunc Add(a, b int) int { return a + b }\n",
                         "calc_test.go": "package calc\n\nimport \"testing\"\n\nfunc TestAdd(t *testing.T) {\n\tif got := Add(2, 3); got != 5 {\n\t\tt.Errorf(\"Add = %d, want 5\", got)\n\t}\n}\n"},
           "calc.go", "a + b", "a - b", "TestAdd", "calc_test.go"),
    "rust": ("cargo", False, {"Cargo.toml": "[package]\nname = \"calc\"\nversion = \"0.1.0\"\nedition = \"2021\"\n", ".gitignore": "target/\n",
                              "src/lib.rs": "pub fn add(a: i32, b: i32) -> i32 { a + b }\n\n#[cfg(test)]\nmod tests {\n    #[test]\n    fn adds_two() {\n        assert_eq!(super::add(2, 3), 5);\n    }\n}\n"},
             "src/lib.rs", "a + b", "a - b", "adds_two", "src/lib.rs"),
    "rust plusieurs modules": ("cargo", False, {"code/Cargo.toml": "[workspace]\nmembers = [\"un\"]\nresolver = \"2\"\n", ".gitignore": "target/\n",
                               "code/un/Cargo.toml": "[package]\nname = \"un\"\nversion = \"0.1.0\"\nedition = \"2021\"\n",
                               "code/un/src/lib.rs": "pub fn add(a: i32, b: i32) -> i32 { a + b }\n#[test]\nfn adds_two() { assert_eq!(add(2, 3), 5); }\n"},
                               "code/un/src/lib.rs", "a + b", "a - b", "adds_two", "code/un/src/lib.rs"),
    "c++": ("cmake", False, {"CMakeLists.txt": "cmake_minimum_required(VERSION 3.15)\nproject(calc CXX)\nenable_testing()\nadd_executable(t test_calc.cpp)\nadd_test(NAME additions COMMAND t)\n",
                             "calc.h": "inline int add(int a, int b) { return a + b; }\n", "test_calc.cpp": "#include \"calc.h\"\n#include <cstdio>\nint main() { if (add(2, 3) != 5) { std::puts(\"add(2,3) faux\"); return 1; } return 0; }\n"},
            "calc.h", "a + b", "a - b", "add(2,3) faux", "test_calc.cpp"),
    "make": ("make", False, {"Makefile": "test:\n\t@grep -q bon a.txt || (echo valeur fausse; exit 1)\n", "a.c": "// bon\n", "a.txt": "bon\n"}, "a.txt", "bon", "mauvais", "valeur fausse", None),
    "java maven": ("mvn", True, {"pom.xml": POM, ".gitignore": "target/\n", "src/main/java/Calc.java": JAVA, "src/test/java/CalcTest.java": JTEST},
                   "src/main/java/Calc.java", "a + b", "a - b", "addsTwoNumbers", "src/test/java/CalcTest.java"),
    "java gradle": ("gradle", True, {"settings.gradle": "rootProject.name='calc'\n", ".gitignore": "build/\n.gradle/\n",
                    "build.gradle": "plugins { id 'java' }\nrepositories { mavenCentral() }\ndependencies { testImplementation 'org.junit.jupiter:junit-jupiter:5.11.4'\n testRuntimeOnly 'org.junit.platform:junit-platform-launcher' }\ntest { useJUnitPlatform() }\n",
                    "src/main/java/Calc.java": JAVA, "src/test/java/CalcTest.java": JTEST}, "src/main/java/Calc.java", "a + b", "a - b", "addsTwoNumbers", "src/test/java/CalcTest.java"),
    "ruby": ("bundle", False, {"Gemfile": "source 'https://rubygems.org'\ngem 'rake'\n", "Rakefile": "task(:test) { ruby '-Ilib test/calc_test.rb' }\n", "lib/calc.rb": "def add(a, b); a + b; end\n",
             "test/calc_test.rb": "require 'calc'\nabort 'add(2,3) faux' unless add(2, 3) == 5\n", ".gitignore": "Gemfile.lock\n"},
             "lib/calc.rb", "a + b", "a - b", "add(2,3) faux", "test/calc_test.rb"),
    "php": ("composer", False, {"composer.json": "{\"scripts\": {\"test\": \"@php tests/CalcTest.php\"}}\n", "calc.php": "<?php function add($a, $b) { return $a + $b; }\n",
            "tests/CalcTest.php": "<?php require __DIR__ . '/../calc.php'; if (add(2, 3) !== 5) { echo \"add(2,3) faux\\n\"; exit(1); }\n"},
            "calc.php", "$a + $b", "$a - $b", "add(2,3) faux", "tests/CalcTest.php"),
    "swift": ("swift", False, {"Package.swift": "// swift-tools-version:5.5\nimport PackageDescription\nlet package = Package(name: \"Calc\", targets: [.target(name: \"Calc\"), .testTarget(name: \"CalcTests\", dependencies: [\"Calc\"])])\n",
              ".gitignore": ".build/\n", "Sources/Calc/Calc.swift": "public func total(_ a: Int, _ b: Int) -> Int { a + b }\n",
              "Tests/CalcTests/CalcTests.swift": "import XCTest\n@testable import Calc\nfinal class CalcTests: XCTestCase {\n  func testAdd() { XCTAssertEqual(total(2, 3), 5) }\n}\n"},
              "Sources/Calc/Calc.swift", "a + b", "a - b", "testAdd", "Tests/CalcTests/CalcTests.swift"),
    "dart": ("dart", True, {"pubspec.yaml": "name: calc\nenvironment:\n  sdk: ^3.0.0\ndev_dependencies:\n  test: any\n", ".gitignore": ".dart_tool/\npubspec.lock\n",
             "lib/calc.dart": "int add(int a, int b) => a + b;\n", "test/calc_test.dart": "import 'package:calc/calc.dart';\nimport 'package:test/test.dart';\nvoid main() { test('adds two', () => expect(add(2, 3), 5)); }\n"},
             "lib/calc.dart", "a + b", "a - b", "adds two", "test/calc_test.dart"),
    "kotlin": ("gradle", True, {"settings.gradle.kts": "rootProject.name = \"calc\"\n", ".gitignore": "build/\n.gradle/\n.kotlin/\n",
               "build.gradle.kts": "plugins { kotlin(\"jvm\") version \"2.2.20\" }\nrepositories { mavenCentral() }\ndependencies { testImplementation(kotlin(\"test\")) }\ntasks.test { useJUnitPlatform() }\nkotlin { compilerOptions { jvmTarget.set(org.jetbrains.kotlin.gradle.dsl.JvmTarget.JVM_17) } }\njava { sourceCompatibility = JavaVersion.VERSION_17; targetCompatibility = JavaVersion.VERSION_17 }\n",
               "src/main/kotlin/Calc.kt": "fun add(a: Int, b: Int) = a + b\n",
               "src/test/kotlin/CalcTest.kt": "import kotlin.test.Test\nimport kotlin.test.assertEquals\n\nclass CalcTest {\n    @Test fun addsTwoNumbers() { assertEquals(5, add(2, 3)) }\n}\n"},
               "src/main/kotlin/Calc.kt", "a + b", "a - b", "addsTwoNumbers", "src/test/kotlin/CalcTest.kt"),
    "flutter": ("flutter", True, {"pubspec.yaml": "name: calc\nenvironment:\n  sdk: ^3.0.0\ndependencies:\n  flutter:\n    sdk: flutter\ndev_dependencies:\n  flutter_test:\n    sdk: flutter\n",
                ".gitignore": ".dart_tool/\nbuild/\npubspec.lock\n.flutter-plugins*\n", "lib/calc.dart": "int add(int a, int b) => a + b;\n",
                "test/calc_test.dart": "import 'package:calc/calc.dart';\nimport 'package:flutter_test/flutter_test.dart';\nvoid main() { test('adds two', () => expect(add(2, 3), 5)); }\n"},
                "lib/calc.dart", "a + b", "a - b", "adds two", "test/calc_test.dart"),
    "django": ("django-admin", True, {"manage.py": "import os, sys\nos.environ.setdefault('DJANGO_SETTINGS_MODULE', 'reglages')\nfrom django.core.management import execute_from_command_line\nexecute_from_command_line(sys.argv)\n",
               "reglages.py": "SECRET_KEY = 'x'\nINSTALLED_APPS = ['calc']\n", "calc/__init__.py": "", "calc/views.py": "def add(a, b):\n    return a + b\n", ".gitignore": "__pycache__/\n",
               "calc/tests.py": "from django.test import SimpleTestCase\nfrom .views import add\n\nclass T(SimpleTestCase):\n    def test_add(self):\n        self.assertEqual(add(2, 3), 5)\n"},
               "calc/views.py", "a + b", "a - b", "test_add", "calc/tests.py"),
    "python sans pytest": (None, False, {"calc.py": "def add(a, b):\n    return a + b\n", "tests/__init__.py": "",
                           "tests/test_calc.py": "import unittest\nfrom calc import add\n\nclass T(unittest.TestCase):\n    def test_add(self):\n        self.assertEqual(add(2, 3), 5)\n"},
                           "calc.py", "a + b", "a - b", "test_add", "tests/test_calc.py"),
}


def project(folder, files):
    for name, text in files.items():
        (folder / name).parent.mkdir(parents=True, exist_ok=True)
        (folder / name).write_bytes(text.encode("utf-8"))
    for args in (["init", "-q"], ["add", "-A"], ["-c", "user.name=a", "-c", "user.email=a@b", "commit", "-qm", "x"]):
        subprocess.run(["git", "-C", str(folder), *args], check=True, capture_output=True)
    return folder


@pytest.mark.parametrize("name", CASES)
def test_langage(name, tmp_path, monkeypatch):
    tool, net, files, broken, good, bad, proof, test_file = CASES[name]
    if tool and not shutil.which(tool) or net and not os.environ.get("ECO_RESEAU"):
        pytest.skip(f"{tool} absent, ou reseau non demande")
    here = project(tmp_path / "le projet", files)
    monkeypatch.setenv("COMPOSER_ALLOW_SUPERUSER", "1")
    if name in ("dart", "flutter"):
        subprocess.run(f"{name} pub get", shell=True, cwd=here, check=True, capture_output=True)
    if name == "python sans pytest":  # le Python du PC n'a pas pytest
        real = installer.execute
        monkeypatch.setattr(installer, "execute", lambda c, r, n: (1, "No module named pytest") if "pytest" in c else real(c, r, n))
    command, groups, refused, note = installer.find_tests(here)
    assert not refused, note
    status = subprocess.run(["git", "-C", str(here), "status", "--porcelain"], capture_output=True, text=True).stdout
    assert status.strip() in ("", "?? Cargo.lock", "?? code/Cargo.lock", "?? __pycache__/\n?? tests/__pycache__/", "?? Package.resolved"), status
    command = command or groups[0]["command"]
    time.sleep(2.1)  # personne ne corrige dans la meme seconde ; make et Python comparent les dates a la seconde pres
    (here / broken).write_text(files[broken].replace(good, bad), encoding="utf-8")
    code, text = eco.execute(command, here, 270)
    assert code not in (0, None), text
    short = eco.shorten(eco.tidy(text)[0], 2500)
    assert proof in short, short


def fake(tmp_path, files):
    return detecter.all_groups(project(tmp_path, files))


def test_commandes_sans_outil(tmp_path, monkeypatch):
    monkeypatch.setattr(detecter, "WINDOWS", False)
    got = {g["command"] for g in fake(tmp_path, {
        "a/pom.xml": "<project/>", "a/mvnw": "", "a/m1/pom.xml": "<project/>", "a/m1/src/test/java/XTest.java": "x",
        "b/build.gradle.kts": "", "b/app/build.gradle.kts": "", "b/app/src/test/kotlin/XTest.kt": "x",
        "php/composer.json": "{\"scripts\": {\"test\": \"phpunit\"}}", "php2/composer.json": "{}", "php2/phpunit.xml.dist": "",
        "rb/Gemfile": "", "rb/spec/a_spec.rb": "", "sw/Package.swift": "", "sw/Tests/aTests/a.swift": "",
        "da/pubspec.yaml": "dependencies:\n  flutter:\n    sdk: flutter\n", "da/test/a_test.dart": "", "vide/go.mod": "module x\n"})}
    assert got == {'cd "a" && sh mvnw -B -q test', 'cd "b" && gradle test --console=plain', 'cd "php" && composer test', 'cd "php2" && php vendor/bin/phpunit',
                   'cd "rb" && bundle exec rspec --no-color', 'cd "sw" && swift test', 'cd "da" && flutter test'}


def test_make_seulement_sans_autre_outil(tmp_path):
    got = [g["command"] for g in fake(tmp_path, {"Makefile": "test:\n\tgo test ./...\n", "go.mod": "module x\n", "x_test.go": "package x\n", "bas/Makefile": "check: all\n", "var/Makefile": "test := 1\n"})]
    assert got == ["go test ./..."]


def test_paquets_installes_ignores(tmp_path):
    assert not fake(tmp_path, {"vendor/lib/go.mod": "module x\n", "vendor/lib/a_test.go": "package x\n", "third_party/gtest/CMakeLists.txt": "add_test(NAME a COMMAND a)\n"})


def test_ni_code_des_autres_ni_mesures_de_vitesse(tmp_path):
    bench = '<Project><ItemGroup><PackageReference Include="BenchmarkDotNet" /><PackageReference Include="xunit" /></ItemGroup></Project>'
    assert not fake(tmp_path, {"deps/lua/Makefile": "test:\n\ttrue\n", "external/x/go.mod": "module x\n", "external/x/a_test.go": "package x\n", "perf/Perf.csproj": bench})


def test_django(tmp_path):
    manage = "os.environ.setdefault('DJANGO_SETTINGS_MODULE', 'x')\n"
    got = [g["command"].split(" ", 1)[1] for g in fake(tmp_path, {"manage.py": manage, "app/tests.py": "", "app/autre/test_a.py": ""})]
    assert got == ["manage.py test --noinput"]
    (tmp_path / "pytest.ini").write_text("[pytest]\nDJANGO_SETTINGS_MODULE = x\n")
    assert "pytest" in detecter.all_groups(tmp_path)[0]["command"]


def test_meme_reglage_sous_windows_et_ailleurs(monkeypatch):
    monkeypatch.setattr(eco, "on_path", lambda n: n == "python")
    assert eco.adapted('cd "a" && sh mvnw -B test', True) == 'cd "a" && mvnw.cmd -B test'
    assert eco.adapted("gradlew.bat test", False) == "sh gradlew test"
    assert eco.adapted('"..\\.venv\\Scripts\\python.exe" -m pytest', False) == '"../.venv/bin/python" -m pytest'
    assert eco.adapted('"../.venv/bin/python" -m pytest', True) == '"..\\.venv\\Scripts\\python.exe" -m pytest'
    assert eco.adapted("python3 -m pytest", True) == "python -m pytest"
    monkeypatch.setattr(eco, "on_path", lambda n: n == "python3")
    assert eco.adapted("py -3 -m pytest", False) == "python3 -m pytest"


@pytest.mark.parametrize("path, removed, name", [
    ("src/test/java/ATest.java", ["  @Test", "  void adds() {"], "adds"), ("a_test.go", ["func TestAdd(t *testing.T) {"], "TestAdd"),
    ("src/lib.rs", ["    #[tokio::test]", "    async fn adds() {"], "adds"), ("test_calc.cpp", ["TEST(Calc, Adds) {"], "Calc, Adds"),
    ("src/test/kotlin/ATest.kt", ["    @Test", "    fun `adds two`() {"], "`adds two`"), ("spec/a_spec.rb", ["  it 'adds' do"], "adds"),
    ("tests/ATest.php", ["    public function testAdds(): void"], "testAdds"), ("Api.Tests/A.cs", ["    [Fact]", "    public async Task Adds()"], "Adds")])
def test_test_supprime(path, removed, name):
    assert name in dict(eco.static_problems({path: ([], removed)}, {}))["tests_removed"]


@pytest.mark.parametrize("path, line", [("a_test.go", '\tt.Skip("plus tard")'), ("src/lib.rs", "    #[ignore]"), ("test_a.cpp", "TEST(Calc, DISABLED_Adds) {"),
                                        ("test_a.cpp", "  GTEST_SKIP() << 1;"), ("src/test/java/ATest.java", "  @Disabled"), ("tests/ATest.php", "    $this->markTestSkipped('x');")])
def test_test_saute(path, line):
    assert "test_skipped" in dict(eco.static_problems({path: ([line], [])}, {}))


def test_code_ordinaire_sans_alerte():
    lines = ["void adds() {", "fn main() {", "int skip = 1;", "public void Save()", "list.skip(3)", "exit(1)"]
    assert not eco.static_problems({"src/test/java/Aide.java": (lines, lines[:1] + ["void other() {"]), "src/main.rs": (lines, ["fn old() {"])}, {})


@pytest.mark.parametrize("answers, kept", [([None, None, 0], 1), ([None] * 9, 0), ([1], 0)])
def test_premiere_compilation_longue(tmp_path, monkeypatch, answers, kept):
    here, left = project(tmp_path, {"Cargo.toml": "[package]\nname='a'\n", "src/lib.rs": "#[test]\nfn a() {}\n"}), list(answers)
    monkeypatch.setattr(installer.shutil, "which", lambda n: n)
    monkeypatch.setattr(installer, "execute", lambda c, r, n: (left.pop(0), ""))
    command, groups, refused, note = installer.find_tests(here)
    assert bool(command) == bool(kept) and len(refused) == 1 - kept
    assert len(answers) - len(left) <= 4


def test_cas_de_la_relecture(tmp_path):
    got = {g["command"] for g in fake(tmp_path, {"rb/Gemfile": "", "rb/Rakefile": "", "rb/test/test_foo.rb": "", "mk/Makefile": "lint test: a\n", "js/package.json": '{"scripts": {"test": 1}}'})}
    assert got == {'cd "rb" && bundle exec rake test', 'cd "mk" && make test'}


def test_cmake_dans_un_worktree(tmp_path):
    main = project(tmp_path / "a", {"CMakeLists.txt": "add_test(NAME a COMMAND a)\n"})
    subprocess.run(["git", "-C", str(main), "worktree", "add", "-q", str(tmp_path / "b"), "-b", "b"], check=True)
    command = detecter.all_groups(tmp_path / "b")[0]["command"]
    assert "worktrees/b/eco-build" in command and '".git/eco-build' not in command


def test_raison_d_un_echec():
    gradle = "> Task :checkKotlinGradlePluginConfigurationErrors SKIPPED\n\n* What went wrong:\nExecution failed for task ':compileKotlin'.\n> Unsupported class file\n* Try:\n> aide\n"
    assert installer.reason(gradle) == "Execution failed for task ':compileKotlin'. > Unsupported class file"
    assert installer.reason("a.c:3: error: boom\nmake: stop\n") == "a.c:3: error: boom" and installer.reason("un\ndeux\n") == "deux" and installer.reason("") == ""
