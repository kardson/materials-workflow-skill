"""Select research methods and resolve only requested local capabilities."""
from pathlib import Path
import json
import os
import subprocess
import shutil
import sys
import re

ROOT = Path(__file__).resolve().parents[1]
CONFIG = Path.home()/'.codex'/'materials-workflow.json'


def read(p):
    return json.loads(p.read_text(encoding='utf-8-sig'))


def find_skill(name):
    if ':' in name:
        return {'status':'check_host_catalog','skill':name}
    for parent in (ROOT.parent,Path.home()/'.codex/skills',Path.home()/'.agents/skills'):
        entry=parent/name/'SKILL.md'
        if entry.is_file():
            return {'status':'instructions_found','entry':str(entry)}
    return {'status':'not_found'}


def mineru(settings,check):
    path=settings.get('mineru_kit') or shutil.which('mineru-kit') or str(Path.home()/'.local/bin/mineru-kit.exe')
    home=settings.get('mineru_home') or os.environ.get('MINERU_HOME')
    result=dict(executable=path,MINERU_HOME=home,status='not_configured')
    if not home or not Path(path).is_absolute() or not Path(path).is_file():
        return result
    result['status']='configured_unverified'
    if check:
        try:
            with (Path(home)/'config.yaml').open('rb') as stream:
                stream.read(1)
            r=subprocess.run([path,'models','verify'],env=dict(os.environ,MINERU_HOME=home),
                             capture_output=True,timeout=120)
            result['status']='models_verified' if not r.returncode else 'verify_failed'
        except (OSError,subprocess.TimeoutExpired) as exc:
            result.update(status='unavailable',reason=str(exc))
    return result


def probe(interpreter,modules):
    # Only run a trusted user-configured interpreter. No package installation.
    if not interpreter or not Path(interpreter).is_absolute() or not Path(interpreter).is_file():
        return {'status':'interpreter_missing'}
    code="""import importlib,sys,json
result={}
for name in sys.argv[1:]:
    try:
        importlib.import_module(name)
        result[name]='imported'
    except Exception as e:
        result[name]=type(e).__name__+': '+str(e)[:160]
print(json.dumps(result))"""
    try:
        r=subprocess.run([interpreter,'-I','-B','-c',code,*modules],capture_output=True,
                         env=dict(os.environ,MPLBACKEND='Agg',QT_QPA_PLATFORM='offscreen'),timeout=90)
        if r.returncode:
            return {'status':'interpreter_failed','code':r.returncode}
        info=json.loads(r.stdout.splitlines()[-1])
        return {'status':'imports_ok' if all(v=='imported' for v in info.values()) else 'partial','modules':info}
    except (OSError,ValueError,IndexError,subprocess.TimeoutExpired) as exc:
        return {'status':'probe_error','reason':str(exc)}


def resolve(methods,check=False):
    spec=read(ROOT/'references/resources.json')
    if spec['version']!=1:
        raise ValueError('unsupported resources')
    if not methods:
        return {key:note for key,(_,note) in spec['methods'].items()}
    settings=read(CONFIG) if CONFIG.is_file() else {}
    if settings and settings['version']!=1:
        raise ValueError('unsupported local settings')
    steps={};skills={};profiles={};stack=set()
    def visit(key):
        if key in stack:
            raise ValueError('circular resource dependency: '+key)
        if key in steps or key in profiles or key in skills:
            return
        if key in spec['methods']:
            stack.add(key)
            needs,note=spec['methods'][key]
            for part in needs:
                visit(part)
            stack.remove(key)
            steps[key]=note
        elif key in spec['profiles']:
            modules=spec['profiles'][key]
            if not all(re.fullmatch(r'[A-Za-z_]\w*(\.\w+)*',m) for m in modules):
                raise ValueError('bad module name')
            interpreter=settings.get('profiles',{}).get(key,settings.get('default_python'))
            profiles[key]=dict(interpreter=interpreter,required=modules)
        elif key in spec['skills']:
            skills[key]=dict(purpose=spec['skills'][key],**find_skill(key))
            if key=='mineru':
                skills[key]['runtime']=mineru(settings,check)
        else:
            raise ValueError('unregistered method or tool: '+key)
    for key in methods:
        visit(key)
    if check:
        for profile in profiles.values():
            profile.update(probe(profile['interpreter'],profile['required']))
    return dict(methods=steps,skills=skills,profiles=profiles,checked=check,
                scientific_acceptance=False,execution_authorized=False)
