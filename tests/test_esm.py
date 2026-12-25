import tempfile
import unittest
from pathlib import Path

from benchmark.esm import probe


class JsGradingTests(unittest.TestCase):
    def test_local_modules_and_independent_contexts(self):
        with tempfile.TemporaryDirectory() as d:
            root = Path(d)
            (root/'widget').mkdir()
            (root/'widget/total.mjs').write_text(
                "import {x} from '../value.mjs'; export const total = x + 1",encoding='utf-8')
            (root/'value.mjs').write_text("export const x = 41",encoding='utf-8')
            observed = probe(root, {
                'first': "import {total} from './widget/total.mjs'; globalThis.tmp=total; export default tmp===42",
                'fresh': "export default typeof tmp === 'undefined' && typeof process === 'undefined'",
                'no_host': "import * as fs from 'node:fs'; export default true",
                'no_parent': "import '../outside.mjs'; export default true",
                'throw': "throw new Error('bad data')",
                'number': "export default 1",
                'last': "export default true",
            })
            self.assertEqual(observed, {
                'first': True, 'fresh': True, 'no_host': False, 'no_parent': False,
                'throw': False, 'number': False, 'last': True,
            })


if __name__=='__main__':
    unittest.main()
