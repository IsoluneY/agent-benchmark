import sys
from pathlib import Path


def solve(root, partial=False):
    def edit(name, old, new):
        path = root/'inputs/src'/name
        text = path.read_text(encoding='utf-8')
        assert old in text
        path.write_text(text.replace(old,new),encoding='utf-8',newline='\n')

    edit('codecs/quantities.mjs','return n\n}',"return { grams: n, unit: m[3].toLowerCase() }\n}")
    for arg in ('weight','changes.weight'):
        edit('desk/order.mjs',f'readMass({arg})',f'readMass({arg}).grams')
    if not partial:
        edit('exchange/dictionary.mjs','return fn\n',"""return name === 'Mass' ? value => fn(value).grams : fn
""")
    edit('paper/names.mjs','names.set(key.slice(4).toUpperCase(), value)',
         "names.set(key.slice(4).toUpperCase(), key === 'readMass' ? text => value(text).grams : value)")


if __name__=='__main__':
    solve(Path(sys.argv[1]))
