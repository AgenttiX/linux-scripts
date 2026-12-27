"""Information about disks and mounts.

Only the Python standard library is used, as this is also run with the system Python as root.
"""

from agx_scripts.utils.misc import print_info
from agx_scripts.utils.run import run


class MountInfo:
    """Information about the filesystem mount that contains a given path."""

    def __init__(self, path: str) -> None:
        """Get the mount information with findmnt.

        :param path: path within the mount
        """
        line = run(["findmnt", "--target", path], get_output=True, print_output=False)[1][1]
        data = line.split()
        self.mountpoint: str = data[0]
        self.partition: str = data[1]
        self.partition_type: str = data[2]
        options = data[3].split(",")
        self.options: dict[str, str | bool] = {}
        for opt in options:
            if "=" in opt:
                split = opt.split("=")
                self.options[split[0]] = split[1]
            else:
                self.options[opt] = True

    @property
    def device(self) -> str:
        """Name of the parent block device of the mounted partition."""
        return run(["lsblk", "-no", "pkname", self.partition], get_output=True, print_output=False)[1][0]


class DiskInfo:
    """Information about a block device."""

    def __init__(self, device: str) -> None:
        """Create a disk info object.

        :param device: device name with or without the "/dev/" prefix
        """
        self.device: str = device.removeprefix("/dev/")

    @property
    def model(self) -> str:
        """Model name of the device."""
        with open(f"/sys/block/{self.device}/device/model") as file:
            return file.read().rstrip()

    @property
    def vendor(self) -> str:
        """Vendor name of the device."""
        with open(f"/sys/block/{self.device}/device/vendor") as file:
            return file.read().rstrip()

    def lsblk(self) -> None:
        """Print the device information with lsblk."""
        run(["lsblk", f"/dev/{self.device}"])

    def print(self) -> None:
        """Print the vendor and model of the device."""
        text = f"Vendor: {self.vendor}, model: {self.model}"
        print_info(text)
