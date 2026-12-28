from abc import ABC, abstractmethod
from pathlib import Path


class PluginException(Exception):
    pass


class Support(ABC):
    @abstractmethod
    def support(self, value:str | None = None, path:Path | None = None) -> bool:...



class InputInterface(ABC):
    @abstractmethod
    def from_standard_input(self, data:str) -> list[dict[str, int|str]]:
        """
        出力するためのメソッド
        """
        pass

    @abstractmethod
    def from_file(self, path:Path) -> list[dict[str, int|str]]:
        """
        Fileから読み込むケース
        """
        pass

    
class OutputInterface(ABC):
    @abstractmethod
    def to_standard_output(self, data:list[dict[str, int|str]]) -> None:
        """
        標準出力するためのインターフェース
        """
        pass

    @abstractmethod
    def to_file(self, data:list[dict[str, int|str]], output_file_path:Path) -> None:
        """
        ファイルに出力するためのインターフェース
        """
        pass