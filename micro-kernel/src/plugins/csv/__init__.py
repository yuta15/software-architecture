import sys
import csv
from io import StringIO
from pathlib import Path

from core.interface import InputInterface, OutputInterface, Support
from core.registory import Interfaces


class CsvSupport(Support):
    def support(
        self,
        value: str | None = None,
        path: Path | None = None,
    ) -> bool:
        if value is not None and path is None:
            data = value
        elif value is None and path is not None:
            data = path.read_text(encoding="utf-8")
        else:
            return False

        try:
            dialect = csv.Sniffer().sniff(
                data,
                delimiters=",\t",
            )
            return dialect.delimiter == ","
        except csv.Error:
            return False


class CsvInput(InputInterface):
    def from_standard_input(self, data) -> list[dict[str, str|int]]:
        return list(csv.DictReader(StringIO(data)))

    def from_file(self, path) -> list[str, str|int]:
        with path.open("r", encoding="utf-8", newline="") as f:
            return list(csv.DictReader(f))


class CsvOutput(OutputInterface):
    def to_standard_output(self, data:list[dict[str, str|int]]) -> None:
        writer = csv.DictWriter(
            sys.stdout,
            fieldnames=data[0].keys(),
            lineterminator="\n",
        )
        writer.writeheader()
        writer.writerows(data)

    def to_file(self, data, output_file_path:Path) -> None:
        with output_file_path.open("w", encoding="utf-8", newline="") as f:
            writer = csv.DictWriter(
                f,
                fieldnames=data[0].keys(),
                lineterminator="\n",
            )
            writer.writeheader()
            writer.writerows(data)



interfaces = Interfaces(
    registory_name="csv",
    support=CsvSupport(),
    input=CsvInput(),
    output=CsvOutput()
    )