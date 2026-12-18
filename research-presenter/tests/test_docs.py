"""Docs stay in step with the code: the build-workflow example runs, the module docstrings list the API."""
from pathlib import Path
import re
import sys
import tempfile
import unittest
import zipfile

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
import animation_builder as ab  # noqa: E402
import equation_builder as eb  # noqa: E402


class DocTests(unittest.TestCase):
    def test_build_workflow_example_runs(self):
        md = (ROOT / 'build-workflow.md').read_text()
        code = re.search(r'```python\n(.*?)```', md, re.S).group(1)
        code = '\n'.join(line[2:] if line.startswith('  ') else line for line in code.splitlines())
        with tempfile.TemporaryDirectory() as d:
            dst = Path(d) / 'out.pptx'
            exec(code, {'src': ROOT / 'template.pptx', 'dst': dst, 'slide_number': 4})
            xml = zipfile.ZipFile(dst).read(eb.slide_part_names(dst)[3])
        self.assertEqual(len(ab.summarize(xml)), 1)

    def test_docstrings_name_every_public_function(self):
        for mod, names in ((eb, ['r', 'op', 'text_run', 'prose', 'vec', 'group', 'sub', 'sup', 'subsup', 'frac', 'integral',
                                 'summation', 'delim', 'hat', 'bar', 'vec_arrow', 'append_equation_to_slide_xml',
                                 'append_mixed_to_slide_xml', 'patch_slide_in_pptx']),
                           (ab, ['appear', 'fade', 'wipe', 'Sequence', 'set_timing', 'summarize'])):
            for n in names:
                self.assertTrue(callable(getattr(mod, n)), n)
                self.assertRegex(mod.__doc__, r'\b%s\(' % n, '%s.%s missing from its docstring' % (mod.__name__, n))


if __name__ == '__main__':
    unittest.main()
