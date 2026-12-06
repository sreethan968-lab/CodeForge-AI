"""Language and file format detection based on file extensions."""

from pathlib import Path


LANGUAGE_MAP = {
    # Programming languages
    ".py": "Python",
    ".pyi": "Python",
    ".js": "JavaScript",
    ".jsx": "JavaScript",
    ".mjs": "JavaScript",
    ".cjs": "JavaScript",
    ".ts": "TypeScript",
    ".tsx": "TypeScript",
    ".cs": "C#",
    ".java": "Java",
    ".cpp": "C++",
    ".cc": "C++",
    ".cxx": "C++",
    ".c": "C",
    ".h": "C/C++ Header",
    ".hpp": "C++",
    ".go": "Go",
    ".rs": "Rust",
    ".rb": "Ruby",
    ".php": "PHP",
    ".swift": "Swift",
    ".kt": "Kotlin",
    ".kts": "Kotlin",
    ".lua": "Lua",
    ".dart": "Dart",
    ".gd": "GDScript",
    ".r": "R",

    # Web development
    ".html": "HTML",
    ".htm": "HTML",
    ".css": "CSS",
    ".scss": "SCSS",
    ".sass": "Sass",
    ".vue": "Vue",
    ".svelte": "Svelte",

    # Configuration and data formats
    ".json": "JSON",
    ".jsonc": "JSON",
    ".yaml": "YAML",
    ".yml": "YAML",
    ".xml": "XML",
    ".toml": "TOML",
    ".ini": "INI",
    ".cfg": "Configuration",
    ".csv": "CSV",
    ".env": "Environment",

    # Documentation
    ".md": "Markdown",
    ".markdown": "Markdown",
    ".rst": "reStructuredText",
    ".txt": "Plain Text",

    # Scripts and databases
    ".sql": "SQL",
    ".sh": "Shell",
    ".bash": "Shell",
    ".zsh": "Shell",
    ".ps1": "PowerShell",
    ".bat": "Batch",
    ".cmd": "Batch",
}


FILENAME_MAP = {
    "dockerfile": "Dockerfile",
    "makefile": "Makefile",
    "cmakelists.txt": "CMake",
    ".gitignore": "Git Ignore",
    ".dockerignore": "Docker Ignore",
    ".editorconfig": "EditorConfig",
    ".env": "Environment",
    ".env.example": "Environment",
    "license": "Plain Text",
}


def detect_language(file_path: str | Path) -> str:
    path = Path(file_path)
    filename = path.name.lower()

    if filename in FILENAME_MAP:
        return FILENAME_MAP[filename]

    return LANGUAGE_MAP.get(
        path.suffix.lower(),
        "Unknown",
    )
