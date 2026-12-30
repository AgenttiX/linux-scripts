# SSH configs
As of 2026-12, these are the default SSH versions on these platforms:
- Git for Windows: OpenSSH 10.6p1
- OpenWRT 25.12: OpenSSH 10.6p2
- SSHFS-Win 2021 (3.5.20357): OpenSSH 8.4p1
  - The bundled OpenSSH does not include a shell, and therefore cannot parse `Match exec` blocks. 
- Ubuntu 24.04.5: OpenSSH 9.6p1
- Ubuntu 26.04: OpenSSH 10.2p1
- Windows 11: OpenSSH_for_Windows_9.5p2
