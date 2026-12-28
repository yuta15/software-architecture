import csv
from io import StringIO
from pathlib import Path

from core.interface import InputInterface, OutputInterface, PluginException, Support
from core.registory import Interfaces


class TsvSupport(Support):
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
                delimiters="\t",
            )
            return dialect.delimiter == "\t"
        except csv.Error:
            return False


class TsvInput(InputInterface):
    def from_standard_input(self, data:list[dict[str, str|int]]):
        return list(csv.DictReader(StringIO(data), delimiter="\t"))

    def from_file(self, path:Path|None = None):
        with path.open(encoding="utf-8", newline="") as f:
            return list(csv.DictReader(f, delimiter="\t"))


class TsvOutput(OutputInterface):
    def to_standard_output(self, data) -> None:
        with StringIO(newline="") as buffer:
            writer = csv.DictWriter(buffer, fieldnames=data[0].keys(), delimiter="\t")
            writer.writeheader()
            writer.writerows(data)
            print(buffer.getvalue())

    def to_file(self, data, output_file_path) -> None:
        with output_file_path.open("w", encoding="utf-8", newline="") as f:
            writer = csv.DictWriter(f, fieldnames=data[0].keys(), delimiter="\t")
            writer.writeheader()
            writer.writerows(data)


interfaces = Interfaces(
    registory_name="tsv",
    support=TsvSupport(),
    input=TsvInput(),
    output=TsvOutput()
    )
