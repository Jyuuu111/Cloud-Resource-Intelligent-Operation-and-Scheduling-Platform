"""Source-only release: deterministic whitelist, content checks and ZIP manifest."""
import argparse,hashlib,json,os,re,sys,zipfile
from pathlib import Path

ROOT=Path(__file__).resolve().parents[1]
TOP={'package.json','package-lock.json','vue.config.js','babel.config.js','jsconfig.json','.eslintrc.js','.gitignore','.env.example','README.md'}
DIRS={'src','server','public','patches','docs','scripts','.github'}
EXTENSIONS={'.py','.js','.vue','.css','.json','.sql','.txt','.html','.svg','.patch','.md','.yml','.yaml','.cjs'}
IGNORED={'node_modules','dist','.venv','__pycache__','.git','artifacts','work','.pytest_cache'}
SCREENSHOTS={'docs/screenshots/overview.jpg','docs/screenshots/risk-analysis.jpg'}

def release_files():
 files=[]
 candidates=[]
 for directory,dirs,names in os.walk(ROOT,topdown=True,followlinks=False):
  parent=Path(directory);relative=parent.relative_to(ROOT)
  dirs[:]=[name for name in dirs if name not in IGNORED and not (parent/name).is_symlink() and (relative.parts or name in DIRS or name=='data')]
  candidates.extend(parent/name for name in names)
 for path in sorted(candidates):
  if not path.is_file():continue
  rel=path.relative_to(ROOT)
  if path.is_symlink():raise ValueError('Release files must not be symbolic links')
  if any(part in IGNORED for part in rel.parts):continue
  if rel.as_posix()=='data/README.md':files.append(path);continue
  if rel.as_posix() in SCREENSHOTS:files.append(path);continue
  if len(rel.parts)==1:
   if path.name in TOP:files.append(path)
   continue
  if rel.parts[0] not in DIRS or path.suffix.lower() not in EXTENSIONS:continue
  if path.name.endswith('.local.json') or path.name.lower().startswith('apikey'):continue
  if path.name.startswith('.env') and path.name!='.env.example':continue
  if ROOT not in path.resolve().parents:raise ValueError('Release file points outside project')
  files.append(path)
 return files

def check(files,denylist=None):
 # Organization-specific terminology belongs in an external review policy.
 # Do not reproduce private vocabulary, even encoded, in the public source.
 policies={
  'private-key':re.compile(r'-----BEGIN (?:RSA |EC |OPENSSH )?PRIVATE KEY-----'),
  'embedded-provider-key':re.compile(r'\bsk-[a-zA-Z0-9]{24,}\b'),
  'phone-like-value':re.compile(r'(?<!\d)1[3-9]\d{9}(?!\d)'),
  'local-user-path':re.compile(r'[A-Za-z]:[\\/](?:Users|home)[\\/][^\s"\']+',re.I),
  'private-address':re.compile(r'\b(?:10\.(?:\d{1,3}\.){2}\d{1,3}|192\.168\.\d{1,3}\.\d{1,3}|172\.(?:1[6-9]|2\d|3[01])\.\d{1,3}\.\d{1,3})\b')
 }
 if denylist:
  words=[word.strip() for word in Path(denylist).read_text(encoding='utf-8-sig').splitlines() if word.strip() and not word.startswith('#')]
  if not words:raise ValueError('The external denylist must contain at least one term')
  policies['external-terminology']=re.compile('|'.join(re.escape(word) for word in words),re.I)
 errors=[]
 for path in files:
  rel=path.relative_to(ROOT).as_posix()
  if rel in SCREENSHOTS:
   if path.stat().st_size>3*1024**2 or not path.read_bytes().startswith(b'\xff\xd8\xff'):errors.append({'file':rel,'check':'invalid-screenshot'})
   continue
  text=path.read_text(encoding='utf-8-sig')
  for name,pattern in policies.items():
   if pattern.search(text) or pattern.search(rel):errors.append({'file':rel,'check':name})
  if path.suffix in {'.png','.jpg','.jpeg','.sqlite','.sqlite3','.db','.zip'}:errors.append({'file':rel,'check':'non-source-file'})
 return {'passed':not errors,'files':len(files),'failures':errors,'syntheticDataGeneratedLocally':True,'credentialsIncluded':False}

def main():
 parser=argparse.ArgumentParser(description=__doc__);parser.add_argument('action',choices=['check','pack']);parser.add_argument('--output',type=Path,default=ROOT.parent/'CloudScope-github.zip');parser.add_argument('--denylist',type=Path,help='External terminology policy; excluded from the package');args=parser.parse_args()
 files=release_files();result=check(files,args.denylist);print(json.dumps(result,ensure_ascii=False,indent=2))
 if not result['passed']:return 1
 if args.action=='pack':
  output=args.output.resolve()
  if output.exists():raise SystemExit('Output already exists; choose a new ZIP name')
  output.parent.mkdir(parents=True,exist_ok=True)
  manifest={'project':'CloudScope','files':{p.relative_to(ROOT).as_posix():hashlib.sha256(p.read_bytes()).hexdigest() for p in files}}
  with zipfile.ZipFile(output,'w',zipfile.ZIP_DEFLATED,compresslevel=9) as archive:
   for path in files:archive.write(path,Path('CloudScope')/path.relative_to(ROOT))
   archive.writestr('CloudScope/RELEASE_MANIFEST.json',json.dumps(manifest,ensure_ascii=False,indent=2))
  print('Created '+output.name+' ('+str(output.stat().st_size)+' bytes)')
 return 0
if __name__=='__main__':sys.exit(main())
