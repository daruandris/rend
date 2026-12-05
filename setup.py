from pathlib import Path

from setuptools import setup
from setuptools.command.bdist_wheel import bdist_wheel


class WindowsWheel(bdist_wheel):
    """Tag a wheel that carries the Windows x64 search executable."""

    def finalize_options(self):
        super().finalize_options()
        self.root_is_pure = False

    def get_tag(self):
        return "py3", "none", "win_amd64"


if Path(__file__).with_name("src").joinpath("rend", "_bin", "rsr.exe").is_file():
    setup(cmdclass={"bdist_wheel": WindowsWheel})
else:
    setup()
