"""Return the resources to the host after stopping a virtual machine with GPU passthrough.

Based on the script by Joona Halonen
https://github.com/JoonaHa/Single-GPU-VFIO-Win10/blob/main/hooks/win10-vfio/release/end/revert.sh
"""

from agx_scripts.drivers.gpu_passthrough import utils
from agx_scripts.utils.root import require_root
from agx_scripts.utils.run import run


def main() -> None:
    """Return the PCIe devices, memory and CPUs to the host.

    If the Nvidia drivers were unloaded before starting the virtual machine, they should be loaded again with
    ``modprobe -a nvidia_drm nvidia_modeset nvidia_uvm nvidia``.

    :raises SystemExit: if not run as root or if libvirt is not installed
    """
    require_root()
    utils.require_virsh()

    print("Reattaching the PCIe devices to the host.")
    for address in utils.PCI_DEVICES:
        run(["virsh", "nodedev-reattach", utils.nodedev_name(address)])

    print("Freeing the huge pages.")
    utils.free_hugepages()
    utils.set_cpu_governor(utils.default_cpu_governor())

    print("Re-enabling all CPUs for the host.")
    utils.set_allowed_cpus(utils.ALL_CPUS)
