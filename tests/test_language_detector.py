import pytest

from app.services.language_detector import detect_language


@pytest.mark.parametrize(
    "filename, expected",
    [
        ("questions.yml", "YAML"),
        ("config.yaml", "YAML"),
        ("package.json", "JSON"),
        ("settings.jsonc", "JSON"),
        ("README.md", "Markdown"),
        ("pyproject.toml", "TOML"),
        ("settings.xml", "XML"),
        ("Dockerfile", "Dockerfile"),
        ("Makefile", "Makefile"),
        (".gitignore", "Git Ignore"),
        (".env.example", "Environment"),
        ("LICENSE", "Plain Text"),
        ("MAIN.PY", "Python"),
        ("Component.TSX", "TypeScript"),
        ("script.sh", "Shell"),
        ("Player.cs", "C#"),
        ("unknown.xyz", "Unknown"),
        ("docs/config.yml", "YAML"),
        ("CMakeLists.txt", "CMake"),
        ("data.csv", "CSV"),
    ],
)
def test_expanded_language_detection(filename, expected):
    assert detect_language(filename) == expected
