import typer

from pathlib import Path

from core.registory import PluginRegistory
from core.core import Core
from plugins import csv, tsv, json


app = typer.Typer()


registory = PluginRegistory()

registory.register(csv.interfaces)
registory.register(tsv.interfaces)
registory.register(json.interfaces)

core = Core(registory=registory)


@app.command()
def tx(
    output_format: str,
    value: str | None = None,
    input_file: Path | None = None,
    output_file_path: Path | None = None
    ):
    core.call(
        output_format=output_format,
        input_file=input_file,
        value=value,
        output_file_path=output_file_path
    )