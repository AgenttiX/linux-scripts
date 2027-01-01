# Linux scripts
![CI](https://github.com/AgenttiX/linux-scripts/workflows/CI/badge.svg)
![CodeQL](https://github.com/AgenttiX/linux-scripts/workflows/CodeQL/badge.svg)
[![codecov](https://codecov.io/gh/AgenttiX/linux-scripts/branch/master/graph/badge.svg?token=SUMWHTQJW8)](https://codecov.io/gh/AgenttiX/linux-scripts)

This repository contains some GNU/Linux scripts I've found useful.
For my Linux instructions, please see my website at [agx.fi](https://agx.fi/).

## Repository structure
- `agx_scripts`: Directories that contain Python scripts. This is a Python package,
  which can be built as the wheel `agx-scripts` with `uv build`.
  - `android`: Scripts for working with Android devices. Firmware flashing, backup, app installation etc.
  - `audio`: Audio configs and scripts.
    `python3 -m agx_scripts.audio` installs the PipeWire config for low latency audio.
    `pipewire.py` and `pulseaudio.py` select the default audio devices.
  - `crypto`: Cryptocurrency mining
  - `drivers`: Scripts for installing and configuring drivers.
  - `dualshock`: Configures DualShock 3 and 4 controllers
  - `floppy`: Scripts for floppy disks.
    `backup.py` creates images of floppies with ddrescue, extracts their files and lists them in `~/floppy-backup/`.
    It formats each floppy automatically, if all of its sectors were read, and otherwise asks first.
    `format.py` formats a floppy, tests it for bad blocks and creates a FAT file system on it.
    Run them as a normal user with the path of the drive, e.g. `./agx_scripts/floppy/backup.py /dev/sdb`.
  - `frame`: Scripts for the Steam Frame VR headset.
    `python3 -m agx_scripts.frame` sets the Wi-Fi regulatory domain, as otherwise the 6 GHz channels of
    the Steam Frame wireless adapter are disabled, and it may not find the hidden network of the headset.
    It also disables Wi-Fi power saving for the adapter, as it can cause packet loss and stutter in the video stream.
    Run with `--status` to only print the current state.
  - `git`: Git configs and scripts, e.g. `pull.py` for pulling all repositories in `~/Git`.
    Run it with `uv run git-pull`.
  - `gpu`: Scripts for installing and fixing Nvidia CUDA, AMD ROCm and GPU firmware.
    Use `agx_scripts/sysinfo/gpu.py` for printing the details of the GPUs.
  - `gpu_passthrough`: Configures the host for passing a GPU through to a virtual machine.
    Run with `uv run gpu-passthrough {setup,start,stop}`.
  - `image`: Scripts for converting and renaming images
  - `install`: Software installation for Ubuntu-based systems. Includes also Flatpak, Snap and asdf.
    Run `./agx_scripts/install/install.py` (or `python3 -m agx_scripts.install`) as a normal user.
    It runs `./agx_scripts/install/install_sudo.py` with sudo.
    Add `--sources` to configure the apt repositories as well, e.g. on the first run.
    `fix_ubuntu_firefox.sh` replaces the Firefox snap with the package from the Mozilla PPA.
  - `ipmi`: Scripts for managing servers with IPMI.
    `fix_fans.py` fixes the fans ramping up and down on Supermicro motherboards.
  - `kde`: KDE Plasma configuration scripts.
    `fix_wobbly_windows.py` disables the Wobbly Windows effect persistently,
    and `monitors.py` switches the monitors between the computer and the TV.
  - `librenms`: LibreNMS configs
  - `maintenance`: General system maintenance: updates, cleaning, security scans, TRIM etc.
    Run `./agx_scripts/maintenance/__main__.py` (or `python3 -m agx_scripts.maintenance`) as a normal user.
    It runs `./agx_scripts/maintenance/sudo.py` with sudo for the steps that require root privileges.
    Run with `--help` to see the options, e.g. `--deep` for deep cleaning.
    `kernel_remover.py` removes old kernel versions, `fix_boot_issues.sh` repairs packages and the boot configuration,
    and `kubuntu_release_upgrade.sh` upgrades to a new Kubuntu release with proper logging.
  - `media`: Scripts for downloading and processing media.
    `yt-dlp-playlist` saves the data of a playlist as text and JSON files without downloading the videos.
  - `pgp`: PGP configs and utilities, e.g. converting ASCII-armored keys to the binary format
  - `pycharm`: PyCharm configuration. `python3 -m agx_scripts.pycharm` sets the JVM options of the latest PyCharm version.
    Add `--fix-ssh` to also install a desktop entry that starts PyCharm Professional with access to the SSH agent.
  - `samba`: Scripts for configuring a Samba Active Directory domain member.
    `configure.py REPO` installs Samba with the configs in `../REPO/samba/`, `configure_pki.py` configures
    certificate enrollment from AD CS, and `fix.py` updates the group policies and shows the current configs.
    Run these with sudo. `list_user_email_addresses.py` lists the email addresses of the users who have logged in with SSH.
  - `security`: Scripts for configuring security features and erasing disks.
    `erase_and_check_hdd.py`, `erase_and_check_usb.py`, `erase_nvme_ssd.py` and `erase_sata_ssd.py`
    erase disks of the respective types. They refuse to erase disks that are in use, and ask for a confirmation.
    `erase_and_check_hdd.py` saves its results in `reports/hdd/`. Run it as a normal user, and the others with sudo.
    `clear_history.py` clears the history of the current user, `firewall.py` configures UFW,
    `secure_boot_dkms.py` configures the Secure Boot keys for DKMS kernel modules,
    `banner/` configures the login banner of the SSH server,
    and `unattended_upgrades/` configures automatic updates.
  - `ssh`: SSH configs and scripts.
    `configure_ssh.py private-scripts` configures the SSH client with the configs of this directory
    and the private configs in `../private-scripts/ssh/`.
    `configure_sshd.py` installs and configures the SSH server with key-based login only. Run it with sudo.
    `config.d/` is linked to `~/.ssh/config.d/`,
    and `openssh10.conf` and `openssh10-crypto.conf` to `~/.ssh/` on systems with OpenSSH 10.0 or newer.
    `setup_agent.sh` adds the SSH keys to the agent, and is run at startup by `agx-user-startup.sh`.
  - `startup`: startup scripts. ` agx_startup.py` is run as root by `agx-startup.service`,
    and `agx-user-startup.sh` is run by `agx-user-startup.desktop` as the current user.
  - `sysinfo`: Prints the hardware and OS details needed for a performance testing report.
    Run `./agx_scripts/sysinfo/__main__.py` (or `python3 -m agx_scripts.sysinfo`).
    Add `--json` for JSON output and a file name to save it.
    Run with sudo to get the RAM details that are not available without root access.
    `agx_scripts/sysinfo/dump.py` saves the raw output of various system information tools for `agx_scripts/testing/report.py`.
    Run `./agx_scripts/sysinfo/gpu.py` to print the details of the GPUs and monitors,
    `./agx_scripts/sysinfo/ram.py` to print the details of the RAM (add `--ecc` for the ECC errors),
    `./agx_scripts/sysinfo/iommu.py` to list the IOMMU groups and their devices,
    and `./agx_scripts/sysinfo/storage.py` to print the hdparm, SMART and RAID details of the storage devices.
    `uv run per-user-usage` prints the CPU, RAM and GPU usage of each user.
  - `testing`: Performance and reliability testing scripts.
    Run `./agx_scripts/testing/report.py` (or `uv run -m agx_scripts.testing.report`) as a normal user to collect system information
    and the results of the Lynis and LinPEAS security scanners to `reports/report/`,
    and to compress them to `reports/report_TIMESTAMP.7z`.
    Add `--no-security` to skip the scanners and `--no-report` to skip creating the archive.
    Run `./agx_scripts/testing/security.py` to run only the security scanners.
    `perftest.py` runs performance benchmarks, `disks.py` starts long SMART tests on all storage devices,
    `stability.py` tests the CPU and RAM, and `f3.py` tests the capacity and integrity of flash memory.
  - `thinkpad_t480`: Configuration script for the Lenovo ThinkPad T480
  - `utils`: Shared Python utilities for the scripts, e.g. `run.py` for running commands and `download.py`
  - `video`: Scripts for processing videos.
    `uv run trim-video` cuts a part of a video, and `uv run fix-rotation` fixes wrong rotation metadata.
  - `virtualbox`: VirtualBox maintenance scripts
  - `wacom`: Custom script for configuring Wacom tablets.
     Requires X11 and doesn't work on Wayland.
     Use Kubuntu's settings GUI or the configs in `opentabletdriver/` instead.
  - `wifi`: Scripts for configuring Wi-Fi, both for this boot and persistently.
    `set_regdomain.py` sets the regulatory domain, as some adapters have most of their 5 and 6 GHz channels restricted without it.
    `disable_powersave.py` disables power saving for the given interfaces, as Ubuntu enables it by default.
    Run with `--status` to only print the regulatory domains and the channel availability, or the power saving state.
  - `wwan`: Configures the integrated WWAN modem of ThinkPad laptops. Run with `python3 -m agx_scripts.wwan`.
  - `x11`: X.Org configs. Run `python3 -m agx_scripts.x11` as root to install them.
- `backup`: Backup scripts
- `games`: Scripts for installing and configuring games and emulators
- `i3`: i3 window manager configs
- `iperf`: Scripts for measuring network performance
- `luks-tpm`: Scripts for unlocking LUKS encrypted volumes with TPM
- `neovim`: Neovim configs
- `obs-studio`: OBS Studio configs
- `opentabletdriver`: Graphics tablet driver configs
- `physics`: Scripts for installing and configuring various software for physics research
- `proxmox`: Proxmox hypervisor configs
- `tests`: Unit tests for the scripts in this repository
- `tmux`: tmux terminal multiplexer configs
- `usbip`: USB/IP configs for passing USB devices over IP
- `vscodium`: VSCodium configs for e.g. SSH remoting
- `wireguard`: WireGuard configs, e.g. autostart script
- `xournalpp`: Xournal++ configs. Symlinked to Xournal++'s config directory.
- `zsh`: zsh configs, e.g. `zsh/.zshrc`, which is symlinked to `~/.zshrc`,
  and `zsh/custom/`, which contains custom zsh commands.

## Configs
These can be symlinked to `~/` where needed.
- `.bashrc`: Bash configuration that switches to zsh.
  For environments where it's not possible to change the login shell with `chsh`.
- `.gdbinit`: GDB (GNU Debugger) config
- `.profile`: Config for login shells
- `.xprofile`: Config for X11 sessions

## Python environment
The Python dependencies are managed with [uv](https://docs.astral.sh/uv/).
Run `uv sync` to create the virtual environment in `.venv/`,
and `uv run pytest` to run the unit tests.
Run `uv sync --extra yt-dlp` to also install [yt-dlp](https://github.com/yt-dlp/yt-dlp) and its optional dependencies.

## Licensing
[![FOSSA Status](https://app.fossa.com/api/projects/custom%2B5825%2Fgit%40github.com%3AAgenttiX%2Flinux-scripts.git.svg?type=large)](https://app.fossa.com/projects/custom%2B5825%2Fgit%40github.com%3AAgenttiX%2Flinux-scripts.git?ref=badge_large)
