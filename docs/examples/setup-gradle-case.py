"""Create the exact source-only Gradle acceptance case in a new short directory.
Requires Python 3.10+, Git, a local android-delivery-workflows checkout, JDK17,
Android SDK35, NDK28.2.13676358 and CMake3.22.1. Downloads only pinned source.
"""
import argparse,hashlib,json,shutil,subprocess,urllib.request
from pathlib import Path
PINS={'hello-jni.c':('hello-jni/jni/hello-jni.c','41698334e49240c9aba1f4cf84834e946a609430c5f74fee98a1507e510ad043'),'HelloJni.java':('hello-jni/src/com/example/hellojni/HelloJni.java','eb79c5d3d5e21479ff1ed9e641cfe8bdbdbb06ca758381df2654d7f5fbe3cfd8'),'LICENSE':('LICENSE','9ff562631a04b8cb1030c53fdf461bd749c9af0655d86e4f17eb270e935a7fe2')}
COMMIT='485f2b9d19fddee10d67010a8f89a9c66d8e2734'
p=argparse.ArgumentParser(description=__doc__)
p.add_argument('--workflow-repo',type=Path,required=True)
p.add_argument('--destination',type=Path,required=True)
p.add_argument('--android-sdk',type=Path,required=True)
a=p.parse_args()
repo=a.workflow_repo.resolve(strict=True)
project=a.destination.resolve()
if project.is_relative_to(repo) or project.is_relative_to(Path(__file__).resolve().parents[2]):
 raise SystemExit('Destination must be outside the source checkouts')
if project.exists(): raise SystemExit('Destination must be new; existing data is preserved')
sdk=a.android_sdk.resolve(strict=True)
names=subprocess.check_output(['git','-C',str(repo),'ls-files','-z']).decode().split('\0')
project.mkdir(parents=True)
for name in names:
 prefix='examples/android-app/'
 if not name.startswith(prefix): continue
 target=project/name[len(prefix):]
 target.parent.mkdir(parents=True,exist_ok=True)
 shutil.copyfile(repo/name,target)
shutil.copyfile(repo/'LICENSE',project/'LICENSE-workflow')
native=project/'app/src/main/cpp'
native.mkdir(parents=True)
java=project/'app/src/main/java/com/example/hellojni'
java.mkdir(parents=True)
for name,(relative,expected) in PINS.items():
 url='https://raw.githubusercontent.com/android/ndk-samples/'+COMMIT+'/'+relative
 with urllib.request.urlopen(url,timeout=60) as response: data=response.read()
 if hashlib.sha256(data).hexdigest()!=expected: raise SystemExit('Pinned source hash mismatch: '+name)
 target=java/name if name=='HelloJni.java' else native/('LICENSE-ndk-samples' if name=='LICENSE' else name)
 target.write_bytes(data)
(native/'CMakeLists.txt').write_text('cmake_minimum_required(VERSION 3.22)\nproject(hello-jni C)\nadd_library(hello-jni SHARED hello-jni.c)\ntarget_link_options(hello-jni PRIVATE "-Wl,-z,max-page-size=4096")\n',encoding='utf-8',newline='\n')
manifest=project/'app/src/main/AndroidManifest.xml'
manifest.write_text(manifest.read_text(encoding='utf-8').replace('    </application>','        <activity android:name="com.example.hellojni.HelloJni" android:exported="false" />\n    </application>'),encoding='utf-8',newline='\n')
with (project/'app/build.gradle').open('a',encoding='utf-8',newline='\n') as f:
 f.write('''\n// Acceptance-only native build; normal AGP symbol stripping remains enabled.\nandroid {\n    ndkVersion '28.2.13676358'\n    defaultConfig {\n        ndk { abiFilters 'arm64-v8a' }\n    }\n    externalNativeBuild {\n        cmake {\n            path file('src/main/cpp/CMakeLists.txt')\n            version '3.22.1'\n        }\n    }\n}\n''')
(project/'local.properties').write_text('sdk.dir='+sdk.as_posix()+'\n',encoding='utf-8')
(project/'gradle.properties').write_text('org.gradle.jvmargs=-Xmx3072m -Dfile.encoding=UTF-8\norg.gradle.workers.max=2\nkotlin.compiler.execution.strategy=in-process\n',encoding='utf-8')
print(json.dumps({'project':str(project),'workflow_head':subprocess.check_output(['git','-C',str(repo),'rev-parse','HEAD']).decode().strip(),'public_source_commit':COMMIT,'normal_symbol_stripping':True,'abi':'arm64-v8a'},indent=2))

