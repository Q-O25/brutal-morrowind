#!/usr/bin/env python3
"""Retarget Dark Messiah's first-person spellcasting to Morrowind's self, touch and target casts.

Writes Animations/brutal_fp_spell/spellcast.kf. The group uses Morrowind's own keys
("self start", "self release", "self stop", and the same for touch and target), so the
engine casts the spell at the release key exactly as it does for vanilla animations.

Which Dark Messiah clips each range uses is the CASTS table below. To swap one,
change the clip names there.
"""
import argparse
import json
from pathlib import Path

from import_bow import blend, clip_poses, ease_in, source
from import_object_grab import ObjectGrabImporter
from import_viewmodel import Viewmodel

SPELLS = 'first_animations_spells'
READY = 'anm_spellcasting_idle'  # the plain raised-hand pose every cast eases in from and out to

# range -> clips played in order, which clip ends with the spell leaving the hand
# (release_after is the index of that clip), and how long the blend back to ready takes.
CASTS = {
    # Plain generic cast, for healing, shields and other self spells.
    'self': dict(clips=['anm_spellcasting_in', 'anm_spellcasting_idle', 'anm_spellcasting_out'], release_after=0),
    # Fire Trap: the hand pushes down and out in one move.
    'touch': dict(clips=['anm_spellcasting_cast_fire_2'], release_fraction=.4),
    # Flame Arrow: a quick flick forward.
    'target': dict(clips=['anm_spellcasting_cast_in_fire_1', 'anm_spellcasting_cast_idle_fire_1',
                          'anm_spellcasting_cast_out_fire_1'], release_after=0),
}
EASE_IN = .12
EASE_OUT = .18


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    for name in ('vpk-root', 'work-dir', 'skeleton', 'grip-animation', 'camera-contract', 'arms'):
        parser.add_argument('--' + name, required=True, type=Path)
    args = parser.parse_args()

    vm = ObjectGrabImporter(args.vpk_root, args.work_dir, args.skeleton, args.grip_animation,
                            camera_contract=args.camera_contract, native_eye_height=True)
    folder = args.arms / 'Animations/brutal_fp_spell'
    folder.mkdir(parents=True, exist_ok=True)

    ready = vm.pose_from_dm(vm.dm_world(SPELLS, READY, 0.))
    segments, marks = [], []
    vm.pending = []
    offset = 0.

    def add(times, poses, clip, fade=0.):
        nonlocal offset
        segments.append((offset, times, poses))
        vm.pending.append(source(clip, float(times[-1]), runtime_fade_in=fade, model=SPELLS))
        offset += float(times[-1])

    def mark(label, at=None):
        marks.append((offset if at is None else at, label))

    mark('start')
    report = {}
    for cast, plan in CASTS.items():
        mark(f'{cast} start')
        start = offset
        for index, clip in enumerate(plan['clips']):
            length = vm.duration(SPELLS, clip)
            times, poses = clip_poses(vm, clip, 0., length, model=SPELLS)
            if index == 0:
                poses = ease_in(ready, times, poses, EASE_IN)
            part_start = offset
            add(times, poses, clip, EASE_IN if index == 0 else 0.)
            if 'release_fraction' in plan and index == 0:
                mark(f'{cast} release', part_start + length * plan['release_fraction'])
            elif plan.get('release_after') == index:
                mark(f'{cast} release')
        add(*blend(poses[-1], ready, EASE_OUT), READY)
        mark(f'{cast} stop')
        report[cast] = dict(clips=plan['clips'], start=start, end=offset)
    mark('stop')

    marks.sort(key=lambda m: m[0])
    Viewmodel.write(vm, folder, 'spellcast', segments, marks)
    (args.arms / 'spell-import.json').write_text(json.dumps({
        'converter': 'import_spells.py',
        'derived_from_game_files': True,
        'casts': report,
        'groups': {k: v for k, v in vm.groups[folder.name]['spellcast'].items() if k != 'segments'},
    }, indent=2) + '\n')


if __name__ == '__main__':
    main()
