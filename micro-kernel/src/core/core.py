from pathlib import Path

from core.registory import PluginRegistory



class Core:
    def __init__(self, registory:PluginRegistory):
        self._registory = registory

    def call(
            self,
            output_format: str,
            input_file: Path | None = None,
            value: str | None = None,
            output_file_path: Path | None = None
        ):
        plugins = self._registory.list_plugins()

        input_plugin = None
        output_plugin = self._registory.provide(register_name=output_format)

        for plugin in plugins:
            plugin_interfaces = self._registory.provide(plugin)

            print(f"plugin: {plugin}")
            if not plugin_interfaces.support.support(value=value, path=input_file):
                continue

            input_plugin = plugin_interfaces
            break

        if value:
            basic_data = input_plugin.input.from_standard_input(data=value)
        else:
            basic_data = input_plugin.input.from_file(path=input_file)

        if output_file_path:
            output_plugin.output.to_file(data=basic_data, output_file_path=output_file_path)
        else:
            output_plugin.output.to_standard_output(data=basic_data)

        return
