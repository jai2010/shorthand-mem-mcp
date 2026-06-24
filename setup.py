from setuptools import setup, find_packages

setup(
    name="shorthand-mem",
    version="2.0.0",
    description="Semantic compression MCP server for Claude — compress, recall, diff, merge",
    packages=find_packages(),
    python_requires=">=3.10",
    install_requires=[
        "anthropic>=0.25.0",
        "fastmcp>=0.4.0",
    ],
    entry_points={
        "console_scripts": [
            "shm-install=install:install",
        ],
    },
)
