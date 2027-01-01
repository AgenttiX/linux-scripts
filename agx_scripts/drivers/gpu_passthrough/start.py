"""Prepare the host for starting a virtual machine with GPU passthrough.

Based on the script by Joona Halonen
https://github.com/JoonaHa/Single-GPU-VFIO-Win10/blob/main/hooks/win10-vfio/prepare/begin/start.sh
"""

from agx_scripts.drivers.gpu_passthrough import utils
from agx_scripts.utils.root import require_root
from agx_scripts.utils.run import run


def main() -> None:
    """Reserve the memory, PCIe devices and CPUs for the virtual machine.

    If the host has no other Nvidia GPUs, the Nvidia drivers should also be unloaded before detaching the devices with
    ``modprobe -r nvidia_drm nvidia_modeset nvidia_uvm nvidia``.

    :raises SystemExit: if not run as root, if libvirt is not installed, or if there is not enough free memory
    """
    require_root()
    utils.require_virsh()
    utils.allocate_hugepages()
    utils.set_cpu_governor("performance")

    print("Detaching the PCIe devices from the host.")
    for address in utils.PCI_DEVICES:
        # If the VM is already running, the devices can't be detached.
        run(["virsh", "nodedev-detach", utils.nodedev_name(address)], check=False)

    print("Loading the VFIO kernel module.")
    run(["modprobe", "vfio-pci"])

    print("Isolating the pinned CPUs.")
    utils.set_allowed_cpus(utils.HOST_CPUS)
