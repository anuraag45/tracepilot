from pathlib import Path
from xml.etree import ElementTree

from research.experiments import write_json


def main():
    coverage = ElementTree.parse("data/coverage.xml").getroot()
    write_json(Path("results/coverage.json"), {
        "scope": ["app", "research"],
        "line_rate": float(coverage.attrib["line-rate"]),
        "lines_covered": int(coverage.attrib["lines-covered"]),
        "lines_valid": int(coverage.attrib["lines-valid"]),
    })


if __name__ == "__main__":
    main()
