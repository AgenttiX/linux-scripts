"""Tests for ./agx_scripts/image/fix_imagemagick_permissions.py."""

import pathlib
import tempfile
import unittest

from agx_scripts.image import fix_imagemagick_permissions as fix

POLICY = """<policymap>
  <policy domain="coder" rights="none" pattern="PS" />
  <policy domain="coder" rights="{rights}" pattern="PDF" />
</policymap>
"""


class FixImageMagickPermissionsTestCase(unittest.TestCase):
    """Tests for editing the ImageMagick policies."""

    def test_allow_pdf(self) -> None:
        """Check that only the PDF policies are changed, and that the change is idempotent."""
        with tempfile.TemporaryDirectory() as temp_dir:
            directory = pathlib.Path(temp_dir)
            paths = [directory / f"ImageMagick-{version}" / "policy.xml" for version in (6, 7)]
            for path, rights in zip(paths, ("none", "read|write"), strict=True):
                path.parent.mkdir()
                path.write_text(POLICY.format(rights=rights))
            assert fix.allow_pdf(directory) == paths[:1]
            assert fix.allow_pdf(directory) == []
            for path in paths:
                assert path.read_text() == POLICY.format(rights="read|write")
