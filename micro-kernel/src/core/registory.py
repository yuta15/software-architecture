from dataclasses import dataclass

from core.interface import InputInterface, OutputInterface, Support


@dataclass
class Interfaces:
    registory_name: str
    support: Support
    input: InputInterface
    output: OutputInterface


class PluginRegistory:
    def __init__(self):
        self._regisotry = {}

    def register(self, interfaces: Interfaces) -> None:
        if not interfaces.registory_name in self._regisotry:
            self._regisotry[interfaces.registory_name] = interfaces
            return
        raise ValueError("Already exists")

    def list_plugins(self) -> list[str]:
        return list(self._regisotry.keys())

    def provide(self, register_name: str) -> Interfaces:
        if register_name in self._regisotry:
            return self._regisotry[register_name]
        raise ValueError(f"Unknown plugins {register_name}")