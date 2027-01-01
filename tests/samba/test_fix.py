"""Tests for ./agx_scripts/samba/fix.py and ./agx_scripts/samba/utils.py."""

import contextlib
import io
import os
import unittest
from unittest import mock

from agx_scripts.samba import fix, utils


class FixTestCase(unittest.TestCase):
    """Tests for updating the group policies and showing the configs. No commands are run."""

    def test_main(self) -> None:
        """The policies are both applied and shown, and the missing tools are skipped."""
        run = mock.Mock(return_value=1)
        with (
            mock.patch.object(os, "geteuid", return_value=0),
            mock.patch.object(fix, "run_interactive", run),
            mock.patch.object(fix, "tool_exists", side_effect=lambda name: name != "getcert"),
            mock.patch.object(utils, "run_cmd", return_value="Build\n   HAVE_LIBACL\n   HAVE_X\n"),
            mock.patch.object(utils, "run_interactive", run),
            contextlib.redirect_stdout(io.StringIO()) as stdout,
        ):
            fix.main()
        assert "support:\nHAVE_LIBACL\nSamba" in stdout.getvalue()
        assert [" ".join(call.args[0]) for call in run.call_args_list] == [
            "testparm --suppress-prompt",
            "samba-gpupdate --machine-pass",
            "samba-gpupdate --machine-pass --rsop",
            "wbinfo --ping-dc",
            "klist",
        ]
        assert all(call.kwargs == {"check": False} for call in run.call_args_list)
