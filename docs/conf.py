"""Sphinx configuration for the RAG ENSAM Université documentation."""

import os
import sys

# If extensions (or modules to document with autodoc) are in another directory,
# add these directories to sys.path here.
sys.path.insert(0, os.path.abspath("../backend"))

project = "RAG ENSAM Université"
copyright = "2026, ENSAM Université"
author = "ENSAM Université"
release = "0.2.0"

extensions = [
    "sphinx.ext.todo",
]

templates_path = ["_templates"]
exclude_patterns = ["_build", "Thumbs.db", ".DS_Store", "uml"]

language = "en"

html_theme = "sphinx_rtd_theme"
html_static_path = []
html_title = "RAG ENSAM Université Documentation"

todo_include_todos = True
