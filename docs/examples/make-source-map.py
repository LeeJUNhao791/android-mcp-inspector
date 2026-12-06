"""Declare the matching actual Gradle stripped output; no compiler attestation."""
import argparse,hashlib,json
from pathlib import Path
from zipfile import ZipFile
p=argparse.ArgumentParser(description=__doc__)
p.add_argument('--project',required=True,type=Path)
p.add_argument('--artifact',required=True,type=Path)
p.add_argument('--output',required=True,type=Path)
a=p.parse_args()
root=a.project.resolve(strict=True)
artifact=a.artifact.resolve(strict=True)
if a.output.exists(): raise SystemExit('Choose a new source-map output path')
if artifact.suffix not in {'.apk','.aab'}: raise SystemExit('Expected an APK or AAB')
relative='app/build/intermediates/stripped_native_libs/debug/stripDebugDebugSymbols/out/lib/arm64-v8a/libhello-jni.so'
built=root/relative
cmake='app/src/main/cpp/CMakeLists.txt'
entry=('base/' if artifact.suffix=='.aab' else '')+'lib/arm64-v8a/libhello-jni.so'
def sha(data): return hashlib.sha256(data).hexdigest()
with ZipFile(artifact) as archive: packaged=archive.read(entry)
if sha(built.read_bytes())!=sha(packaged): raise SystemExit('Actual Gradle stripped output does not match packaged bytes; no source map created')
record={'project_root':str(root),'libraries':[{'entry':entry,'cmake_file':cmake,'target':'hello-jni','cmake_sha256':sha((root/cmake).read_bytes()),'built_library':relative}]}
with a.output.open('x',encoding='utf-8',newline='\n') as f: f.write(json.dumps(record,indent=2)+'\n')
print('Created declared_local_build input after exact stripped/packaged byte match; compiler provenance and ownership remain unauthenticated.')
