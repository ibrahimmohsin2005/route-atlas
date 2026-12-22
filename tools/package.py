"""Build the private course copy without environments, runtime logs or unrelated files."""
from pathlib import Path
from hashlib import sha256
import re
from zipfile import ZipFile, ZIP_DEFLATED

root = Path(__file__).resolve().parents[1]
out = root / 'release' / 'Route_Atlas_Local.zip'
folders = ['src', 'space', 'tools', 'tests', 'notebooks', 'docs', 'data', 'artifacts',
           'web/src', 'web/public', 'web/tests', 'course']
files = ['package.json', 'web/dev.mjs', 'web/build-hf.mjs', 'README.md', 'requirements.txt', 'IMPLEMENTATION_PLAN.md', '.gitignore',
         'web/package.json', 'web/package-lock.json', 'web/tsconfig.json', 'web/index.html',
         'web/vite.config.ts', 'design/route-atlas-globe.png', 'design/route-atlas-globe-mobile.png',
         'design/globe-prompts.md', 'Route_Atlas_Paper_Proposal.pdf', 'Route_Atlas_Plan.pdf',
         'web/print-guide.mjs']
required = ['artifacts/frontend/index.html', 'artifacts/release/space/release.json',
            'artifacts/release/seal/model.json', 'artifacts/release/walkpool/model.json',
            'notebooks/Route_Atlas.ipynb', 'course/Route_Atlas_Report.pdf', 'course/Route_Atlas_Slides.pptx',
            'course/Route_Atlas_Demo.mp4', 'course/Presenter_Notes.md', 'docs/LEARNERS_GUIDE.md',
            'course/Route_Atlas_Learners_Guide.html', 'course/Route_Atlas_Learners_Guide.pdf',
            'docs/paper-scope.md', 'docs/evaluation.md', 'artifacts/evaluation.json']
forbidden = re.compile(rb'-----BEGIN [A-Z ]*PRIVATE KEY-----|hf_[a-zA-Z0-9]{25,}|gh[pousr]_[A-Za-z0-9]{35,}|sk-[a-zA-Z0-9_-]{40,}')
def build():
    out.parent.mkdir(exist_ok=True)
    names = set(files)
    for folder in folders:
        for file in (root / folder).rglob('*'):
            parts = file.relative_to(root).parts
            if file.is_symlink() or any(x.startswith('.') or x in ('node_modules','__pycache__') for x in parts):
                continue
            if file.is_file() and file.suffix not in {'.pyc','.log','.part'}:
                names.add(file.relative_to(root).as_posix())
    if missing := set(required) - names:
        raise FileNotFoundError(missing)
    manifest=[]
    with ZipFile(out.with_suffix('.tmp'), 'w', compression=ZIP_DEFLATED, compresslevel=6) as bundle:
        for name in sorted(names):
            file = root / name
            if file.is_symlink() or not file.resolve().is_relative_to(root):
                raise ValueError(name)
            data = file.read_bytes()
            if forbidden.search(data):
                raise ValueError('Inspect possible credential in '+name)
            bundle.writestr('Route_Atlas/'+name, data)
            manifest.append(sha256(data).hexdigest()+'  '+name)
        bundle.writestr('Route_Atlas/SHA256SUMS', '\n'.join(manifest)+'\n')
    with ZipFile(out.with_suffix('.tmp')) as bundle:
        if bundle.testzip() is not None:
            raise ValueError('Archive integrity check failed')
    out.with_suffix('.tmp').replace(out)
    out.with_suffix('.sha256').write_text(sha256(out.read_bytes()).hexdigest()+'  '+out.name+'\n')
    print(len(names), 'files plus manifest in',out, out.stat().st_size,'bytes')

if __name__=='__main__':
    build()
