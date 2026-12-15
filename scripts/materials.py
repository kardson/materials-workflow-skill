"""Local materials workflow entry point. Uses only installed skill tools."""
import argparse
import importlib.util
import json
from pathlib import Path
import re
import subprocess
import sys

ROOT = Path(__file__).resolve().parents[1]
SKILLS = ROOT.parent


def registry():
    data = json.loads((ROOT/'references/routes.json').read_text(encoding='utf-8-sig'))
    if data['schema'] != 1:
        raise ValueError('unsupported registry')
    for spec in data['providers'].values():
        if not re.fullmatch('[a-z0-9][a-z0-9-]*', spec['skill']):
            raise ValueError('invalid skill name')
    roles = [p["role"] for p in data["providers"].values() if "role" in p]
    if len(roles) != len(set(roles)) or set(roles) - {"DFT", "MD"}:
        raise ValueError("duplicate or unknown exchange role")
    for route in data['routes'].values():
        if not route['steps'] or route.get('handoff') not in (None, 'DFT', 'MD'):
            raise ValueError('invalid route')
        for provider, purpose in route['steps']:
            if provider not in data['providers'] or not purpose:
                raise ValueError('unregistered step')
    return data


def provider(name):
    entry = SKILLS / name
    return entry if (entry/'SKILL.md').is_file() else None


def catalog(data):
    result = {}
    for key, spec in data['providers'].items():
        root = provider(spec['skill'])
        info = result[key] = {'skill':spec['skill'], 'installed':bool(root)}
        if root is None:
            continue
        try:
            if spec.get('catalog') == 'vasp':
                raw = subprocess.check_output([sys.executable,'-E','-s','-B',str(root/'tools/agent_capabilities.py')],
                                              cwd=root, timeout=30, stderr=subprocess.PIPE)
                info['commands'] = [r['name'] for r in json.loads(raw)['commands']]
            elif spec.get('catalog') == 'md':
                src = json.loads((root/'capabilities.json').read_text(encoding='utf-8-sig'))
                info['commands'] = [r['id'] for r in src['entries'] if (root/r['entrypoint']).is_file()]
        except (OSError, ValueError, KeyError, subprocess.SubprocessError) as exc:
            info['catalog_error'] = str(exc)
    return dict(providers=result, routes=list(data['routes']), runtime_verified=False)


def binding(data, workspace):
    config = workspace.resolve(strict=True)/'paired-binding.json'
    if not config.exists():
        raise ValueError('workspace is not linked')
    role = json.loads(config.read_text(encoding='utf-8-sig'))['role']
    spec = next((s for s in data['providers'].values() if s.get('role') == role), None)
    root = provider(spec['skill']) if spec and role in ('DFT','MD') else None
    if not root:
        raise ValueError('missing local exchange provider')
    path = root/'tools/paired_exchange.py'
    loader = importlib.util.spec_from_file_location('paired_exchange', path)
    api = importlib.util.module_from_spec(loader)
    loader.loader.exec_module(api)
    actual, ledger = api.bound(config)
    if actual != role:
        raise ValueError('role mismatch')
    return config, role, api


def plan(data, route, workspace):
    spec = data['routes'][route]
    steps = []
    for key, purpose in spec['steps']:
        name = data['providers'][key]['skill']
        root = provider(name)
        steps.append(dict(skill=name, instruction=purpose,
                          entry=str(root/'SKILL.md') if root else None))
    result = dict(route=route, steps=steps, missing=sorted({s['skill'] for s in steps if not s['entry']}),
                  execution_authorized=False, scientific_acceptance=False)
    if 'handoff' in spec:
        result['first_owner'] = spec['handoff']
        try:
            _, role, _ = binding(data, workspace)
            result.update(link='paired-v1', local_role=role)
        except (ValueError,OSError,KeyError,TypeError,AttributeError) as exc:
            result.update(link='unavailable', reason=str(exc))
    return result


def inbox(config, role, api):
    cases = []
    for task in api.operate(config,'list'):
        try:
            pair = api.operate(config,'show',task)
            req = pair['request']
            reply = pair['reply']
            status = ('waiting' if req['from']==role else 'to_review')
            if reply:
                status = 'missing_labels' if reply['payload']['kind']=='missing' else 'answered'
            cases.append(dict(task=task,source=req['from'],kind=req['payload']['kind'],
                              samples=len(req['payload']['records']),status=status))
        except (ValueError,KeyError,OSError,TypeError,AttributeError) as exc:
            cases.append(dict(task=task,status='invalid',error=str(exc)))
    return dict(local_role=role,cases=cases,scientific_acceptance=False)


def main():
    data=registry()
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('action',choices=['resources','catalog','plan','inbox','show','request','reply'])
    parser.add_argument('--workspace',type=Path,default=Path.cwd())
    parser.add_argument('--route',choices=list(data['routes']))
    parser.add_argument('--task')
    parser.add_argument('--payload',type=Path)
    parser.add_argument('--need', action='append', default=[])
    parser.add_argument('--check', action='store_true')
    parser.add_argument('--precision', type=Path, help='compare local precision evidence during planning')
    args=parser.parse_args()
    if args.precision and args.action != 'plan':
        parser.error('--precision requires plan')
    if (args.need or args.check) and args.action not in ('resources','plan'):
        parser.error('select resources or plan for --need/--check')
    if args.check and not args.need:
        parser.error('explicit --need required for checks')
    if (bool(args.task),bool(args.payload),bool(args.route)) != (
            args.action in ('reply','show'),args.action in ('reply','request'),args.action=='plan'):
        parser.error('plan requires --route, show requires --task, request requires --payload, reply requires both')
    if args.action=='resources' or args.need:
        from research_resources import resolve
        resources=resolve(args.need,args.check)
    if args.action=='resources':
        out=resources
    elif args.action=='catalog':
        out=catalog(data)
    elif args.action=='plan':
        out=plan(data,args.route,args.workspace)
        from precision import ROUTES, read_plan
        if args.precision:
            out['precision']=read_plan(args.precision,args.route)
        elif args.route in ROUTES:
            out['precision_review'] = {
                'domain': ROUTES[args.route],
                'guide': 'references/precision.md',
                'compare': ['objective and decision tolerance', 'verified baseline and alternatives',
                            'branch and ranking risks', 'whole-batch cost', 'refine or stop'],
                'recommendation': None,
            }
        if args.need:
            out['resources']=resources
    else:
        config,role,api=binding(data,args.workspace)
        if args.action=='inbox':
            out=inbox(config,role,api)
        else:
            if args.payload:
                payload=(config.parent/args.payload).resolve(strict=True)
                if not payload.is_relative_to((config.parent/'paired-local').resolve()) or not payload.is_relative_to(config.parent):
                    parser.error('use a payload inside paired-local/')
            out=api.operate(config,args.action,args.task,args.payload)
    print(json.dumps(out,ensure_ascii=False,indent=2,allow_nan=False))


if __name__=='__main__':
    sys.dont_write_bytecode=True
    try:
        main()
    except (ValueError,KeyError,OSError,TypeError,AttributeError,OverflowError) as exc:
        sys.exit('materials-workflow: '+str(exc))
