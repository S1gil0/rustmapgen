"""Making a map with rust-worldgen-rs instead of the game, when it can make that map exactly.

rust-worldgen-rs (https://github.com/Hexay/rust-worldgen-rs) is the game's map generator rebuilt
outside the game: for the game build it supports, its map is the one the game would make, in well
under a minute. It is used only when the setting `worldgen` names its program, and then only when:
  - it supports the game build installed here (`worldgen doctor` says so);
  - the map is not for the next update;
  - the recipe asks nothing it cannot make exactly. It turns the mod's job into its own settings
    and refuses, by name, what it has no model of: the monument in the middle and the shape of the
    land (land share, heights, shallows).
Otherwise, or when it fails, the game makes the map as before.
"""
import os
import subprocess
import time

from . import paths, staging

REFUSED = 2         # worldgen's exit code for settings it cannot make exactly


def program():
    """The worldgen program the settings name, or None."""
    path = paths.settings().get('worldgen') or ''
    return path if os.path.isfile(path) else None


def _run(arguments, timeout):
    # worldgen reads the game's own RustNative.dll and build number from the game folder.
    env = dict(os.environ, RUST_SERVER_DIR=paths.game())
    return subprocess.run([program(), *arguments], env=env, capture_output=True, text=True, timeout=timeout)


def _last_line(result):
    lines = (result.stderr or result.stdout or '').strip().splitlines()
    return lines[-1] if lines else f'exit code {result.returncode}'


def make(job, world_file, seed, size, say=print):
    """(map file, seconds) when worldgen made the map in the job folder; None when the game is to make it."""
    if not program() or staging.active():
        return None
    started = time.time()
    try:
        doctor = _run(['doctor'], 300)
        if doctor.returncode:
            say(f'worldgen does not support this game build ({_last_line(doctor)}): the game makes this map', flush=True)
            return None
        overrides = os.path.join(job, 'overrides.json')
        convert = _run(['rustmapgen-job', '--job', os.path.join(job, 'job.json'), '--out', overrides], 300)
        if convert.returncode:
            reason = _last_line(convert) if convert.returncode == REFUSED else f'failed: {_last_line(convert)}'
            say(f'worldgen: {reason}: the game makes this map', flush=True)
            return None
        made = os.path.join(job, f'proceduralmap.{size}.{seed}.worldgen.map')
        say(f'worldgen: generating, size {size}, seed {seed}', flush=True)
        result = _run(['generate', '--seed', str(seed), '--size', str(size), '--threads', '0', '--world-config', world_file,
                       '--overrides', overrides, '--out', made], float(paths.settings()['timeout_minutes']) * 60)
        if result.returncode or not os.path.isfile(made):
            say(f'worldgen failed ({_last_line(result)}): the game makes this map', flush=True)
            return None
    except (OSError, subprocess.TimeoutExpired) as error:
        say(f'worldgen could not run ({error}): the game makes this map', flush=True)
        return None
    return made, round(time.time() - started)
