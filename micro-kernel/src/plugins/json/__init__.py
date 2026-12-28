import json
from pathlib import Path

from core.interface import InputInterface, OutputInterface, Support
from core.registory import Interfaces


class JsonSupport(Support):
    def support(self, value:str|None = None, path:Path|None = None):
        try:
            if value and path is None:
                data = json.loads(value)
            elif value is None and path:
                with path.open("r", encoding="utf-8") as f:
                    data  = json.load(f)
            if data:
                return True
            return False
        except Exception:
            return False


class JsonInput(InputInterface):
    def from_standard_input(self, data:str) -> list[dict[str, str|int]]:
        return json.loads(data)

    def from_file(self, path:Path) -> list[dict[str, str|int]]:
        with path.open("r", encoding="utf-8") as f:
            return json.load(f)


class JsonOutput(OutputInterface):
    def to_standard_output(self, data:list[dict[str, str|int]]) -> None:
        print(json.dumps(data))

    def to_file(self, data:list[dict[str, str|int]], output_file_path:Path) -> None:
        with output_file_path.open("w", encoding="utf-8") as f:
            json.dump(data, f, indent=4)


interfaces = Interfaces(
    registory_name="json",
    support=JsonSupport(),
    input=JsonInput(),
    output=JsonOutput()
    )