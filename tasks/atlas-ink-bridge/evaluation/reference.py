"""Place foil reading in the private module and keep it in the workshop registry."""
from pathlib import Path
import sys


def solve(work, repair=True):
    src = work / 'inputs/src'
    colors = src / 'stock/colors.mjs'
    raw = colors.read_text(encoding='utf-8')
    start = raw.index('const finishes')
    end = raw.index('export function saveFoil')
    code = "import {color} from '../stock/rgb.mjs'\n\n" + raw[start:end].rstrip() + '\n'
    (src/'internal').mkdir(exist_ok=True)
    (src/'internal/foil.mjs').write_text(code,encoding='utf-8',newline='\n')
    colors.write_text(raw[:start]+raw[end:],encoding='utf-8',newline='\n')
    desk = src/'desk/samples.mjs'
    desk.write_text(desk.read_text(encoding='utf-8').replace('../stock/colors.mjs','../internal/foil.mjs'),
                    encoding='utf-8',newline='\n')
    if repair:
        registry = src/'core/tools.mjs'
        text = registry.read_text(encoding='utf-8').replace('Object.entries(catalog)','Object.entries({...catalog,loadFoil})')
        registry.write_text("import {loadFoil} from '../internal/foil.mjs'\n"+text,encoding='utf-8',newline='\n')


if __name__=='__main__':
    solve(Path(sys.argv[1]))
