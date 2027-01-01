"""Scripts for passing a GPU through to a virtual machine.

- ``setup.py``: install the udev rules that remove the PCIe devices from the host.
- ``start.py``: prepare the host for the virtual machine.
- ``stop.py``: return the resources of the virtual machine to the host.

The PCIe addresses, CPU cores and the amount of memory are configured in ``utils.py``.
The PCIe addresses are also in ``40-passthrough.rules``.

Run with ``gpu-passthrough {setup,start,stop}``
or ``python3 -m agx_scripts.drivers.gpu_passthrough {setup,start,stop}``.
See ``README.md`` for setting up the virtual machine.
"""
